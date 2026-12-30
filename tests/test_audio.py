from unittest.mock import MagicMock

import numpy as np
import pytest
import sounddevice as sd

from denise_vr import audio


@pytest.fixture
def inputs(monkeypatch):
    query = MagicMock(return_value={"name": "Studio mic", "index": 2, "default_samplerate": 48000})
    factory = MagicMock()
    monkeypatch.setattr(sd, "query_devices", query)
    monkeypatch.setattr(sd, "InputStream", factory)
    monkeypatch.setattr(audio, "check_permission", lambda: None)
    return query, factory


@pytest.mark.parametrize("device", [None, "Studio mic", 2])
def test_microphone(inputs, device, capsys):
    query, factory = inputs
    with audio.microphone(device) as (stream, rate):
        assert stream is factory.return_value.__enter__.return_value
        assert rate == 48000
        query.assert_called_once_with(device, kind="input")
        factory.assert_called_once_with(device=2, samplerate=48000, channels=1,
                                        dtype="float32", blocksize=960)
        assert "Studio mic" in capsys.readouterr().err
    factory.return_value.__exit__.assert_called_once()


@pytest.mark.parametrize("error", ["missing", "permission", "unsupported"])
def test_microphone_failure(error, inputs, monkeypatch, capsys):
    query, factory = inputs
    if error == "missing":
        query.side_effect = ValueError("missing")
    elif error == "permission":
        monkeypatch.setattr(audio, "check_permission", MagicMock(side_effect=PermissionError()))
    else:
        factory.side_effect = sd.PortAudioError("unsupported")
    with pytest.raises(RuntimeError, match="Privacy & Security"):
        with audio.microphone(2):
            pytest.fail("Unexpected fallback")
    assert not capsys.readouterr().err
    if error != "unsupported":
        factory.assert_not_called()


@pytest.mark.parametrize("rate", [44100, 48000])
def test_pause_and_pre_roll(rate):
    segmenter = audio.Segmenter(0.01)
    size = rate // 50
    quiet = np.zeros(size, dtype=np.float32)
    for _ in range(100):
        assert segmenter.push(quiet) is None
    assert segmenter.push(quiet + 0.005) is None
    for _ in range(3):
        assert segmenter.push(quiet + 0.2) is None
    for _ in range(29):
        assert segmenter.push(quiet) is None
    result = segmenter.push(quiet)
    assert result.size == 43 * size
    np.testing.assert_allclose(result[9*size:10*size], 0.005)
    np.testing.assert_allclose(result[10*size:11*size], 0.2)
    converted = audio.at_16khz(result, rate)
    assert converted.shape == (43 * 320,)
    assert converted.dtype == np.float32
    assert converted[10 * 320 + 160] == pytest.approx(0.2, abs=0.001)


def test_continuous_speech_has_no_repeated_samples():
    segmenter = audio.Segmenter(0.01)
    data = np.linspace(0.1, 0.5, 550 * 320, dtype=np.float32)
    blocks = np.split(data, 550) + [np.zeros(320, dtype=np.float32)] * 30
    results = [result for b in blocks if (result := segmenter.push(b)) is not None]
    assert [r.size for r in results] == [160000, 25600]
    np.testing.assert_array_equal(np.concatenate(results), np.concatenate(blocks))


def test_capture_overflow_and_backlog(capsys):
    capture = audio.Capture(0.01)
    stream = MagicMock(active=True)
    blocks = [(0.9, False), (0.2, True)] + [(0.2, False)] * 2 + [(0, False)] * 30
    for value in (0.3, 0.4):
        blocks.extend([(value, False)] * 3 + [(0, False)] * 30)
    blocks = iter(blocks)

    def read(size):
        value, overflow = next(blocks)
        if value == 0.3:
            # The overflow separated the two sounds before the first pause.
            assert capture.pending[0].max() == pytest.approx(0.2)
        return np.full((size, 1), value, dtype=np.float32), overflow

    stream.read.side_effect = read
    capture.read_stream(stream, 16000)
    assert isinstance(capture.error, StopIteration)
    assert len(capture.pending) == 2
    assert [s.max() for s in capture.pending] == pytest.approx([0.3, 0.4])
    warnings = capsys.readouterr().err
    assert "overflow" in warnings and "Dropped oldest" in warnings


def test_isolated_click_is_not_speech():
    segmenter = audio.Segmenter(0.01)
    for value in [0.5, 0.8] + [0] * 30:
        assert segmenter.push(np.full(320, value, dtype=np.float32)) is None


def test_decoder_failure_is_not_reported_as_a_microphone_problem(inputs):
    with pytest.raises(ValueError, match="decoder"):
        with audio.microphone(None):
            raise ValueError("decoder")
    inputs[1].return_value.__exit__.assert_called_once()
