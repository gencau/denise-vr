"""Keep a session's accepted takes and reports in a private directory."""

from dataclasses import asdict
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import uuid4

import numpy as np
from scipy.io import wavfile

from .prompts import PROMPTS, VERSION, Clip, Manifest, Prompt

ROOT = Path.home() / "Library/Application Support/denise-vr/benchmarks"


def session_dir(name: str, *, create: bool = False, acoustic: bool = False) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
        raise ValueError("Use a simple session name such as owner-01")
    folder = (ROOT / ".acoustic" if acoustic else ROOT) / name
    if folder.resolve() != folder or any(
        (parent / ".git").exists() for parent in (folder, *folder.parents)
    ):
        raise ValueError("Benchmark data must be outside Git and cannot use symlinks")
    if create:
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    if not folder.is_dir():
        if acoustic:
            raise ValueError(f"No acoustic recordings for {name}.")
        raise ValueError(f"No recordings for {name}. Run 'benchmark record {name}' first.")
    if folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077:
        raise ValueError(f"Expected an owner-only session directory (mode 700): {folder}")
    return folder


def write_json(path: Path, data: dict):
    """Publish only complete files, even when capture is interrupted."""
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as tmp:
        pending = Path(tmp.name)
        try:
            json.dump(data, tmp, ensure_ascii=False, indent=2, allow_nan=False)
            tmp.flush()
            os.fsync(tmp.fileno())
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def read_manifest(folder: Path) -> Manifest:
    path = folder / "manifest.json"
    if path.is_symlink():
        raise ValueError("Invalid manifest symlink")
    if not path.exists():
        return {"version": VERSION, "clips": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ValueError("Unsupported benchmark manifest version")
    clips = data.get("clips")
    if not isinstance(clips, list) or len(clips) > len(PROMPTS):
        raise ValueError("Invalid manifest clip list")
    for prompt, clip in zip(PROMPTS, clips):
        if not isinstance(clip, dict) or any(clip.get(k) != v for k, v in asdict(prompt).items()):
            raise ValueError(f"Duplicate or incorrect prompt. Expected {prompt.id}")
        if not re.fullmatch(rf"{prompt.id}-[a-f0-9]{{32}}\.wav", str(clip.get("filename"))):
            raise ValueError(f"Invalid clip name for {prompt.id}")
    return data


def accept(folder: Path, prompt: Prompt, samples: np.ndarray, rate: int):
    """Serialize appends so simultaneous recorders cannot overwrite accepted takes."""
    with os.fdopen(os.open(folder / ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        manifest = read_manifest(folder)
        clips = manifest["clips"]
        if len(clips) >= len(PROMPTS) or PROMPTS[len(clips)] != prompt:
            raise ValueError(f"{prompt.id} is already recorded or out of order. Resume the session.")
        pcm = np.clip(np.rint(samples * 32768), -32768, 32767).astype(np.int16)
        buffer = io.BytesIO()
        wavfile.write(buffer, rate, pcm)
        payload = buffer.getvalue()
        path = folder / f"{prompt.id}-{uuid4().hex}.wav"
        clip: Clip = {
            **asdict(prompt), "filename": path.name, "rate": rate,
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        with path.open("xb") as wav:
            try:
                os.fchmod(wav.fileno(), 0o600)
                wav.write(payload)
                wav.flush()
                os.fsync(wav.fileno())
                clips.append(clip)
                write_json(folder / "manifest.json", manifest)
            except BaseException:
                # An interrupt may also arrive just after the manifest rename.
                if clip not in read_manifest(folder)["clips"]:
                    path.unlink(missing_ok=True)
                raise


def load_set(folder: Path):
    """Verify each saved byte stream before resampling it once for all workers."""
    from ..audio import at_16khz

    manifest = read_manifest(folder)
    clips = manifest["clips"]
    if len(clips) != len(PROMPTS):
        raise ValueError(f"Incomplete session ({len(clips)}/{len(PROMPTS)}). "
                         f"Resume with 'benchmark record {folder.name}'.")
    waveforms = []
    for clip in clips:
        path = folder / clip["filename"]
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or invalid clip {clip['id']}: {path.name}")
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != clip.get("sha256"):
            raise ValueError(f"Clip {clip['id']} changed since recording")
        try:
            rate, samples = wavfile.read(io.BytesIO(payload))
        except Exception as exc:
            raise ValueError(f"Invalid WAV for {clip['id']}: {exc}") from exc
        if (samples.ndim != 1 or samples.dtype != np.int16 or rate != clip.get("rate")
                or not 0 < len(samples) <= 10 * rate or not samples.any()):
            raise ValueError(f"Expected non-silent mono PCM16 for {clip['id']} at its recorded rate")
        waveforms.append(at_16khz(samples.astype(np.float32) / 32768, rate))
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    return digest, waveforms
