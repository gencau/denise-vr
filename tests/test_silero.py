import hashlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from denise_vr.acoustic import silero


@pytest.fixture
def runtime(monkeypatch, tmp_path):
    path = tmp_path / "model.onnx"
    path.write_bytes(b"fixture")
    monkeypatch.setattr(silero, "MODEL", path)
    monkeypatch.setattr(silero, "SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    ort = Mock()
    ort.__version__ = "1.32.0"
    session = ort.InferenceSession.return_value
    session.get_inputs.return_value = [SimpleNamespace(name=k) for k in ("input", "sr", "state")]
    session.get_outputs.return_value = [SimpleNamespace(name=k) for k in ("output", "stateN")]
    session.run.return_value = (np.array([[0.7]]), np.ones((2, 1, 128), dtype=np.float32))
    monkeypatch.setitem(sys.modules, "onnxruntime", ort)
    return session


@pytest.mark.parametrize("fault", ["missing", "corrupt", "runtime", "inputs", "outputs", "invalid"])
def test_model_failures(runtime, fault, monkeypatch):
    if fault == "missing":
        silero.MODEL.unlink()
    elif fault == "corrupt":
        silero.MODEL.write_bytes(b"other")
    elif fault == "runtime":
        monkeypatch.setitem(sys.modules, "onnxruntime", None)
    elif fault == "inputs":
        runtime.get_inputs.return_value = []
    elif fault == "outputs":
        runtime.get_outputs.return_value = []
    else:
        runtime.run.return_value = (np.array([[np.nan]]), np.zeros((2, 1, 128)))
    with pytest.raises(RuntimeError, match="prepare_silero"):
        silero.Model()


def test_context_state_and_preflight_reset(runtime):
    model = silero.Model()
    assert not model.context.any() and not model.state.any()
    frame = np.arange(512, dtype=np.float32)
    assert model.probability(frame) == 0.7
    model.probability(frame)
    inputs = runtime.run.call_args.args[1]
    np.testing.assert_array_equal(inputs["input"][0], np.r_[frame[-64:], frame])
    assert inputs["state"].all() and inputs["sr"] == 16000
    model.reset()
    assert not model.context.any() and not model.state.any()


def test_continuous_resampling_across_irregular_reads():
    from scipy.signal import resample_poly

    x = np.zeros(960 * 512, dtype=np.float32)
    x[960] = 1
    x[15000:] = np.random.default_rng(77).normal(size=len(x) - 15000)
    framer = silero.Framer()
    events = []
    for chunk in np.array_split(x, 571):
        events.extend(framer.frames(chunk))
        assert len(framer.remainder) < 512
    times, values = zip(*events)
    assert times[0] == 1536 - 30 and times[-1] == len(x) - 30
    actual = np.concatenate(values)
    assert np.argmax(np.abs(actual[:1000])) == (960 + 30) // 3
    np.testing.assert_allclose(actual[10:], resample_poly(x, 1, 3)[:-10], atol=1e-6)
    framer.reset()
    assert not list(framer.frames(x[:960]))
    assert len(framer.remainder) == 320
    assert len(list(framer.frames(x[960:1920]))) == 1
    assert len(framer.remainder) == 128
    framer.reset()
    assert not framer.history.any() and framer.remainder.size == framer.consumed == 0


class Scripted:
    version = "1.32.0"

    def __init__(self, probabilities):
        self.probabilities = probabilities
        self.reset()

    def reset(self):
        self.script = iter(self.probabilities)

    def probability(self, frame):
        return next(self.script, 0.0)


def run_script(script, blocks):
    from denise_vr.acoustic.detectors import Silero

    detector = Silero(Scripted(script))
    pcm = np.arange(blocks * 960, dtype=np.int32).astype(np.int16) % 9
    events = [e for block in pcm.reshape(-1, 960) if (e := detector.push(block))]
    for e in events:
        np.testing.assert_array_equal(e.samples, pcm[e.start:e.end].astype(np.float32) / 32768)
    return events, detector


def test_minimum_release_and_pre_roll():
    assert not run_script([1] * 7, 60)[0]
    script = [0] * 10 + [0.5] + [0.35] * 7
    events, detector = run_script(script, 59)
    assert not events and detector.unfinished
    events, detector = run_script(script, 60)
    assert [(e.start, e.end, e.capped) for e in events] == [(4800, 57600, False)]
    assert not detector.unfinished
    events, _ = run_script(script + [0] * 18 + [0.4], 90)
    assert len(events) == 1 and events[0].end == 90 * 960


def test_caps_and_bounded_history():
    events, detector = run_script([1] * 700, 1100)
    assert len(events) == 2 and all(e.capped for e in events)
    assert events[0].start == 0 and events[0].end == events[1].start
    assert events[0].end == 501 * 960
    assert detector.unfinished and len(detector.blocks) <= 514


def test_disconnect_drops_unfinished_audio(monkeypatch):
    from denise_vr.acoustic import live
    from denise_vr.acoustic.detectors import Silero

    detector = Silero(Scripted([1] * 12))
    decode = Mock()

    def interrupted(*a, **k):
        for i in range(20):
            yield i / 50, np.ones(960, dtype=np.int16)
        assert detector.unfinished
        raise RuntimeError("disconnect")

    monkeypatch.setattr(live, "frames", interrupted)
    with pytest.raises(RuntimeError, match="disconnect"):
        live.receive("duck", decode, 8, detector=detector)
    decode.assert_not_called()
    assert not detector.unfinished and not detector.blocks and not detector.frames
    assert not detector.framer.remainder.size



@pytest.mark.parametrize("action", ["check", "listen"])
def test_preflight_before_ssh(action, monkeypatch, runtime, capsys):
    from denise_vr.acoustic import live, stream
    from denise_vr.cli import main

    forbid = Mock(side_effect=AssertionError("unexpected device or decoder"))
    monkeypatch.setattr(live, "frames", forbid)
    monkeypatch.setattr(stream, "frames", forbid)
    monkeypatch.setattr(live, "turbo", forbid)
    args = ["acoustic", action, "--target", "duck", "--detector", "silero"]
    assert main([*args, "--threshold", "0.0005"]) == 1
    assert "--detector rms" in capsys.readouterr().err
    runtime.get_inputs.return_value = []
    assert main(args) == 1
    assert "prepare_silero" in capsys.readouterr().err
    forbid.assert_not_called()


def test_check_and_listen_ignore_loud_noise(monkeypatch, capsys):
    from denise_vr.acoustic import live, stream
    from denise_vr.cli import main

    def frames(target, seconds, *, shared, buffer_profile, stop=None):
        assert target == "duck" and shared and buffer_profile == "short"
        for i in range((seconds or 15) * 50):
            yield i / 50, np.full(960, 1000, np.int16)

    monkeypatch.setattr(silero, "Model", lambda: Scripted([]))
    monkeypatch.setattr(stream, "frames", frames)
    monkeypatch.setattr(live, "frames", frames)
    decode = Mock()
    turbo = Mock(return_value=(decode, {}))
    monkeypatch.setattr(live, "turbo", turbo)
    args = ["--target", "duck", "--shared", "--buffer-profile", "short", "--detector", "silero"]
    assert main(["acoustic", "check", *args]) == 0
    out = capsys.readouterr().out
    assert "active 32 ms frames 0/156" in out and "completed phrases 0" in out
    turbo.assert_not_called()
    assert main(["acoustic", "listen", *args]) == 0
    decode.assert_not_called()



def test_quiet_live_and_replay_match_across_resets(monkeypatch, capsys):
    from denise_vr.acoustic import live, replay
    from denise_vr.acoustic.detectors import Silero

    detector = Silero(Scripted([0] * 10 + [1] * 8 + [0] * 22 + [1] * 10))
    pcm = np.full(80 * 960, 5, np.int16)
    monkeypatch.setattr(live, "frames", lambda *a, **kw: (
        ((i // 10) / 5, block) for i, block in enumerate(pcm.reshape(-1, 960))))
    decode = Mock(return_value="speech")
    raw, _, emissions = live.receive("duck", decode, 1.6, detector=detector)
    assert "Unfinished phrase" in capsys.readouterr().err
    np.testing.assert_array_equal(raw, pcm)
    decoded = decode.call_args.args[0]
    decode.assert_called_once()
    assert [(e["start"], e["end"]) for e in emissions] == [(4800, 57600)]
    for _ in range(2):
        events, tail, _ = replay.detect(pcm, decode, detector)
        assert tail and not detector.unfinished and not detector.blocks
        assert [(e["start"], e["end"]) for e in events] == [(4800, 57600)]
        np.testing.assert_array_equal(decode.call_args.args[0], decoded)
    assert decode.call_count == 3


def test_english_events_with_silero(monkeypatch, capsys):
    import json
    from denise_vr.acoustic import live
    from denise_vr.cli import main

    def frames(*args, **kwargs):
        assert kwargs["shared"] and kwargs["buffer_profile"] == "short"
        for i in range(80):
            yield i / 50, np.full(960, 1024, np.int16)

    monkeypatch.setattr(silero, "Model", lambda: Scripted([1.0] * 10))
    monkeypatch.setattr(live, "frames", frames)
    monkeypatch.setattr(live, "turbo", lambda language: (lambda x: "Denise, dance.", {}))
    assert main(["acoustic", "listen", "--target", "duck", "--shared",
                 "--detector", "silero", "--buffer-profile", "short",
                 "--language", "en", "--output", "jsonl"]) == 0
    out, err = capsys.readouterr()
    row = json.loads(out)
    assert row["mode"] == "en" and row["detector"] == "silero"
    assert row["start"] == 0 < row["end"] <= 80 * 960
    assert row["rms_dbfs"] == row["peak_dbfs"] == -30.1
    assert row["text"] == "Denise, dance." and "Detector | silero" in err
