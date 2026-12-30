"""The order and wording of a published set are fixed for its lifetime."""

from dataclasses import dataclass
from typing import TypedDict

VERSION = 1


@dataclass(frozen=True)
class Prompt:
    id: str
    language: str
    category: str
    reference: str


class Clip(TypedDict):
    id: str
    language: str
    category: str
    reference: str
    filename: str
    rate: int
    sha256: str


class Manifest(TypedDict):
    version: int
    clips: list[Clip]


_PAIRS = (
    ("command", "Denise, assis.", "Denise, sit down."),
    ("command", "Denise, debout.", "Denise, stand up."),
    ("command", "Denise, dis oui.", "Denise, say yes."),
    ("command", "Denise, dis non.", "Denise, say no."),
    ("command", "Denise, suis-moi.", "Denise, follow me."),
    ("command", "Denise, danse.", "Denise, dance."),
    ("command", "Denise, viens ici.", "Denise, come here."),
    ("conversation", "Il fait frette à matin.", "It's cold this morning."),
    ("conversation", "Denise, est-ce que tu m'aimes ?", "Denise, do you love me?"),
    ("conversation", "On prend-tu un café tantôt ?", "Want to grab a coffee later?"),
    ("conversation", "J'ai laissé mes clés dans le char.", "I left my keys in the car."),
)

PROMPTS = tuple(
    Prompt(f"{language}-{index:02}", language, category, text)
    for index, (category, french, english) in enumerate(_PAIRS, 1)
    for language, text in (("fr", french), ("en", english))
)
