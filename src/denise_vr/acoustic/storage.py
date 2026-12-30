"""Validated, owner-only PCM and timing evidence. No SSH addresses are persisted."""

import fcntl
import hashlib
import io
import json
import math
import os
import re
from contextlib import contextmanager
from uuid import uuid4

import numpy as np
from scipy.io import wavfile

from ..benchmark.dataset import session_dir, write_json
from ..benchmark.models import MODELS
from ..benchmark.prompts import PROMPTS, VERSION
from . import BUFFER_PROFILES
from .detectors import RMS, silero_info
from .live import CONFIG_SHA256, TURBO
from .stream import BLOCK, RATE

NOISE_SECONDS = 15
SPEECH_SECONDS = 8
BY_ID = {p.id: p for p in PROMPTS}


@contextmanager
def session(name, *, create=False):
    folder = session_dir(name, create=create, acoustic=True)
    fd = os.open(folder / ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Acoustic session already open") from exc
        yield folder


def valid_number(value):
    return type(value) in (float, int) and math.isfinite(value)


def validate_condition(condition):
    for key in ("speaker", "background"):
        if not re.fullmatch(r"[\w .-]{1,64}", condition[key]) or not condition[key].strip():
            raise ValueError(f"Use a short {key} label")
    d = condition["distance_m"]
    if d is not None and not (valid_number(d) and d > 0):
        raise ValueError("Distance must be positive and finite")
    if condition["motion"] not in ("stationary", "walking"):
        raise ValueError("Invalid motion label")


def evidence(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError(f"Missing or non-private evidence file {path.name}")
    return path.read_bytes()


def validate_timing(take, count):
    times = take["arrivals"]
    if (len(times) != count or not all(valid_number(t) for t in times)
            or times[0] != 0 or any(a > b for a, b in zip(times, times[1:]))):
        raise ValueError("Invalid audio block timings")
    last_end = last_time = 0
    for event in take["emissions"]:
        start, end, t = event["start"], event["end"], event["time"]
        if not (type(start) is type(end) is int and last_end <= start < end <= count * BLOCK
                and start % BLOCK == end % BLOCK == 0 and valid_number(t)
                and t >= max(last_time, times[end // BLOCK - 1])):
            raise ValueError("Invalid transcript timing")
        last_end, last_time = end, t


def read_pcm(folder, take):
    name = take["filename"]
    if not re.fullmatch(r"[a-f0-9]{32}\.wav", name):
        raise ValueError("Invalid acoustic filename")
    data = evidence(folder / name)
    if hashlib.sha256(data).hexdigest() != take["sha256"]:
        raise ValueError(f"Audio changed for {take['id']}")
    rate, pcm = wavfile.read(io.BytesIO(data))
    duration = NOISE_SECONDS if take["id"].startswith("noise-") else SPEECH_SECONDS
    if rate != RATE or pcm.dtype != np.int16 or pcm.shape != (RATE * duration,):
        raise ValueError("Invalid acoustic PCM format or duration")
    validate_timing(take, len(pcm) // BLOCK)
    return pcm


def capture_info(data):
    """Validate provenance without loading detector weights or changing legacy data."""
    threshold = data["threshold"]
    if valid_number(threshold) and 0 < threshold <= 1:
        rms = RMS(threshold).info
        if data["version"] == 1 and "detector" not in data:
            return rms
        if data["version"] == 2 and data.get("detector") == rms:
            return rms
    elif threshold is None and data["version"] == 2:
        info = data.get("detector")
        if isinstance(info, dict):
            version = info.get("onnxruntime")
            if isinstance(version, str) and version and info == silero_info(version):
                return info
    raise ValueError("Incompatible capture detector or threshold")


def load(folder, initial=None):
    path = folder / "acoustic.json"
    if initial is not None and not path.exists() and not path.is_symlink():
        return initial, {}
    data = json.loads(evidence(path))
    detector = capture_info(data)
    if (data["prompt_version"] != VERSION or data["rate"] != RATE
            or data.get("buffer_profile", "default") not in BUFFER_PROFILES
            or data["model"]["config_sha256"] != CONFIG_SHA256
            or data["model"]["weights_sha256"] != MODELS[TURBO][2]):
        raise ValueError("Incompatible acoustic protocol or model")
    validate_condition(data["condition"])
    if initial:
        # Earlier sessions used arecord defaults and omitted this field.
        settings = {"buffer_profile": "default", **data, "detector": detector}
        if any(settings[k] != initial[k] for k in initial if k not in ("takes", "version")):
            raise ValueError("Conditions, detector, threshold, buffer profile or software changed. "
                             "Match the original settings or use a new session name.")
    speech = noise = 0
    lengths = {}
    names = set()
    for take in data["takes"]:
        key = take["id"]
        if key.startswith("noise-"):
            noise += 1
            expected = f"noise-{noise}"
        else:
            expected = PROMPTS[speech].id if speech < len(PROMPTS) else None
            speech += 1
        if key != expected or take["filename"] in names:
            raise ValueError("Unexpected or duplicate acoustic take")
        names.add(take["filename"])
        lengths[key] = len(read_pcm(folder, take))
    marks = folder / "marks.json"
    bounds = json.loads(evidence(marks)) if marks.exists() or marks.is_symlink() else {}
    for key, pair in bounds.items():
        if (key not in lengths or key not in BY_ID or len(pair) != 2
                or not all(type(i) is int for i in pair) or not 0 <= pair[0] < pair[1] <= lengths[key]):
            raise ValueError("Invalid speech annotation")
    return data, bounds


def accept(folder, data, key, pcm, arrivals, emissions):
    buffer = io.BytesIO()
    wavfile.write(buffer, RATE, pcm)
    raw = buffer.getvalue()
    name = uuid4().hex + ".wav"
    path = folder / name
    take = {"id": key, "filename": name, "sha256": hashlib.sha256(raw).hexdigest(),
            "arrivals": arrivals, "emissions": emissions}
    with path.open("xb") as out:
        try:
            os.fchmod(out.fileno(), 0o600)
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
            read_pcm(folder, take)
            data["takes"].append(take)
            write_json(folder / "acoustic.json", data)
        except BaseException:
            manifest = folder / "acoustic.json"
            if not manifest.exists() or take not in json.loads(evidence(manifest))["takes"]:
                path.unlink(missing_ok=True)
            raise
