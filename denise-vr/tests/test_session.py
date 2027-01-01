from contextlib import contextmanager
from queue import Empty, Queue
from unittest.mock import MagicMock

import numpy as np
import pytest

from denise_vr import session
from denise_vr.cli import main


class FakeInput:
    def __init__(self):
        self.active = False
        self.blocks = Queue()

    @contextmanager
    def open(self, device):
        self.active = True
        try:
            yield self, 48000
        finally:
            self.active = False

    def speak(self):
        for value in [0.2] * 10 + [0] * 30:
            self.blocks.put(value)

    def read(self, size):
        try:
            value = self.blocks.get(timeout=0.02)
        except Empty:
            value = 0
        if isinstance(value, Exception):
            raise value
        return np.full((size, 1), value, dtype=np.float32), False


@pytest.fixture
def mic(monkeypatch):
    source = FakeInput()
    monkeypatch.setattr(session, "microphone", source.open)
    return source


def run_phrases(monkeypatch, mic, phrases):
    results = iter(phrases)

    def decode(waveform):
        assert mic.active
        assert waveform.dtype == np.float32 and waveform.ndim == 1
        assert waveform.size >= 12800
        text = next(results, None)
        if text is None:
            raise KeyboardInterrupt
        mic.speak()
        return text

    monkeypatch.setattr(session, "prepare", lambda settings: decode)
    mic.speak()
    assert main(["transcribe"]) == 130
    assert not mic.active


def test_order_and_interrupt(mic, monkeypatch, capsys):
    run_phrases(monkeypatch, mic, ["Il fait frette à matin", "  ", "It's cold this morning"])
    output = capsys.readouterr()
    assert output.out.splitlines() == ["Il fait frette à matin", "It's cold this morning"]
    assert "Loading" in output.err and "Traceback" not in output.err


@pytest.mark.parametrize("failure", ["read", "decoder"])
def test_failure_releases_input(mic, monkeypatch, failure, capsys):
    decode = MagicMock(side_effect=RuntimeError("decoder failed"))
    monkeypatch.setattr(session, "prepare", lambda settings: decode)
    if failure == "read":
        mic.blocks.put(OSError("read failed"))
    else:
        mic.speak()
    assert main(["transcribe"]) == 1
    assert not mic.active
    captured = capsys.readouterr()
    assert failure + " failed" in captured.err
    assert not captured.out


def test_model_failure_before_capture(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    opener = MagicMock()
    monkeypatch.setattr(session, "microphone", opener)
    assert main(["transcribe"]) == 1
    assert "hf download" in capsys.readouterr().err
    opener.assert_not_called()


def test_commands_are_only_text(mic, monkeypatch, tmp_path, capsys):
    import os
    import socket
    import subprocess

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected network, process or shell access")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    phrases = [
        "Denise, assis", "Denise, debout", "Denise, dis non", "Denise, dis oui",
        "Denise, suis-moi", "Denise, danse", "Denise, est-ce que tu m'aimes ?",
    ]
    run_phrases(monkeypatch, mic, phrases)
    assert capsys.readouterr().out.splitlines() == phrases
    assert not list(tmp_path.iterdir())
