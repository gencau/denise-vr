"""Replay synthetic reference vectors against the compiled public API."""
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .export import VERSION
from .features import MODES


def line(obj):
    return "\t".join(str(obj[k]) for k in
                     ("text", "candidate", "phrase", "start_byte", "end_byte")) + "\n"


def compare_row(row, output, version):
    ref = row["reference"]
    if ref is None:
        if output != "abstain" or row["above_threshold"]:
            raise ValueError("abstention mismatch")
        return 0.0
    actual_version, linear, score, *parts = output.split()
    if actual_version != version:
        raise ValueError("version mismatch")
    indices = [int(part.split(":")[0]) for part in parts]
    if indices != ref["indices"]:
        raise ValueError("feature ID mismatch")
    got = [float(linear), float(score)] + [float(p.split(":")[1]) for p in parts]
    expected = [ref["linear"], ref["score"], *ref["values"]]
    if not all(map(math.isfinite, got + expected)):
        raise ValueError("nonfinite output")
    error = max(abs(a-b) for a, b in zip(got, expected, strict=True))
    if error > 1e-8:
        raise ValueError("numeric mismatch")
    if (float(score) >= row["threshold"]) != row["above_threshold"]:
        raise ValueError("decision mismatch")
    return error


def verify(probe, path, rows, version):
    inputs = "".join(line(r["input"]) for r in rows)
    completed = subprocess.run([probe, path], text=True, input=inputs,
                               capture_output=True, check=True, timeout=30)
    errors = [compare_row(r, result, version)
              for r, result in zip(rows, completed.stdout.splitlines(), strict=True)]
    print(f"{version} {path.stem}: {len(errors)} cases, max absolute error {max(errors):.3g}")


def main():
    probe = Path(sys.argv[1] if len(sys.argv) > 1 else "build/nlu_probe").resolve()
    for mode in MODES:
        base = Path("artifacts") / mode
        rows = [json.loads(s) for s in base.with_suffix(".jsonl").read_text().splitlines()]
        verify(probe, base.with_suffix(".nlu"), rows, VERSION)

    # Test exact equality and the two adjacent representable thresholds.
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "boundary.nlu"
        path.write_text("DNLU1\twords1\tboundary\tfull\t1\t1\t0\n0\tf:sit\t1\t0\n")
        args = dict(text="sit", candidate="sit", phrase="sit", start_byte=0, end_byte=3)
        ref = dict(indices=[0], values=[1.], score=.5, linear=0.)
        rows = [dict(input=args, reference=ref, threshold=t, above_threshold=.5 >= t)
                for t in [math.nextafter(.5, 0.), .5, math.nextafter(.5, 1.)]]
        verify(probe, path, rows, "boundary")


if __name__ == "__main__":
    main()
