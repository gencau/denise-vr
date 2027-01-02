from collections import Counter
import json

import pytest

from denise_nlu.data import corpus
from denise_nlu.evaluate import experiment, usage_threshold
from denise_nlu.export import VERSION, decode, encode
from denise_nlu.training import split
from denise_nlu.usage import category, usage_corpus, usage_weights


def test_weighted_requests_and_class_balance():
    train, _, _ = split(usage_corpus())
    mass = Counter()
    for row, weight in zip(train, usage_weights(train), strict=True):
        mass[category(row)] += weight / len(train)
    assert dict(mass) == pytest.approx(
        {"bare": .325, "short": .125, "long": .05, "negative": .5}
    )
    by_text = {row.hit.text: category(row) for row in train}
    assert by_text["sit down"] == by_text["do you love me"] == "bare"
    assert by_text["could you sit down?"] == "short"
    assert by_text["would you please sit down?"] == "long"
    assert by_text["don't sit down"] == "negative"


def test_familiar_examples_are_excluded_from_challenge_results():
    rows = usage_corpus()
    train, validation, test = split(rows)
    assert all(r.partition == "train" for r in rows if r.baseline)
    texts = [r.hit.text for r in rows if r.hit]
    assert len(set(texts)) == len(texts)
    assert {r for r in corpus() if r.partition == "test" and not r.baseline} <= set(test)
    assert not any(r.baseline for r in validation + test)
    ref, report = experiment(rows, "combined", usage=True)
    assert decode(encode(ref))[:2] == (VERSION, "combined")
    assert report["familiar_bare"]["simulated"]["tp"] == 14
    assert report["total"]["baseline"]["tp"] == 0
    assert report["total"]["missing_candidate"] == 7
    assert report["pilot_stress"]["attempts"] == 191
    assert '"text":' not in json.dumps(report, allow_nan=False)
    with pytest.raises(ValueError, match="validation"):
        usage_threshold(train, test, ref)


def test_command_holdout_excludes_all_aliases_from_threshold_folds(monkeypatch):
    from denise_nlu import evaluate

    rows = usage_corpus()
    fitted_on = []
    original_fit = evaluate.fit

    def record_fit(train, *args, **kwargs):
        fitted_on.append({r.intent for r in train})
        return original_fit(train, *args, **kwargs)

    monkeypatch.setattr(evaluate, "fit", record_fit)
    ref, report = experiment(rows, "combined", held_out="sit", usage=True)
    assert "f:sit" not in ref.features.vocabulary_
    assert "sit" not in fitted_on[0]
    assert fitted_on[1:] == [fitted_on[0] - {intent} for intent in sorted(fitted_on[0])]
    assert report["held_out_bare"]["attempts"] == 2
    assert "familiar_bare" not in report
