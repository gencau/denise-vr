"""Score what was actually transcribed, without phonetic or intent matching."""

from dataclasses import asdict
import unicodedata

from .prompts import Prompt


def words(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFC", text).casefold()
    return "".join(
        " " if unicodedata.category(c).startswith("P") else c for c in normalized
    ).split()


def distance(reference: list[str], actual: list[str]) -> int:
    """Word-level Levenshtein distance with a single previous row."""
    previous = list(range(len(actual) + 1))
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, received in enumerate(actual, 1):
            row.append(min(previous[j] + 1, row[-1] + 1,
                           previous[j - 1] + (expected != received)))
        previous = row
    return previous[-1]


def score(prompt: Prompt, result: dict) -> dict:
    reference = words(prompt.reference)
    actual = words(result["text"])
    return {
        **asdict(prompt), **result,
        "reference_words": reference, "recognized_words": actual,
        "word_edits": distance(reference, actual),
        "command_match": reference == actual if prompt.category == "command" else None,
    }


def summarize(rows: list[dict]) -> dict:
    metrics = {}
    for language in ("fr", "en"):
        group = [r for r in rows if r["language"] == language]
        commands = [r["command_match"] for r in group if r["command_match"] is not None]
        edits = sum(r["word_edits"] for r in group)
        total = sum(len(r["reference_words"]) for r in group)
        metrics[language] = {
            "clips": len(group), "word_edits": edits, "reference_words": total,
            "wer": edits / total, "command_hits": sum(commands), "commands": len(commands),
        }
    return metrics
