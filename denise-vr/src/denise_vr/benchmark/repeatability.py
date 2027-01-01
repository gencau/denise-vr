"""Score repeated offline trials without changing the live decoder or exact scores."""

from collections import Counter
from datetime import datetime, timezone
from math import ceil
from statistics import mean, median, stdev
from types import MappingProxyType

from uuid import uuid4

from ..recognition import DECODE_OPTIONS, MAX_COMPRESSION_RATIO
from .dataset import write_json
from .prompts import PROMPTS, VERSION
from .report import host_info
from .runner import CONFIGS, SEEDS
from .scoring import score, summarize

EQUIVALENCE_VERSION = 1
FRENCH_VARIANTS = MappingProxyType({
    "denise dit oui": "denise dis oui",
    "denise dit non": "denise dis non",
    "denise vient ici": "denise viens ici",
})


def score_trial(prompt, result):
    row = score(prompt, result)
    equivalent = row["command_match"]
    if equivalent is False and prompt.language == "fr":
        phrase = " ".join(row["recognized_words"])
        equivalent = FRENCH_VARIANTS.get(phrase) == " ".join(row["reference_words"])
    return {**row, "equivalent_match": equivalent}


def trial_metrics(rows):
    metrics = summarize(rows)
    for language, group in metrics.items():
        hits = sum(1 for row in rows if row["language"] == language and row["equivalent_match"])
        group["equivalent_hits"] = hits
        group["exact_accuracy"] = group["command_hits"] / group["commands"]
        group["equivalent_accuracy"] = hits / group["commands"]
    return metrics


def latency(rows):
    times = sorted(row["decode_ms"] for row in rows)
    return {
        "count": len(times), "median_ms": median(times),
        "p95_ms": times[ceil(0.95 * len(times)) - 1],
    }


def agreement(rows):
    variants = {}
    for row in rows:
        counts = variants.setdefault(row["id"], Counter())
        counts[tuple(row["recognized_words"])] += 1
    return {
        key: {"distinct": len(counts), "modal_share": max(counts.values()) / counts.total()}
        for key, counts in variants.items()
    }


def retry_metrics(rows):
    retried = sum(row["retries"] > 0 for row in rows)
    return {
        "observations": len(rows), "retried": retried,
        "retry_rate": retried / len(rows),
        "retry_calls": sum(row["retries"] for row in rows),
        "sampling_observed": bool(retried),
    }


def summarize_trials(trials):
    """Summarize five trials of one model and mode from a single session."""
    rows = [row for trial in trials for row in trial["rows"]]
    by_language = {}
    for lang in ("fr", "en"):
        subset = [row for row in rows if row["language"] == lang]
        per_clip = agreement(subset)
        group = {
            "agreement": per_clip, "clips": len(per_clip),
            "stable": sum(c["distinct"] == 1 for c in per_clip.values()),
            **retry_metrics(subset),
        }
        for metric in ("wer", "exact_accuracy", "equivalent_accuracy"):
            rates = [trial["metrics"][lang][metric] for trial in trials]
            group[metric] = {"mean": mean(rates), "sample_sd_pp": 100 * stdev(rates)}
        by_language[lang] = group
    return {
        "languages": by_language,
        "latency": latency(rows),
        "command_latency": latency(r for r in rows if r["category"] == "command"),
        **retry_metrics(rows),
    }


def validate_and_score(results):
    remaining = {(*cfg, seed) for cfg in CONFIGS for seed in SEEDS}
    trials = []
    for result in results:
        key = result["model"], result["mode"], result["seed"]
        if key not in remaining:
            raise ValueError(f"Unexpected or duplicate trial {key}")
        remaining.remove(key)
        if len(result["rows"]) != len(PROMPTS):
            raise ValueError(f"Wrong observation count for {key}")
        rows = []
        for prompt, row in zip(PROMPTS, result["rows"]):
            if row.get("id") != prompt.id:
                raise ValueError(f"Expected {prompt.id} in {key}, got {row.get('id')}")
            attempts = row.get("temperatures")
            if (not attempts or attempts[0] != 0 or
                    row.get("retries") != sum(t > 0 for t in attempts)):
                raise ValueError(f"Missing or inconsistent retry data for {prompt.id} in {key}")
            rows.append(score_trial(prompt, row))
        trials.append({**result, "rows": rows, "metrics": trial_metrics(rows)})
    if remaining:
        raise ValueError(f"Missing trials: {sorted(remaining)}")
    return trials


def publish_experiment(folder, fingerprint, models, results):
    trials = validate_and_score(results)
    summaries = []
    for name, mode in CONFIGS:
        group = [r for r in trials if (r["model"], r["mode"]) == (name, mode)]
        summaries.append({"model": name, "mode": mode, **summarize_trials(group)})
    now = datetime.now(timezone.utc)
    report = {
        "schema_version": 1, "experiment": "repeatability", "created_utc": now.isoformat(),
        "dataset_sha256": fingerprint, "prompt_version": VERSION,
        "recordings": len(PROMPTS), "observations": sum(s["observations"] for s in summaries),
        "host": host_info(), "models": models, "seeds": SEEDS,
        "decoding": {**DECODE_OPTIONS, "max_compression_ratio": MAX_COMPRESSION_RATIO,
                     "sample_rate": 16000},
        "equivalence": {"version": EQUIVALENCE_VERSION, "fr": dict(FRENCH_VARIANTS)},
        "trials": trials, "summaries": summaries,
    }
    path = folder / f"repeat-{now:%Y%m%dT%H%M%SZ}-{uuid4().hex}.json"
    write_json(path, report)
    print(f"{report['recordings']} recordings, {report['observations']} scored observations.")
    print("Accuracy and WER in % ± sample SD in points. Warm times in ms (median/p95).")
    for summary in summaries:
        times, commands = summary["latency"], summary["command_latency"]
        retries = (f"{summary['retry_calls']} retries on "
                   f"{summary['retried']}/{summary['observations']} observations"
                   if summary["sampling_observed"] else "no sampling observed")
        print(f"{summary['model']} {summary['mode']} | {retries} | "
              f"all {times['median_ms']:.0f}/{times['p95_ms']:.0f} | "
              f"commands {commands['median_ms']:.0f}/{commands['p95_ms']:.0f}")
        for language, group in summary["languages"].items():
            fields = []
            for label, key in (("exact", "exact_accuracy"), ("equiv", "equivalent_accuracy"),
                               ("WER", "wer")):
                metric = group[key]
                fields.append(f"{label} {metric['mean'] * 100:.1f} ± {metric['sample_sd_pp']:.1f}")
            print(f"  {language} | {' | '.join(fields)} | stable {group['stable']}/{group['clips']}")
    print(f"Private report: {path}")
    return path
