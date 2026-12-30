import os
from unittest.mock import MagicMock

import numpy as np
import pytest

from denise_vr import recognition
from denise_vr.config import Settings


@pytest.fixture
def model(tmp_path, monkeypatch):
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    for name in ("config.json", "weights.npz"):
        (tmp_path / name).touch()
    return tmp_path


@pytest.mark.parametrize("language,hint", [("auto", None), ("fr", "fr"), ("en", "en")])
def test_local_decode(model, monkeypatch, language, hint):
    transcribe = MagicMock(return_value={"text": "  Allô ! ", "segments": [{"compression_ratio": 0.8}]})
    load = MagicMock(return_value=transcribe)
    monkeypatch.setattr(recognition, "_load", load)
    decode = recognition.prepare(Settings(language=language, model=model))
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    load.assert_called_once_with(str(model.resolve()))
    waveform = np.ones(16000, dtype=np.float32)
    assert decode(waveform) == "Allô !"
    transcribe.assert_called_once_with(
        waveform, path_or_hf_repo=str(model.resolve()), language=hint, task="transcribe",
        condition_on_previous_text=False, initial_prompt="Denise, bonjour ! Hello, Denise!",
        temperature=(0.0, 0.2, 0.4), logprob_threshold=None, verbose=None,
    )


def test_repetitive_output_after_retries(model, monkeypatch, capsys):
    transcribe = MagicMock(return_value={"text": "24, " * 100, "segments": [{"compression_ratio": 9}]})
    monkeypatch.setattr(recognition, "_load", lambda path: transcribe)
    decode = recognition.prepare(Settings(model=model))
    assert decode(np.ones(16000, dtype=np.float32)) == ""
    assert "repeated" in capsys.readouterr().err


def test_incomplete_or_invalid_model(model, monkeypatch):
    load = MagicMock(side_effect=ValueError("invalid weights"))
    monkeypatch.setattr(recognition, "_load", load)
    with pytest.raises(ValueError, match="hf download"):
        recognition.prepare(Settings(model=model / "missing"))
    load.assert_not_called()
    with pytest.raises(RuntimeError, match="invalid weights"):
        recognition.prepare(Settings(model=model))
