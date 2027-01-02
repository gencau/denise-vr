"""Versioned, data-only interchange with the dependency-free C++ scorer."""
from argparse import ArgumentParser
from dataclasses import asdict
import json
import math
import re
from pathlib import Path

from .candidate import Candidate
from .data import corpus
from .evaluate import train_models
from .features import MODES
from .usage import usage_corpus

MAX_BYTES = 8 * 1024 * 1024
MAX_FEATURES = 65536
PILOT_VERSION = "synthetic-v1"
VERSION = "synthetic-v2"
SCHEMA = "DNLU1"
TOKENIZER = "words1"


def checked_number(field, low, high):
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", field):
        raise ValueError("invalid number")
    value = float(field)
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError("parameter out of range")
    return value


def decode(raw):
    if len(raw) > MAX_BYTES or not raw.endswith(b"\n"):
        raise ValueError("model size or framing")
    header, *rows = raw[:-1].decode().split("\n")
    schema, tokenizer, version, mode, positive, n, bias = header.split("\t")
    if ((schema, tokenizer, positive) != (SCHEMA, TOKENIZER, "1") or mode not in MODES
            or not re.fullmatch("[a-z0-9_-]{1,64}", version)
            or not 0 < len(rows) <= MAX_FEATURES or n != str(len(rows))):
        raise ValueError("invalid header")
    result = {}
    for index, row in enumerate(rows):
        i, name, idf, coef = row.split("\t")
        prefixes = {"full": ("f:",), "masked": ("m:",), "combined": ("f:", "m:")}
        if (i != str(index) or name in result or not name.startswith(prefixes[mode])
                or not 2 < len(name.encode()) <= 4098 or re.search(r"[\x00-\x1f\x7f]", name)):
            raise ValueError("invalid feature")
        result[name] = (checked_number(idf, 1, 100), checked_number(coef, -1e6, 1e6))
    return version, mode, checked_number(bias, -1e6, 1e6), result


def encode(ref, version=VERSION):
    names = ref.features.get_feature_names_out()
    if ref.model.classes_.tolist() != [0, 1]:
        raise ValueError("unexpected classes")
    lines = ["\t".join([SCHEMA, TOKENIZER, version, ref.mode, "1", str(len(names)),
                        format(ref.model.intercept_[0], ".17g")])]
    values = zip(names, ref.features.idf_, ref.model.coef_[0], strict=True)
    for i, (name, idf, coef) in enumerate(values):
        lines.append(f"{i}\t{name}\t{idf:.17g}\t{coef:.17g}")
    raw = ("\n".join(lines) + "\n").encode()
    decode(raw)
    return raw


def vectors(ref, threshold, rows=None):
    hits = [r.hit for r in (usage_corpus() if rows is None else rows) if r.hit]
    hits.extend([Candidate.at_phrase("josé please sit?", "sit", "sit"),
                 Candidate.at_phrase("xyzzy", "novel", "xyzzy"),
                 Candidate.at_phrase("@ <command> sit", "sit", "sit")])
    for hit in hits:
        detail = ref.explain(hit)
        yield {"input": asdict(hit), "reference": detail, "threshold": threshold,
               "above_threshold": detail is not None and detail["score"] >= threshold}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true",
                        help="Recreate v1 in artifacts/synthetic-v1, leaving v2 active")
    pilot = parser.parse_args().pilot
    out = Path("artifacts") / PILOT_VERSION if pilot else Path("artifacts")
    out.mkdir(parents=True, exist_ok=True)
    rows = corpus() if pilot else usage_corpus()
    version = PILOT_VERSION if pilot else VERSION
    models, report = train_models(rows, usage=not pilot)
    report["version"] = version
    for mode, ref in models.items():
        threshold = report["modes"][mode]["threshold"]
        (out / f"{mode}.nlu").write_bytes(encode(ref, version))
        with (out / f"{mode}.jsonl").open("w") as file:
            for vector in vectors(ref, threshold, rows):
                print(json.dumps(vector, allow_nan=False), file=file)
    (out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
