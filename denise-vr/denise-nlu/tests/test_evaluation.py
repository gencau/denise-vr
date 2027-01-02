import pytest
from denise_nlu.data import Route, corpus
from denise_nlu.evaluate import score_rows, simulate, summarize, select_threshold, experiment


def test_hand_scored_policy():
    rows = corpus()
    by_text = {r.hit.text: r for r in rows if r.hit}
    examples = [by_text[t] for t in ("sit", "please sit", "don't sit", "sit and wait",
                                     "should i sit?", "stand", "come here")]
    examples.append(next(r for r in rows if r.group == "have a seat"))
    out = summarize(examples, [.5, .6, .99, .99, .8, None, float("nan"), None], .5)
    assert out["coverage"] == 5 / 7
    assert out["review_only"] == out["missing_candidate"] == 1
    assert out["simulated"]["fp"] == 1 and out["model_only"]["fp"] == 3
    assert out["simulated"]["miss_rate"] == 3 / 5
    assert out["simulated"]["tp"] == 2
    assert summarize([], [], .5)["simulated"]["false_accept_rate"] is None
    for bad in (None, float("nan"), -0.1, 1.1, False, .49):
        assert not simulate(examples[0], bad, .5)
        assert examples[0].route is Route.SCORE


def test_bypass():
    class Stub:
        def predict(self, hits):
            assert not hits
            return []
    rows = [r for r in corpus() if not r.hit]
    assert score_rows(Stub(), rows) == [None] * len(rows)


def test_only_validation_selects_threshold():
    rows = corpus()
    with pytest.raises(ValueError):
        select_threshold(rows, [1.] * len(rows))
    _, report = experiment(rows, "masked")
    assert report["total"]["missing_candidate"] == 7
    assert report["total"]["baseline"]["tp"] == 12
    assert report["total"]["review_only"] == 8
