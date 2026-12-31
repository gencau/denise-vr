"""Compare each pair within a single three-way recognition experiment."""

from ..acoustic.noise import PILOT
from .prompts import PROMPTS
from .repeatability import latency
from .runner import SEEDS
from .suppression_report import language_scores, score_results

ARMS = ("raw", "converted", "rnnoise")
COMPARISONS = (("raw", "rnnoise"), ("converted", "rnnoise"), ("raw", "converted"))


def language_report(group, language):
    scores = {}
    changes = {}
    for pair in COMPARISONS:
        metrics = language_scores(group, language, pair)
        for name in pair:
            scores[name] = metrics.pop(name)
        changes["_to_".join(pair)] = metrics
    return {"arms": scores, "comparisons": changes}


def conditions(examples):
    result = {}
    for label in PILOT:
        group = [item for item in examples if item["source"]["condition"] == label]
        snrs = [item["source"]["snr_db"] for item in group]
        result[label] = {
            "mixtures": len(group), "snr_db": [min(snrs), max(snrs)],
            "timing": {name: latency({"decode_ms": e["processing"][name]} for e in group)
                       for name in ("conversion_ms", "filter_ms")},
            "languages": {lang: language_report(group, lang) for lang in ("fr", "en")},
        }
    return result


def analyze(results, sessions):
    score_results(results, sessions, ARMS)
    total = conditions(results)
    individual = {s: conditions([e for e in results if e["source"]["session"] == s])
                  for s in sorted(sessions)}
    flags = sorted({name for group in (total, *individual.values())
                    for lang in group["stationary"]["languages"].values()
                    for name, metrics in lang["comparisons"].items() if metrics["regression"]})
    triples = len(results) * len(SEEDS)
    return {"unique_clips": len(sessions) * len(PROMPTS), "mixtures": len(results),
            "triples": triples, "decodes": triples * len(ARMS), "conditions": total,
            "by_session": individual, "stationary_regressions": flags}


def timing(stats):
    return "{median_ms:.1f}/{p95_ms:.1f}".format(**stats)


def display(summary):
    print("Synthetic RNNoise | {unique_clips} clips | {mixtures} mixtures | "
          "{triples} matched triples | {decodes} decodes".format(**summary))
    print("Offline median/p95 in ms. Command counts include five seeds per clip.")
    for label, group in summary["conditions"].items():
        low, high = group["snr_db"]
        times = group["timing"]
        print(f"{label} | SNR {low:.1f} to {high:.1f} dB | conversion "
              f"{timing(times['conversion_ms'])} | RNNoise {timing(times['filter_ms'])}")
        for lang, report in group["languages"].items():
            for name, arm in report["arms"].items():
                print(f"  {lang} {name} | WER {arm['mean_wer']:.1%} "
                      f"| seed SD {arm['wer_sd_pp']:.2f} pp | empty {arm['empty']} "
                      f"| retries {arm['retry_calls']} | decode {timing(arm['decode'])}")
            for pair, stats in report["comparisons"].items():
                for key in ("exact", "equivalent"):
                    counts = stats[key]
                    hits = counts["retained"] + counts["gained"]
                    total = hits + counts["lost"] + counts["missed"]
                    print(f"    {pair} {key} {hits}/{total} | gained {counts['gained']} "
                          f"| lost {counts['lost']} ({counts['lost_clips']} distinct clips)")
    print("Stationary regressions | " + (", ".join(summary["stationary_regressions"]) or "none"))
    print("Real microphone recognition and live latency still require separate verification.")
