"""Synthetic v2 recipe. No recordings, live dictionary or interpreter imports."""
from collections import Counter

from .data import PHRASES, TEMPLATES, corpus, examples

# Assumed frequency among requests, to be checked against future owner feedback.
MIX = {"bare": .65, "short": .25, "long": .10}
ACTIONS = {**PHRASES, "come": (*PHRASES["come"], "come")}
SHORT_TEST = ["okay please {}", "{} please now", "just {} please", "{} thanks"]
NEGATIVE_TEST = ["i can't {}", "should i {} now?", "you said {}",
                 "what if i {}?", "{} or wait", "she can {}"]

# Keep v1's unseen wording challenges intact, except for bare commands.
FRAMES = {
    "train": (
        ["{}", "please {}", "{} please", "{} now", "just {}", "hey {}",
         "{} for me", "can you {}?", "could you {}?", "please {} for me",
         "i want you to {}", "would you please {}?", "will you {} please?"],
        ["don't {}", "do not {}", "never {}", "please don't {}", "not {}",
         "should i {}?", "can i {}?", "did you {}?", "i can {}", "i might {}",
         "he said '{}'", "did you say {}?", "{}?", "{} and wait", "{} then stop"],
    ),
    "validation": (
        ["okay {}", "{} right now", *TEMPLATES["validation"][0]],
        TEMPLATES["validation"][1],
    ),
    "test": (
        [*SHORT_TEST, *TEMPLATES["test"][0][1:]],
        [*NEGATIVE_TEST, *TEMPLATES["test"][1]],
    ),
}

# A conversational question is itself the intended request. Avoid generating
# ungrammatical combinations like "can you do you love me?".
QUESTION = {
    "train": (["{}", "{}?", "hey {}"], ["did you say {}?", "he said '{}'"]),
    "validation": (["okay {}"], ["he asked her to say {}"]),
    "test": (["{} too?", "tell me {}?"], ["you said {}", "she said \"{}\""]),
}


def usage_corpus():
    rows = examples(FRAMES, ACTIONS)
    rows.extend(examples(QUESTION, {"love": ("do you love me",)}))
    rows.extend(row for row in corpus() if not row.hit)
    return rows


def category(row):
    """Count surrounding words, independent of the length of the matched alias."""
    if not row.requested:
        return "negative"
    if row.baseline:
        return "bare"
    return "short" if len(row.group.replace("{}", "").replace("?", "").split()) <= 2 else "long"


def usage_weights(rows):
    """Balance classes and keep the mean weight at one in every training fold."""
    counts = Counter(map(category, rows))
    proportions = {**MIX, "negative": 1.0}
    if counts.keys() != proportions.keys():
        raise ValueError("missing training group")
    return [len(rows) * proportions[key] / (2 * counts[key]) for key in map(category, rows)]
