from contextlib import contextmanager
from unittest.mock import MagicMock

import numpy as np
import pytest

from denise_vr.benchmark import dataset, recorder
from denise_vr.cli import main

CMD = ["benchmark", "record", "demo"]


@pytest.fixture
def mic(tmp_path, monkeypatch):
    monkeypatch.setattr(dataset, "ROOT", tmp_path.resolve())
    stream = MagicMock(active=False)
    stream.read.return_value = (np.full((320, 1), 0.3, dtype=np.float32), False)
    calls = []

    @contextmanager
    def fake(device, *, recording):
        assert recording
        calls.append(device)
        stream.active = True
        try:
            yield stream, 16000
        finally:
            stream.active = False

    stream.opens = calls
    monkeypatch.setattr(recorder, "microphone", fake)
    monkeypatch.setattr(recorder, "stop_requested", lambda: stream.read.call_count % 5 == 0)
    return stream


def test_explicit_start_retry_accept_resume(mic, monkeypatch, capsys):
    answers = iter(["", "", "", "a", "q", "q"])

    def respond(question):
        assert not mic.active
        if not mic.opens:
            assert "until you delete" in capsys.readouterr().out
        return next(answers)

    monkeypatch.setattr("builtins.input", respond)
    assert main(CMD) == 0
    assert mic.opens == [None, None]
    assert mic.read.call_count == 10
    assert len(dataset.read_manifest(dataset.session_dir("demo"))["clips"]) == 1
    capsys.readouterr()
    assert main(CMD) == 0
    assert f"2/{len(recorder.PROMPTS)}" in capsys.readouterr().out
    assert len(mic.opens) == 2


@pytest.mark.parametrize("reason", ["No clear speech", "overflow", "limit", "interrupt", "denied"])
def test_no_invalid_take(mic, monkeypatch, reason, capsys):
    monkeypatch.setattr("builtins.input", MagicMock(side_effect=["", "q"]))
    if reason == "limit":
        monkeypatch.setattr(recorder, "stop_requested", lambda: False)
    elif reason == "interrupt":
        mic.read.side_effect = KeyboardInterrupt
    elif reason == "denied":
        monkeypatch.setattr(recorder, "microphone", MagicMock(side_effect=PermissionError("denied")))
    else:
        mic.read.return_value = (np.zeros((320, 1)), reason == "overflow")
    assert main(CMD) == {"interrupt": 130, "denied": 1}.get(reason, 0)
    assert not mic.active
    assert not list(dataset.session_dir("demo").iterdir())
    output = capsys.readouterr()
    if reason != "interrupt":
        assert reason in output.err + output.out
