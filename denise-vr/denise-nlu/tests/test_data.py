from denise_nlu.data import Route, corpus, route


def test_routing():
    assert route(True, 1) is Route.SCORE
    assert route(True, 0) is Route.REVIEW
    for n in (0, 1, 2):
        assert route(False, n) is Route.REJECT
        assert route(True, n, ambiguous=True) is Route.REJECT
    assert route(True, 2) is Route.REJECT


def test_labels_and_baseline_are_independent():
    rows = corpus()
    hits = {a.hit.text: a for a in rows if a.hit}
    assert hits["sit down"].baseline
    assert hits["could you sit down?"].requested
    assert not hits["could you sit down?"].baseline
    assert not hits["don't sit down"].requested
    assert not hits["sit down?"].requested
    assert len(hits) == sum(a.hit is not None for a in rows)
    miss = next(a for a in rows if a.group == "have a seat")
    assert miss.route is Route.REVIEW and miss.requested and not miss.baseline
    assert all(a.hit is None for a in rows if a.route != Route.SCORE)
