import json
from pathlib import Path

import pytest

from denise_nlu.candidate import Candidate


def test_labelled_examples():
    lines = (Path(__file__).parents[1] / "fixtures/examples.jsonl").read_text().splitlines()
    for line in lines:
        row = json.loads(line)
        label = row.pop("requested")
        candidate = Candidate(**row)
        assert label == (candidate.text in {"sit down", "could you sit down?"})
        if candidate.candidate == "sit":
            assert candidate.phrase == "sit down"  # longest nested alias


@pytest.mark.parametrize("text, phrase, a, b", [
    ("unsit", "sit", 2, 5), ("sitting", "sit", 0, 3), ("let's", "let", 0, 3),
    ("é sit", "sit", 1, 4), ("é sit", "sit", 2, 5), ("sit", "sit", 0, 4),
    ("sit", "sit", -1, 2), ("sit", "", 1, 1), ("sit", "sit", False, 3),
    ("sit", "stand", 0, 3), ("sit " + "x" * 4093, "sit", 0, 3),
])
def test_invalid_span(text, phrase, a, b):
    with pytest.raises(ValueError):
        Candidate(text, "sit", phrase, a, b)
