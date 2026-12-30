"""Replay a prepared dataset in sequential, isolated MLX processes."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from multiprocessing import get_context
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from ..config import Settings
from ..recognition import prepare
from .dataset import load_set, session_dir
from .models import MODELS, check_models
from .prompts import PROMPTS
from .report import publish

SEED = 42
SEEDS = (42, 43, 44, 45, 46)
CONFIGS = tuple((name, mode) for name in MODELS for mode in ("auto", "fixed"))


def _loaded_model():
    from mlx_whisper.transcribe import ModelHolder

    return ModelHolder.model


@contextmanager
def observe_attempts():
    """Observe actual fallback calls, including windows with no output segments."""
    model = _loaded_model()
    attempts = []
    original = model.decode
    had_override = "decode" in vars(model)

    def observed(mel, options, *args, **kwargs):
        attempts.append(float(options.temperature))
        return original(mel, options, *args, **kwargs)

    # Keep the temporary method out of the MLX parameter tree.
    object.__setattr__(model, "decode", observed)
    try:
        yield attempts
    finally:
        if had_override:
            object.__setattr__(model, "decode", original)
        else:
            object.__delattr__(model, "decode")


def worker(name, mode, samples, languages, seed=None):
    import mlx.core as mx

    return evaluate(name, mode, samples, languages, mx, seed)


def evaluate(name, mode, samples, languages, mx, seed=None):
    path = Path("models", MODELS[name][0])
    mx.random.seed(SEED if seed is None else seed)
    mx.synchronize()
    mx.reset_peak_memory()
    start = perf_counter()
    decoders = {
        lang: prepare(Settings(language=lang, model=path)) for lang in dict.fromkeys(languages)
    }
    mx.synchronize()
    preparation_ms = (perf_counter() - start) * 1000

    def decode(index):
        try:
            mx.synchronize()
            start = perf_counter()
            text = decoders[languages[index]](samples[index])
            mx.synchronize()
            return {"text": text, "decode_ms": (perf_counter() - start) * 1000}
        except Exception as exc:
            raise RuntimeError(f"{name} {mode} clip {index + 1}: {exc}") from exc

    first = decode(0)
    if seed is None:
        rows = [decode(i) for i in range(len(samples))]
    else:
        mx.random.seed(seed)
        rows = []
        with observe_attempts() as attempts:
            for index, prompt in enumerate(PROMPTS):
                attempts.clear()
                row = decode(index)
                if not attempts:
                    raise RuntimeError(f"No decoder calls observed for {prompt.id}")
                rows.append({**row, "id": prompt.id, "temperatures": attempts.copy(),
                             "retries": sum(t > 0 for t in attempts)})
    times = [row["decode_ms"] for row in rows]
    result = {
        "model": name, "mode": mode, "rows": rows,
        "preparation_ms": preparation_ms,
        "first_decode_ms": first["decode_ms"],
        "median_ms": median(times), "slowest_ms": max(times),
        "peak_mlx_bytes": mx.get_peak_memory(),
    }
    if seed is not None:
        result["seed"] = seed
    return result


def compare(samples, *, seeds=(None,)):
    results = []
    for offset, seed in enumerate(seeds):
        for name, mode in CONFIGS[offset:] + CONFIGS[:offset]:
            label = f"{name} ({mode})"
            if seed is not None:
                label += f" seed {seed} [{len(results)+1}/{len(CONFIGS)*len(seeds)}]"
            print(f"Evaluating {label}…", file=sys.stderr, flush=True)
            languages = [p.language if mode == "fixed" else "auto" for p in PROMPTS]
            # The MLX model cache and peak counters live for the process lifetime.
            with ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")) as pool:
                try:
                    args = (name, mode, samples, languages)
                    if seed is not None:
                        args += (seed,)
                    result = pool.submit(worker, *args).result()
                except Exception as exc:
                    raise RuntimeError(f"Comparison failed for {label}: {exc}") from exc
            results.append(result)
    return results


def run_session(name):
    folder = session_dir(name)
    fingerprint, samples = load_set(folder)
    models = check_models()
    results = compare(samples)

    return publish(folder, fingerprint, models, results, SEED)


def repeat_session(name):
    from .repeatability import publish_experiment

    folder = session_dir(name)
    fingerprint, samples = load_set(folder)
    models = check_models()
    results = compare(samples, seeds=SEEDS)
    return publish_experiment(folder, fingerprint, models, results)
