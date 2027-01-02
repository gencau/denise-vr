from dataclasses import replace

import pytest

from denise_nlu.data import PHRASES, corpus
from denise_nlu.training import fit, split


@pytest.mark.parametrize("field", ["speaker", "session", "group"])
def test_no_leakage(field):
    a, b, c = split(corpus())
    a[0] = replace(a[0], **{field: "shared"})
    c[0] = replace(c[0], **{field: "shared"})
    with pytest.raises(ValueError):
        split(a + b + c)


def test_holdout_and_training_only_fit():
    for intent in PHRASES:
        train, val, test = split(corpus(), intent)
        assert all(r.intent != intent for r in train + val)
        assert all(r.intent == intent for r in test)
    train, val, test = split(corpus(), "sit")
    ref = fit(train, "full")
    assert "f:sit" not in ref.features.vocabulary_
    assert "f:kindly" not in ref.features.vocabulary_
    assert ref.explain(test[0].hit) is None
    with pytest.raises(ValueError):
        fit(train + val, "masked")


def test_reproducible_explanations():
    train, val, _ = split(corpus())
    a, b = fit(train, "combined"), fit(train, "combined")
    hits = [r.hit for r in val]
    assert a.predict(hits) == pytest.approx(b.predict(hits), abs=1e-10)
    detail = a.explain(hits[0])
    assert sum(detail["contributions"]) + a.model.intercept_[0] == pytest.approx(detail["linear"])
    assert detail["score"] == pytest.approx(a.predict(hits)[0])
