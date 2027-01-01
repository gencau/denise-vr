"""Offline comparison with fixed decoder windows and matched MLX seeds."""

from datetime import datetime, timezone
import sys
from time import perf_counter
from uuid import uuid4

from ..acoustic import live, silero
from ..recognition import DECODE_OPTIONS, MAX_COMPRESSION_RATIO
from . import dataset, mixtures, suppression_filter
from .prompts import VERSION
from .repeatability import EQUIVALENCE_VERSION, FRENCH_VARIANTS
from .report import host_info
from .runner import SEEDS, observe_attempts
from .suppression_report import ARMS, analyze, display


def decode_one(samples, decode, mx, seed, attempts):
    attempts.clear()
    mx.random.seed(seed)
    mx.synchronize()
    start = perf_counter()
    text = decode(samples)
    mx.synchronize()
    elapsed = (perf_counter() - start) * 1000
    if not attempts or attempts[0] != 0:
        raise RuntimeError("Missing initial Turbo decoding attempt")
    return {"text": text, "decode_ms": elapsed, "temperatures": attempts.copy(),
            "retries": sum(t > 0 for t in attempts)}


def evaluate(examples, model, decode, mx):
    # Warm the same model once. This invocation is outside timing and scoring.
    mx.random.seed(SEEDS[0])
    decode(examples[0][1])
    mx.synchronize()
    results = []
    with observe_attempts() as attempts:
        for index, (record, samples) in enumerate(examples):
            pair, activity = suppression_filter.paired_audio(samples, model)
            trials = []
            for j, seed in enumerate(SEEDS):
                order = ARMS if (index + j) % 2 == 0 else ARMS[::-1]
                arms = {arm: decode_one(pair[arm], decode, mx, seed, attempts) for arm in order}
                trials.append({"seed": seed, "order": list(order), "arms": arms})
            results.append({"source": record, "filter": activity, "trials": trials})
            if (index + 1) % 3 == 0:
                print(f"Scored {index + 1}/{len(examples)} synthetic mixtures",
                      file=sys.stderr, flush=True)
    return results


def run(sessions, sources):
    print("Validating synthetic benchmark sources…", file=sys.stderr)
    fingerprint, examples = mixtures.prepare(sessions, sources)
    model = silero.Model()
    decode, identity = live.turbo()
    import mlx.core as mx

    return publish(sessions, fingerprint, identity, model.version,
                   evaluate(examples, model, decode, mx))


def publish(sessions, fingerprint, identity, runtime, results):
    summary = analyze(results, sessions)
    report = {
        "schema_version": 1, "synthetic": True, "created_utc": datetime.now(timezone.utc).isoformat(),
        "selection_sha256": fingerprint, "mixing": mixtures.PROTOCOL, "host": host_info(),
        "filter": suppression_filter.SETTINGS, "model": identity,
        "silero": {"version": "6.3", "sha256": silero.SHA256, "onnxruntime": runtime},
        "decoding": {**DECODE_OPTIONS, "max_compression_ratio": MAX_COMPRESSION_RATIO,
                     "language": "auto", "seeds": SEEDS, "precision": "fp16"},
        "prompt_version": VERSION, "equivalence_version": EQUIVALENCE_VERSION,
        "variants": dict(FRENCH_VARIANTS), "summary": summary, "examples": results,
    }
    path = dataset.session_dir(min(sessions)) / f"suppression-{uuid4().hex}.json"
    dataset.write_json(path, report)
    display(summary)
    print(f"Selection SHA-256 {fingerprint}")
    print(f"Private report in the first speech session alphabetically | {path.name}")
    return path
