import pytest

from denise_vr.benchmark.prompts import Prompt
from denise_vr.benchmark.scoring import distance, score, summarize, words


@pytest.mark.parametrize("left,right,edits", [
    ("Denise, dis-oui !", "denise dis oui", 0),
    ("Denise, à si", "Denise, assis", 2),
    ("J'ai laissé", "j’ai laisse\u0301", 0),
    ("à", "a", 1),
    ("Denise, danse", "", 2),
    ("dis oui", "dis non", 1),
    ("dis oui", "dis donc oui", 1),
    ("oui non", "non oui", 2),
])
def test_word_errors(left, right, edits):
    assert distance(words(left), words(right)) == edits


def test_grouped_counts():
    rows = [
        score(Prompt("1", "fr", "command", "Denise, danse"), {"text": ""}),
        score(Prompt("2", "fr", "command", "Denise, dis oui"), {"text": "DENISE dis-oui"}),
        score(Prompt("3", "fr", "conversation", "Il fait frette à matin"), {"text": "Il fait fret à matin"}),
        score(Prompt("4", "en", "command", "Denise, dance"), {"text": "Denise dance"}),
    ]
    metrics = summarize(rows)
    assert metrics["fr"] == {"clips": 3, "word_edits": 3, "reference_words": 10,
                              "wer": 0.3, "command_hits": 1, "commands": 2}
    assert metrics["en"]["wer"] == 0
    assert metrics["en"]["command_hits"] == metrics["en"]["commands"] == 1
    assert rows[0]["command_match"] is False and rows[2]["command_match"] is None
