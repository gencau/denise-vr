"""Offline, duration-matched RNNoise comparisons on existing synthetic mixtures."""

from datetime import datetime, timezone
import hashlib
import sys
from time import perf_counter
from uuid import uuid4

import numpy as np
from scipy.signal import resample_poly

from ..acoustic import live
from ..recognition import DECODE_OPTIONS, MAX_COMPRESSION_RATIO
from . import dataset, mixtures, rnnoise
from .prompts import VERSION
from .repeatability import EQUIVALENCE_VERSION, FRENCH_VARIANTS
from .report import host_info
from .rnnoise_report import ARMS, analyze, display
from .runner import SEEDS, observe_attempts
from .suppression import decode_one

# The analysis/synthesis windows overlap by one frame. denoise.c also saves
# the previous spectrum for processing with the next frame's features.
DELAY = 2 * rnnoise.FRAME
SETTINGS = {"rate": 48000, "frame": rnnoise.FRAME, "delay_samples": DELAY,
            "resampling": "scipy.signal.resample_poly, Kaiser 5.0, constant zero",
            "pcm_scale": 32768, "model": "standard"}


def windows(samples, model):
    """Give both converted paths the same floating-point PCM scale and resampler."""
    raw = mixtures.checked(samples)
    start = perf_counter()
    pcm = resample_poly(raw, 3, 1) * np.float32(SETTINGS["pcm_scale"])
    if not np.isfinite(pcm).all() or np.max(np.abs(pcm)) >= SETTINGS["pcm_scale"]:
        raise ValueError("Invalid 48 kHz conversion")
    up = perf_counter()
    padding = -len(pcm) % rnnoise.FRAME
    padded = np.pad(pcm, (0, padding + DELAY))
    processed = model.process(padded)
    if processed.shape != padded.shape or not np.isfinite(processed).all():
        raise ValueError("Invalid RNNoise output")
    aligned = processed[DELAY:DELAY + len(pcm)]
    filtered = perf_counter()
    inputs = {"raw": raw}
    for name, signal in (("converted", pcm), ("rnnoise", aligned)):
        window = resample_poly(signal / np.float32(SETTINGS["pcm_scale"]), 1, 3)
        if window.shape != raw.shape:
            raise ValueError(f"Incorrect {name} window length")
        inputs[name] = mixtures.checked(window)
    end = perf_counter()
    details = {
        "padding_samples": padding, "flush_samples": DELAY,
        "frames": len(padded) // rnnoise.FRAME,
        "conversion_ms": ((up - start) + (end - filtered)) * 1000,
        "filter_ms": (filtered - up) * 1000,
        "sha256": {name: hashlib.sha256(x.astype("<f4", copy=False)).hexdigest()
                   for name, x in inputs.items()},
        "rms": {name: mixtures.mean_power(x) ** 0.5 for name, x in inputs.items()},
    }
    return inputs, details


def evaluate(examples, model, decode, mx):
    mx.random.seed(SEEDS[0])
    decode(examples[0][1])
    mx.synchronize()
    results = []
    with observe_attempts() as attempts:
        for index, (record, samples) in enumerate(examples):
            try:
                inputs, details = windows(samples, model)
            except ValueError as exc:
                raise ValueError(f"Mixture {index + 1}: {exc}") from exc
            trials = []
            for j, seed in enumerate(SEEDS):
                offset = (index + j) % len(ARMS)
                order = ARMS[offset:] + ARMS[:offset]
                arms = {name: decode_one(inputs[name], decode, mx, seed, attempts)
                        for name in order}
                trials.append({"seed": seed, "order": list(order), "arms": arms})
            results.append({"source": record, "processing": details, "trials": trials})
            if (index + 1) % 3 == 0:
                print(f"Scored {index + 1}/{len(examples)} synthetic mixtures",
                      file=sys.stderr, flush=True)
    return results


def run(sessions, sources):
    model = rnnoise.Model()
    fingerprint, examples = mixtures.prepare(sessions, sources)
    print(f"Selection SHA-256 {fingerprint} | {len(examples)} mixtures", flush=True)
    host = host_info()
    decode, identity = live.turbo()
    import mlx.core as mx

    results = evaluate(examples, model, decode, mx)
    summary = analyze(results, sessions)
    report = {
        "schema_version": 1, "experiment": "rnnoise", "synthetic": True,
        "created_utc": datetime.now(timezone.utc).isoformat(), "host": host,
        "selection_sha256": fingerprint, "mixing": mixtures.PROTOCOL,
        "rnnoise": {**model.identity, **SETTINGS}, "model": identity,
        "decoding": {**DECODE_OPTIONS, "max_compression_ratio": MAX_COMPRESSION_RATIO,
                     "language": "auto", "seeds": SEEDS, "precision": "fp16"},
        "prompt_version": VERSION, "equivalence_version": EQUIVALENCE_VERSION,
        "variants": dict(FRENCH_VARIANTS), "summary": summary, "examples": results,
    }
    path = dataset.session_dir(min(sessions)) / f"rnnoise-{uuid4().hex}.json"
    dataset.write_json(path, report)
    display(summary)
    print(f"Private report in the first speech session alphabetically | {path.name}")
    return path
