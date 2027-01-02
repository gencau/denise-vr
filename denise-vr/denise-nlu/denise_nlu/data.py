"""Invented post-wake scenarios. No live transcript or dictionary imports."""
from dataclasses import dataclass
from enum import Enum

from .candidate import Candidate


class Route(Enum):
    SCORE = "candidate"
    REVIEW = "zero_hits"
    REJECT = "ineligible_or_ambiguous"


def route(eligible, occurrences, ambiguous=False):
    """Replay resolved occurrences, after collapsing nested aliases."""
    if not eligible or ambiguous or occurrences not in (0, 1):
        return Route.REJECT
    return Route.SCORE if occurrences else Route.REVIEW


@dataclass(frozen=True)
class Attempt:
    intent: str
    group: str
    partition: str
    requested: bool
    baseline: bool
    route: Route
    hit: Candidate | None = None
    session: str = ""
    speaker: str = ""

    def __post_init__(self):
        if (self.route is Route.SCORE) != (self.hit is not None):
            raise ValueError("inconsistent routing")
        if self.hit and self.intent != self.hit.candidate:
            raise ValueError("inconsistent intent")


# Each template family belongs to exactly one partition across all commands.
# The first split is for fitting, the second for threshold selection only.
TEMPLATES = {
    "train": (
        ["please {}", "{} please", "could you {}?", "can you {}?",
         "i want you to {}", "would you please {}?", "{} now", "please {} for me",
         "go ahead and {}", "will you {} please?", "i would like you to {}"],
        ["don't {}", "do not {}", "never {}", "please don't {}", "should i {}?",
         "did you {}?", "i can {}", "he said '{}'", "she asked me to {}",
         "i told him to {}", "why did you {}?", "you don't need to {}",
         "{} slowly", "{} and wait", "{}?", "i might {}", "can i {}?",
         "when did you {}?"],
    ),
    "validation": (
        ["could you please {} for me?", "please {} right now", "will you {} now?"],
        ["i will {}", "he asked her to {}", "why would i {}?", "don't {} again",
         "did he {}?", "{} very slowly", "you never {}", "{} and then wave"],
    ),
    "test": (
        ["{}", "would you {} for me?", "can you please {} now?", "kindly {}",
         "i need you to {}", "{} for me now"],
        ["should we {}?", "they told me to {}", "i didn't ask you to {}",
         "she said \"{}\"", "could i {} now?", "you should not {}", "{} twice",
         "{} and then stop", "i was going to {}", "did she {} earlier?"],
    ),
}

PHRASES = {
    "sit": ("sit down", "sit"), "stand": ("stand up", "stand"),
    "yes": ("say yes", "nod"), "no": ("say no",),
    "follow": ("follow me",), "dance": ("dance", "let's dance"),
    "come": ("come here", "come to me"),
}

# Additional attempts with no candidate or multiple occurrences are included
# in end-to-end metrics, never formatted as synthetic scoring requests.
MISSES = {
    "sit": "have a seat", "stand": "get on your feet", "yes": "give me a yes",
    "no": "shake your head", "follow": "walk behind me", "dance": "bust a move",
    "come": "get over here",
}


def examples(templates, phrases):
    """Expand invented contexts using only the supplied synthetic aliases."""
    rows = []
    for split, (positive, negative) in templates.items():
        for label, frames in [(True, positive), (False, negative)]:
            for frame in frames:
                for intent, aliases in phrases.items():
                    for phrase in aliases:
                        text = frame.format(phrase)
                        hit = Candidate.at_phrase(text, intent, phrase)
                        rows.append(Attempt(intent, frame, split, label, text == phrase,
                                            route(True, 1), hit))
    return rows


def corpus():
    """Original pilot, retained for reproducible comparisons."""
    rows = examples(TEMPLATES, PHRASES)
    for intent, text in MISSES.items():
        rows.append(Attempt(intent, text, "test", True, False, route(True, 0)))
    for group, path in [
        ("unrelated conversation", route(True, 0)),
        ("no wake word", route(False, 0)),
        ("sit down and stand up", route(True, 2)),
        ("ambiguous overlap", route(True, 1, True)),
    ]:
        rows.append(Attempt("other", group, "test", False, False, path))
    return rows
