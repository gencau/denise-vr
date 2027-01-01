"""Reproducible, in-memory speech plus motor noise for the suppression benchmark."""

import hashlib
import json

import numpy as np

from ..acoustic import noise
from ..acoustic.signal import levels
from ..audio import at_16khz
from . import dataset
from .prompts import PROMPTS

RATE = 16000
PROTOCOL = {"version": 1, "rate": RATE, "speech_dbfs": -60, "skip_s": 3, "margin_s": 1}


def inputs(sessions, sources):
    if not sessions or len(sessions) != len(set(sessions)):
        raise ValueError("Select distinct, complete speech sessions")
    if sorted(label for label, _ in sources) != sorted(noise.PILOT):
        raise ValueError("Select stationary, slow and fast sessions once each")
    speech = {}
    seen = set()
    for name in sorted(sessions):
        folder = dataset.session_dir(name)
        digest, clips = dataset.load_set(folder)
        manifest = dataset.read_manifest(folder)
        if hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest() != digest:
            raise ValueError("Speech manifest changed during validation")
        hashes = [clip["sha256"] for clip in manifest["clips"]]
        if len(set(hashes)) != len(hashes) or seen.intersection(hashes):
            raise ValueError("Duplicate speech recording")
        seen.update(hashes)
        speech[name] = (digest, hashes, clips)

    backgrounds = set()
    takes = {label: [] for label in noise.PILOT}
    for ref, pcm, times in noise.select(sources):
        backgrounds.add(ref["background"])
        if ref["sha256"] in seen:
            raise ValueError("Duplicate source recording")
        seen.add(ref["sha256"])
        info = levels(pcm, times)
        if info["silent"] or info["clipped"]:
            raise ValueError("Silent or clipped motor noise")
        usable = pcm[PROTOCOL["skip_s"] * ref["rate"]:]
        audio = at_16khz(usable.astype(np.float32) / 32768, ref["rate"])
        takes[ref["label"]].append(({**ref, "gaps": info["gaps"]}, audio))
    if len(backgrounds) != 1 or any(len(group) != 2 for group in takes.values()):
        raise ValueError("Use two noise takes per condition with a common background")
    return speech, takes


def mean_power(samples):
    return float(np.mean(np.square(samples, dtype=np.float64)))


def checked(samples):
    if not np.isfinite(samples).all() or np.max(np.abs(samples)) >= 1:
        raise ValueError("Nonfinite or clipped decoder input")
    return samples


def mix(clip, background, key):
    """Use the same key and source duration across conditions, independent of trial seed."""
    margin = int(PROTOCOL["margin_s"] * RATE)
    length = len(clip) + 2 * margin
    if len(background) < length:
        raise ValueError("Noise too short for clip and margins")
    offset = int.from_bytes(hashlib.sha256(key.encode()).digest(), "big") % (
        len(background) - length + 1)
    window = background[offset:offset + length].copy()
    overlap = window[margin:margin + len(clip)]
    clean_power, noise_power = mean_power(clip), mean_power(overlap)
    if not (0 < clean_power < np.inf and 0 < noise_power < np.inf):
        raise ValueError("Invalid or silent speech or noise interval")
    gain = 10 ** (PROTOCOL["speech_dbfs"] / 20) / clean_power ** 0.5
    scaled = clip * np.float32(gain)
    overlap += scaled
    checked(window)
    start = offset + PROTOCOL["skip_s"] * RATE
    return window, {
        "start_16k": start, "end_16k": start + length, "speech_samples": len(clip),
        "speech_gain": float(np.float32(gain)),
        "snr_db": float(10 * np.log10(mean_power(scaled) / noise_power)),
        "mixture_sha256": hashlib.sha256(window.astype("<f4", copy=False).tobytes()).hexdigest(),
    }


def prepare(sessions, sources):
    speech, takes = inputs(sessions, sources)
    examples = []
    for session, (digest, hashes, clips) in speech.items():
        for i, (prompt, clip) in enumerate(zip(PROMPTS, clips, strict=True)):
            # Swap French and English take assignments on each successive prompt pair.
            take = (i % 2) ^ ((i // 2) % 2)
            for condition in noise.PILOT:
                ref, background = takes[condition][take]
                samples, details = mix(clip, background, f"{digest}/{prompt.id}")
                record = {"session": session, "speech_manifest_sha256": digest,
                          "speech_sha256": hashes[i], "id": prompt.id, "condition": condition,
                          "noise": ref, **details}
                examples.append((record, samples))
    canonical = json.dumps([PROTOCOL, [r for r, _ in examples]], sort_keys=True,
                           separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode()).hexdigest(), examples
