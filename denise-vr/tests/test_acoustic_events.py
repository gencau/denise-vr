"""Exercise JSONL output through the real listener with synthetic input only."""

import json
from threading import Event
from unittest.mock import Mock

import numpy as np
import pytest

from denise_vr.acoustic import live
from denise_vr.acoustic.detectors import Phrase
from denise_vr.acoustic.events import EventWriter
from denise_vr.acoustic.stream import BLOCK
from denise_vr.cli import main

ARGS = ["acoustic", "listen", "--target", "duck", "--output", "jsonl"]


def blocks(n=40):
    for i in range(n):
        yield i / 50, np.full(BLOCK, 2048 if i % 40 < 10 else 0, np.int16)


@pytest.mark.parametrize("language", ["auto", "en"])
def test_json_listen(language, monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    text = 'Denise, say "hello"\nà demain.'
    decode = Mock(side_effect=[text, ""])
    turbo = Mock(return_value=(decode, {}))
    monkeypatch.setattr(live, "turbo", turbo)
    monkeypatch.setattr(live, "frames", lambda *a, **kw: blocks(80))
    assert main(ARGS + (["--language", "en"] if language == "en" else [])) == 0
    turbo.assert_called_once_with(language=language)
    out, err = capsys.readouterr()
    first, second = map(json.loads, out.splitlines())
    assert first["session"] == second["session"] and first["session"] in err
    assert first["text"] == text and second["text"] == ""
    assert [first["seq"], second["seq"]] == [1, 2]
    assert first["mode"] == second["mode"] == language
    assert (first["start"], first["end"]) == (0, 38400)
    assert (second["start"], second["end"]) == (38400, 76800)
    assert first["rms_dbfs"] == -30.1 and first["peak_dbfs"] == -24.08
    assert first["decode_ms"] >= 0 and not first["capped"]
    assert first["gaps"] == first["dropped"] == 0
    assert "first audio block at 0 ms" in err and "gaps 0 | dropped 0" in err
    assert "hello" not in err and not list(tmp_path.iterdir())


def test_silent_session(monkeypatch, capsys):
    def silent(*args, **kwargs):
        for arrival in (0, .1, .3):
            yield arrival, np.zeros(BLOCK, np.int16)

    monkeypatch.setattr(live, "frames", silent)
    decode = Mock()
    sessions = set()
    for _ in range(2):
        live.receive("duck", decode, output="jsonl")
        out, err = capsys.readouterr()
        assert not out and "first audio block at 0 ms" in err and "gaps 1 | dropped 0" in err
        session = err.split()[1]
        assert len(session) == 32
        sessions.add(session)
    assert len(sessions) == 2
    decode.assert_not_called()


def test_cap_and_gaps(monkeypatch, capsys):
    def loud(*args, **kwargs):
        for i in range(500):
            yield (0.2 if i > 0 else 0), np.full(BLOCK, -32768, np.int16)

    monkeypatch.setattr(live, "frames", loud)
    live.receive("duck", lambda x: "Denise, dance.", output="jsonl")
    row = json.loads(capsys.readouterr().out)
    assert row["capped"] is True and row["end"] == 480000
    assert row["rms_dbfs"] == row["peak_dbfs"] == 0
    assert row["gaps"] == 1


def test_size_limits_and_silent_levels(capsys):
    writer = EventWriter("en", "silero")
    phrase = Phrase(0, BLOCK, np.zeros(BLOCK, np.float32), False)
    writer.emit(1, phrase, "é" * 2048, 4)
    writer.emit(2, phrase, "é" * 2049, 4)
    writer.emit(3, phrase, "\x01" * 4096, 4)  # Escaped JSON exceeds the line limit.
    writer.emit(4, phrase, "ok", 4)
    writer.finish()
    out, err = capsys.readouterr()
    a, b = map(json.loads, out.splitlines())
    assert a["text"] == "é" * 2048 and a["seq"] == 1 and a["dropped"] == 0
    assert a["rms_dbfs"] is a["peak_dbfs"] is None
    assert b["seq"] == 4 and b["dropped"] == 2 and b["text"] == "ok"
    assert "oversize 2" in err and "é" not in err


def test_queue_loss_and_order(monkeypatch, capsys):
    decoding, filled, drained = Event(), Event(), Event()

    def fast(*args, **kwargs):
        yield from blocks()
        assert decoding.wait(2)
        for i, pcm in blocks(120):
            yield i + .8, pcm
        filled.set()
        assert drained.wait(2)
        for i, pcm in blocks():
            yield i + 3.2, pcm

    def decode(x):
        if not decoding.is_set():
            decoding.set()
            assert filled.wait(2)
        else:
            drained.set()
        return "private"

    monkeypatch.setattr(live, "frames", fast)
    live.receive("duck", decode, output="jsonl")
    out, err = capsys.readouterr()
    rows = list(map(json.loads, out.splitlines()))
    assert [r["seq"] for r in rows] == [1, 2, 3, 5]
    assert all(r["dropped"] == 1 for r in rows)
    assert "queue 1" in err and "private" not in err
