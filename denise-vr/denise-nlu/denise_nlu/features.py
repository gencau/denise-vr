from sklearn.feature_extraction.text import TfidfVectorizer

from .candidate import Candidate, TOKEN

MODES = ("full", "masked", "combined")


def tokens(text):
    return TOKEN.findall(text)


def feature_names(hit: Candidate, mode: str):
    if mode not in MODES:
        raise ValueError("unknown representation")
    channels = []
    if mode != "masked":
        channels.append(("f:", tokens(hit.text)))
    if mode != "full":
        raw = hit.text.encode()
        before = tokens(raw[:hit.start_byte].decode())
        after = tokens(raw[hit.end_byte:].decode())
        channels.append(("m:", before + ["@"] + after))
    for prefix, words in channels:
        for i, word in enumerate(words):
            yield prefix + word
            if i:
                yield prefix + words[i-1] + " " + word


def vectorizer(mode):
    return TfidfVectorizer(analyzer=lambda x: list(feature_names(x, mode)),
                           lowercase=False, token_pattern=None, smooth_idf=True, norm="l2")
