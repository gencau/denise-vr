"""Offline checks for the public v1 handoff files and listener."""

import hashlib
import json
import math
from pathlib import Path
import re

import pytest

SAMPLES = Path(__file__).resolve().parents[1] / "examples" / "transcription-v1"


def records(name):
    data = (SAMPLES / name).read_bytes()
    assert data.endswith(b"\n") and b"\r" not in data
    lines = data.split(b"\n")[:-1]
    assert all(0 < len(line) + 1 <= 16384 for line in lines)
    return [json.loads(line.decode("utf-8")) for line in lines]


def check_event(row):
    assert type(row["v"]) is int and row["v"] == 1
    assert re.fullmatch("[0-9a-f]{32}", row["session"])
    for key in ("seq", "start", "end", "gaps", "dropped"):
        assert type(row[key]) is int and 0 <= row[key] < 2**63
    assert row["seq"] > 0 and row["start"] < row["end"]
    assert row["mode"] in ("en", "auto")
    assert len(row["text"].encode("utf-8")) <= 4096
    assert type(row["capped"]) is bool
    assert row["model"] == "large-v3-turbo-fp16"
    assert row["detector"] in ("rms", "silero")
    assert type(row["decode_ms"]) in (float, int)
    assert 0 <= row["decode_ms"] < math.inf
    rms, peak = row["rms_dbfs"], row["peak_dbfs"]
    if rms is None:
        assert peak is None
    else:
        assert all(type(x) in (float, int) and math.isfinite(x) for x in (rms, peak))
        assert rms <= peak <= 0


@pytest.mark.parametrize("name", ["english", "auto"])
def test_contract(name):
    events = records(name + ".jsonl")
    expected = records(name + ".expected.jsonl")
    for seq, (event, decision) in enumerate(zip(events, expected, strict=True), start=1):
        check_event(event)
        assert event["seq"] == decision["seq"] == seq
        assert event["session"] == events[0]["session"] == decision["session"]
        assert decision["v"] == 1 and decision["dry_run"] is True
        assert decision["decision"] in ("matched", "rejected")
        assert (decision["intent"] is None) == (decision["decision"] == "rejected")
        assert (decision["reason"] is None) == (decision["decision"] == "matched")


def test_replay_coverage():
    from denise_vr.benchmark.prompts import PROMPTS

    commands = [p.reference for p in PROMPTS if p.language == "en" and p.category == "command"]
    assert [e["text"] for e in records("english.jsonl")[:7]] == commands
    assert [d["intent"] for d in records("english.expected.jsonl")[:7]] == [
        "sit", "stand", "yes", "no", "follow", "dance", "come"]
    bad, *rest = (SAMPLES / "invalid-stream.txt").read_text().splitlines()
    with pytest.raises(json.JSONDecodeError):
        json.loads(bad)
    assert [json.loads(line)["seq"] for line in rest] == [1, 1, 3, 2]
    assert [d["reason"] for d in records("invalid-stream.expected.jsonl")] == [
        "invalid_event", None, "stale_sequence", None, "stale_sequence"]


def test_fixture_copy(tmp_path):
    import shutil

    copy = shutil.copytree(SAMPLES, tmp_path / "fixtures")
    hashes = {name: digest for digest, name in (
        line.split() for line in (SAMPLES / "SHA256SUMS").read_text().splitlines())}
    assert set(hashes) == {p.name for p in SAMPLES.glob("*.jsonl")} | {"invalid-stream.txt"}

    def mismatches():
        return [name for name, digest in hashes.items()
                if hashlib.sha256((copy / name).read_bytes()).hexdigest() != digest]

    assert mismatches() == []
    (copy / "english.jsonl").write_bytes(b"altered")
    assert mismatches() == ["english.jsonl"]


@pytest.mark.parametrize("name", ["english", "auto"])
def test_listener_matches_fixtures(name, monkeypatch, capsys):
    from threading import Event
    from types import SimpleNamespace

    import numpy as np
    from denise_vr.acoustic import events, live
    from denise_vr.acoustic.stream import BLOCK
    from denise_vr.cli import main

    expected = records(name + ".jsonl")
    ready = Event()

    def stream(*args, **kwargs):
        # Allow only one outstanding phrase so the test is independent of CPU speed.
        for row in expected:
            ready.clear()
            for pos in range(row["start"], row["end"], BLOCK):
                loud = row["capped"] or pos - row["start"] < 10 * BLOCK
                yield pos / 48000, np.full(BLOCK, 2048 if loud else 0, np.int16)
            assert ready.wait(3)

    texts = iter(row["text"] for row in expected)

    def decode(x):
        text = next(texts)
        ready.set()
        return text

    clock = iter(t for i in range(len(expected)) for t in (i, i + .4035))
    monkeypatch.setattr(live, "monotonic", lambda: next(clock))
    monkeypatch.setattr(live, "frames", stream)
    monkeypatch.setattr(live, "turbo", lambda language: (decode, {}))
    monkeypatch.setattr(events, "uuid4", lambda: SimpleNamespace(hex=expected[0]["session"]))
    args = ["acoustic", "listen", "--target", "duck", "--output", "jsonl",
            "--language", expected[0]["mode"]]
    assert main(args) == 0
    out, err = capsys.readouterr()
    assert out.encode("utf-8") == (SAMPLES / (name + ".jsonl")).read_bytes()
    assert "dropped 0" in err
    for line in out.splitlines():
        check_event(json.loads(line))


def test_reader_exits_after_first_event(monkeypatch, capsys):
    import os
    import select
    import sys
    from threading import Event

    import numpy as np
    from denise_vr.acoustic import live
    from denise_vr.acoustic.stream import BLOCK
    from denise_vr.cli import main

    first, second = records("english.jsonl")[:2]
    stopped = Event()

    def fake_capture(*args, stop, **kwargs):
        for i in range(80):
            yield i / 50, np.full(BLOCK, 2048 if i % 40 < 10 else 0, np.int16)
        if stop.wait(3):
            stopped.set()

    read, write = os.pipe()
    with os.fdopen(read, "rb") as reader, os.fdopen(write, "w", encoding="ascii") as writer:
        def decode(x):
            if not seen:
                seen.append(first)
                return first["text"]
            # The first record must already be readable before the second is emitted.
            assert select.select([reader], [], [], 1)[0]
            event = json.loads(reader.readline())
            check_event(event)
            assert (event["text"], event["seq"]) == (first["text"], 1)
            assert event["dropped"] == event["gaps"] == 0
            reader.close()
            return second["text"]

        seen = []
        with monkeypatch.context() as patch:
            patch.setattr(sys, "stdout", writer)
            patch.setattr(live, "frames", fake_capture)
            patch.setattr(live, "turbo", lambda language: (decode, {}))
            assert main(["acoustic", "listen", "--target", "duck", "--language", "en",
                         "--output", "jsonl"]) == 1
        assert writer.closed
    out, err = capsys.readouterr()
    assert not out and "Transcript output pipe closed" in err
    assert first["text"] not in err and second["text"] not in err
    assert stopped.is_set()
