"""Validate the paired trial matrix before computing or publishing any scores."""

from statistics import mean, stdev

from ..acoustic.noise import PILOT
from .prompts import PROMPTS
from .repeatability import latency, score_trial
from .runner import SEEDS
from .scoring import summarize

ARMS = ("control", "filtered")


def score_results(results, sessions, arms=ARMS):
    prompts = {p.id: p for p in PROMPTS}
    missing = {(name, p.id, label) for name in sessions for p in PROMPTS for label in PILOT}
    for example in results:
        ref = example["source"]
        key = ref["session"], ref["id"], ref["condition"]
        if key not in missing:
            raise ValueError("Unexpected or duplicate mixture")
        missing.remove(key)
        if sorted(t["seed"] for t in example["trials"]) != list(SEEDS):
            raise ValueError("Missing or duplicate seed")
        for trial in example["trials"]:
            if set(trial["arms"]) != set(arms) or sorted(trial["order"]) != sorted(arms):
                raise ValueError("Missing or duplicate comparison arm")
            for arm, row in trial["arms"].items():
                if (not row["temperatures"] or row["temperatures"][0] != 0
                        or row["retries"] != sum(t > 0 for t in row["temperatures"])):
                    raise ValueError("Inconsistent retry data")
                trial["arms"][arm] = score_trial(prompts[ref["id"]], row)
    if missing:
        raise ValueError("Missing synthetic mixtures")


def paired_counts(pairs, field, arms=ARMS):
    counts = {"gained": 0, "lost": 0, "retained": 0, "missed": 0}
    affected = {"gained": set(), "lost": set()}
    for clip, trial in pairs:
        before, after = (trial["arms"][a][field] for a in arms)
        if before is None:
            continue  # Conversation contributes to WER only.
        if before == after:
            outcome = "retained" if before else "missed"
        else:
            outcome = "lost" if before else "gained"
            affected[outcome].add(clip)
        counts[outcome] += 1
    return {**counts, "gained_clips": len(affected["gained"]), "lost_clips": len(affected["lost"])}


def language_scores(examples, language, arms=ARMS):
    control, candidate = arms
    pairs = []
    for item in examples:
        ref = item["source"]
        for trial in item["trials"]:
            if trial["arms"][control]["language"] == language:
                pairs.append(((ref["session"], ref["id"]), trial))
    result = {
        "clips": len(pairs) // len(SEEDS), "pairs": len(pairs),
        "exact": paired_counts(pairs, "command_match", arms),
        "equivalent": paired_counts(pairs, "equivalent_match", arms),
    }
    for arm in arms:
        rows = [t["arms"][arm] for _, t in pairs]
        scores = []
        for seed in SEEDS:
            subset = [t["arms"][arm] for e in examples for t in e["trials"] if t["seed"] == seed]
            metrics = summarize(subset)[language]
            scores.append({"seed": seed, **metrics,
                           "equivalent_hits": sum(bool(r["equivalent_match"]) for r in subset
                                                  if r["language"] == language)})
        result[arm] = {
            "per_seed": scores, "empty": sum(not r["text"].strip() for r in rows),
            "retry_calls": sum(r["retries"] for r in rows), "decode": latency(rows),
            "mean_wer": mean(s["wer"] for s in scores),
            "wer_sd_pp": stdev(s["wer"] for s in scores) * 100,
            "exact_sd_hits": stdev(s["command_hits"] for s in scores),
            "equivalent_sd_hits": stdev(s["equivalent_hits"] for s in scores),
        }
    result["regression"] = (
        result[candidate]["mean_wer"] > result[control]["mean_wer"]
        or result[candidate]["empty"] > result[control]["empty"]
        or any(result[k]["lost"] for k in ("equivalent", "exact")))
    return result


def condition_scores(examples):
    snrs = [e["source"]["snr_db"] for e in examples]
    return {
        "mixtures": len(examples), "snr_db": [min(snrs), max(snrs)],
        "inactive": sum(not e["filter"]["active"] for e in examples),
        "filter": latency([{"decode_ms": e["filter"]["filter_ms"]} for e in examples]),
        "languages": {lang: language_scores(examples, lang) for lang in ("fr", "en")},
    }


def analyze(results, sessions):
    score_results(results, sessions)
    summary = {}
    individual = {name: {} for name in sorted(sessions)}
    for label in PILOT:
        group = [e for e in results if e["source"]["condition"] == label]
        summary[label] = condition_scores(group)
        for name in individual:
            individual[name][label] = condition_scores(
                [e for e in group if e["source"]["session"] == name])
    regression = any(scores["regression"] for report in [summary, *individual.values()]
                     for scores in report["stationary"]["languages"].values())
    return {"unique_clips": len(sessions) * len(PROMPTS), "mixtures": len(results),
            "pairs": len(results) * len(SEEDS), "stationary_regression": regression,
            "conditions": summary, "by_session": individual}


def display(summary):
    print("Synthetic comparison | {unique_clips} clips | {mixtures} mixtures | "
          "{pairs} matched seed pairs".format(**summary))
    print("Control → filtered. Offline median/p95 in ms. Gains and losses count paired trials.")
    for label, group in summary["conditions"].items():
        low, high = group["snr_db"]
        timing = group["filter"]
        print(f"{label} | SNR {low:.1f} to {high:.1f} dB | inactive {group['inactive']} | "
              f"filter {timing['median_ms']:.1f}/{timing['p95_ms']:.1f}")
        for lang, scores in group["languages"].items():
            before, after = (scores[k] for k in ARMS)
            print(f"  {lang} | WER {before['mean_wer']:.1%} → {after['mean_wer']:.1%} "
                  f"| seed SD {before['wer_sd_pp']:.2f} → {after['wer_sd_pp']:.2f} pp "
                  f"| empty {before['empty']} → {after['empty']}")
            for key in ("exact", "equivalent"):
                counts = scores[key]
                total = sum(counts[k] for k in ("gained", "lost", "retained", "missed"))
                hits = counts["retained"]
                print(f"    {key} {hits + counts['lost']} → {hits + counts['gained']}/{total} "
                      f"| gained {counts['gained']} | lost {counts['lost']}")
            print("    decode " + " → ".join(
                "{median_ms:.1f}/{p95_ms:.1f}".format(**r["decode"]) for r in (before, after)))
    if summary["stationary_regression"]:
        print("Stationary regression detected. Review lost commands, empty results and WER.")
    print("Real speech through Denise and live response times still need separate verification.")
