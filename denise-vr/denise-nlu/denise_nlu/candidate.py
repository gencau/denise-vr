"""The classifier receives a resolved phrase. The brain owns the dictionary."""
from dataclasses import dataclass
import re

# Normalized apostrophes stay inside words. Keep questions as distinct tokens.
WORD = r"[a-z0-9\x80-\U0010ffff]+"
TOKEN = re.compile(rf"{WORD}(?:'{WORD})*|\?")


@dataclass(frozen=True)
class Candidate:
    text: str
    candidate: str
    phrase: str
    start_byte: int
    end_byte: int

    def __post_init__(self):
        if not all(isinstance(x, str) for x in (self.text, self.candidate, self.phrase)):
            raise ValueError("expected strings")
        if not re.fullmatch("[a-z][a-z0-9_]{0,63}", self.candidate):
            raise ValueError("invalid intent ID")
        a, b = self.start_byte, self.end_byte
        raw = self.text.encode()
        if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(raw) <= 4096
                or re.search(r"[A-Z\x00-\x1f\x7f]", self.text)
                or raw[a:b] != self.phrase.encode()):
            raise ValueError("invalid normalized text or span")
        if not all(re.fullmatch(rf"{WORD}(?:'{WORD})*", w) for w in self.phrase.split(" ")):
            raise ValueError("invalid phrase")
        left = len(raw[:a].decode())
        right = left + len(self.phrase)
        matches = list(TOKEN.finditer(self.text))
        if not any(m.start() == left for m in matches) or not any(m.end() == right for m in matches):
            raise ValueError("partial token")

    @classmethod
    def at_phrase(cls, text, intent, phrase):
        """Synthetic fixtures only. Real callers provide offsets."""
        start = text.encode().index(phrase.encode())
        return cls(text, intent, phrase, start, start + len(phrase.encode()))
