"""Offline comparisons. No live decision or dictionary writes."""
from collections import Counter
import math

from .data import Route, corpus
from .features import MODES, tokens
from .training import fit, metadata, split
from .usage import MIX, category, usage_corpus, usage_weights


def veto(text):
    return any(w in {"never", "not", "and", "then", "or"} or w.endswith("n't")
               for w in tokens(text))


def usable(score):
    return type(score) in (float, int) and math.isfinite(score) and 0 <= score <= 1


def simulate(row, score, threshold):
    if row.route != Route.SCORE or not usable(score) or veto(row.hit.text):
        return False
    return score >= threshold


def score_rows(ref, rows):
    # Include vetoed examples as diagnostic challenges, never as live actions.
    eligible = [r.hit for r in rows if r.route == Route.SCORE]
    scores = iter(ref.predict(eligible))
    return [next(scores) if r.route == Route.SCORE else None for r in rows]


def select_threshold(rows, scores):
    if any(r.partition != "validation" for r in rows):
        raise ValueError("threshold selection requires validation rows")
    # Predeclare grid. Minimize false accepts first, then misses.
    def cost(t):
        predictions = [simulate(r, s, t) for r, s in zip(rows, scores, strict=True)]
        fp = sum(y and not r.requested for r, y in zip(rows, predictions))
        fn = sum(not y and r.requested for r, y in zip(rows, predictions))
        return fp, fn, -t
    return min((i / 100 for i in range(1, 101)), key=cost)


def rate(n, d):
    return n / d if d else None


def confusion(labels, predictions):
    counts = Counter(("t" if ok == p else "f") + ("p" if p else "n")
                     for ok, p in zip(labels, predictions, strict=True))
    return {**{k: counts[k] for k in ("tp", "tn", "fp", "fn")},
            "false_accept_rate": rate(counts["fp"], counts["fp"] + counts["tn"]),
            "miss_rate": rate(counts["fn"], counts["fn"] + counts["tp"])}


def summarize(rows, scores, threshold):
    pairs = list(zip(rows, scores, strict=True))
    labels = [r.requested for r in rows]
    results = [simulate(r, s, threshold) for r, s in pairs]
    candidates = [(r, s) for r, s in pairs if r.route == Route.SCORE]
    scored = [(r, s) for r, s in candidates if usable(s)]
    return {
        "attempts": len(rows), "candidates": len(candidates), "scored": len(scored),
        "coverage": rate(len(scored), len(candidates)),
        "review_only": sum(r.route == Route.REVIEW for r in rows),
        "missing_candidate": sum(r.requested and not r.hit for r in rows),
        "vetoed": sum(veto(r.hit.text) for r, _ in candidates),
        "disagreements": sum(r.baseline != y for r, y in zip(rows, results)),
        "baseline": confusion(labels, [r.baseline for r in rows]),
        "simulated": confusion(labels, results),
        "model_only": confusion([r.requested for r, _ in scored],
                                [s >= threshold for _, s in scored]),
    }


def usage_threshold(train, validation, ref):
    """Estimate bare-command misses without scoring a fitted alias on itself."""
    if any(r.partition != "validation" for r in validation):
        raise ValueError("expected validation rows")
    rows = list(validation)
    scores = score_rows(ref, rows)
    for intent in sorted({r.intent for r in train}):
        other = [r for r in train if r.intent != intent]
        bare = [r for r in train if r.intent == intent and r.baseline]
        fold = fit(other, ref.mode, weights=usage_weights)
        rows.extend(bare)
        scores.extend(score_rows(fold, bare))

    # Fixed vetoes and abstentions always reject. Balance the false-accept
    # rate against misses in the assumed mix, regardless of template counts.
    groups = {name: [] for name in (*MIX, "negative")}
    for row, score in zip(rows, scores, strict=True):
        groups[category(row)].append(score if simulate(row, score, 0) else -1.)

    def cost(threshold):
        rates = {key: sum(s >= threshold for s in values) / len(values)
                 for key, values in groups.items()}
        misses = sum(weight * (1 - rates[key]) for key, weight in MIX.items())
        return misses + rates["negative"], rates["negative"], abs(threshold - .5)

    return min((i / 100 for i in range(1, 101)), key=cost)


def experiment(rows, mode, held_out=None, *, usage=False):
    train, val, test = split(rows, held_out)
    ref = fit(train, mode, weights=usage_weights if usage else None)
    if usage:
        threshold = usage_threshold(train, val, ref)
    else:
        threshold = select_threshold(val, score_rows(ref, val))
    scores = score_rows(ref, test)
    partitions = {k: {"rows": len(part), "groups": sorted({r.group for r in part})}
                  for k, part in (("train", train), ("validation", val), ("test", test))}
    report = {"threshold": threshold, "partitions": partitions,
              "total": summarize(test, scores, threshold)}
    if usage:
        # Bare forms are a regression check only. Keep them out of test totals.
        bare = [r for r in rows if r.baseline and (not held_out or r.intent == held_out)]
        key = "held_out_bare" if held_out else "familiar_bare"
        report[key] = summarize(bare, score_rows(ref, bare), threshold)
        for group in ("short", "long", "negative"):
            subset = [r for r in test if r.hit and category(r) == group]
            report[group] = summarize(subset, score_rows(ref, subset), threshold)
    if not held_out:
        if usage:
            # Exact same non-bare challenge rows used in the first pilot.
            stress = [r for r in corpus() if r.partition == "test" and not r.baseline]
            report["pilot_stress"] = summarize(stress, score_rows(ref, stress), threshold)
        report["intents"] = {}
        for intent in sorted({r.intent for r in test}):
            subset = [(r, s) for r, s in zip(test, scores) if r.intent == intent]
            report["intents"][intent] = summarize(*zip(*subset), threshold)
    return ref, report


def train_models(rows, *, usage):
    """Return the actual fitted references evaluated in the aggregate report."""
    models = {}
    report = {"evidence": "synthetic only", "training": metadata(), "modes": {}}
    if usage:
        report["training"].update(request_mix=MIX, positive_mass=.5,
                                  threshold_rule="balanced usage misses and false accepts")
    intents = sorted({r.intent for r in rows if r.hit})
    for mode in MODES:
        models[mode], run = experiment(rows, mode, usage=usage)
        run["leave_one_out"] = {
            intent: experiment(rows, mode, intent, usage=usage)[1] for intent in intents
        }
        report["modes"][mode] = run
    return models, report


def compare(*, usage=False):
    rows = usage_corpus() if usage else corpus()
    return train_models(rows, usage=usage)[1]
