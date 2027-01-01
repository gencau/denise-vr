import json
from unittest.mock import Mock

import numpy as np
import pytest

from denise_vr.acoustic import live, recorder, storage
from denise_vr.benchmark import dataset
from denise_vr.cli import main

ARGS = ["acoustic", "record", "pilot", "--target", "duck", "--speaker", "one",
        "--motion", "stationary", "--background", "quiet", "--distance", "1"]
MODEL = {"weights_sha256": live.MODELS[live.TURBO][2], "config_sha256": live.CONFIG_SHA256}


def answers(monkeypatch, *responses):
    prompts = iter(responses)
    monkeypatch.setattr("builtins.input", lambda _: next(prompts))


def take(target, decode, seconds, *, shared=False, detector=None, buffer_profile="default"):
    raw = np.zeros(seconds * 48000, dtype=np.int16)
    events = []
    if seconds == storage.SPEECH_SECONDS:
        raw[48000:96000] = 8000
        events = [{"start": 38400, "end": 124800, "time": 3.2}]
    return raw, [i/50 for i in range(seconds*50)], events


@pytest.fixture
def folder(tmp_path, monkeypatch):
    root = tmp_path.resolve() / "sets"
    monkeypatch.setattr(dataset, "ROOT", root)
    monkeypatch.setattr(recorder, "turbo", lambda: (None, MODEL))
    monkeypatch.setattr(recorder, "host_info", lambda: {"chip": "Test"})
    monkeypatch.setattr(recorder, "receive", Mock(side_effect=take))
    return root / ".acoustic" / "pilot"


def test_only_accepted(folder, monkeypatch):
    answers(monkeypatch, "q")
    assert main(ARGS) == 0
    recorder.receive.assert_not_called()
    answers(monkeypatch, "n", "", "", "q")
    assert main(ARGS) == 0
    assert not list(folder.glob("*.wav"))
    answers(monkeypatch, "n", "a", "", "a", "q")
    assert main(ARGS) == 0
    data, bounds = storage.load(folder)
    assert not bounds
    noise, speech = data["takes"]
    assert not storage.read_pcm(folder, noise).any()
    assert np.array_equal(storage.read_pcm(folder, speech), take(None, None, 8)[0])
    assert speech["emissions"][0]["time"] == 3.2
    assert folder.stat().st_mode & 0o077 == 0
    assert all(not f.stat().st_mode & 0o077 for f in folder.glob("*.wav"))
    assert "duck" not in (folder / "acoustic.json").read_text()
    recorder.receive.side_effect = RuntimeError("broken stream")
    answers(monkeypatch, "")
    assert main(ARGS) == 1
    assert storage.load(folder)[0] == data


def test_private_resume(folder, monkeypatch):
    answers(monkeypatch, "", "a", "q")
    assert main(ARGS) == 0
    assert main(ARGS[:-1] + ["2"]) == 1
    answers(monkeypatch, "", "a", "q")
    assert main(ARGS) == 0
    data, _ = storage.load(folder)
    assert [t["id"] for t in data["takes"]] == ["fr-01", "en-01"]
    assert data["condition"]["distance_m"] == 1
    data["takes"].append(data["takes"][0])
    dataset.write_json(folder / "acoustic.json", data)
    with pytest.raises(ValueError, match="duplicate"):
        storage.load(folder)


def test_shared_recording_retains_accepted_take_after_disconnect(folder, monkeypatch):
    def interrupted(target, decode, seconds, *, shared, detector, buffer_profile):
        assert shared and target == "duck"
        assert (detector.info["threshold"], buffer_profile) == (0.0005, "default")
        if seconds == storage.NOISE_SECONDS:
            return take(target, decode, seconds)
        raise RuntimeError("Shared SSH session lost")

    monkeypatch.setattr(recorder, "receive", interrupted)
    answers(monkeypatch, "n", "a", "")
    assert main([*ARGS, "--shared"]) == 1
    data, _ = storage.load(folder)
    assert [t["id"] for t in data["takes"]] == ["noise-1"]
    assert "duck" not in (folder / "acoustic.json").read_text()


def test_invalid_paths(folder, monkeypatch):
    assert main([*ARGS[:2], "../a", *ARGS[3:]]) == 1
    folder.parent.mkdir(parents=True)
    folder.symlink_to(folder.parent)
    assert main(ARGS) == 1
    recorder.receive.assert_not_called()


def test_annotations(folder, monkeypatch):
    answers(monkeypatch, *(["", "a"] * 22), "q")
    assert main(ARGS) == 0
    takes = storage.load(folder)[0]["takes"]
    assert len(takes) == 22
    originals = [storage.read_pcm(folder, t) for t in takes]
    answers(monkeypatch, "nan 2", "3 1", "-1 3", "1 9", *(["1 2"] * 22))
    assert main(["acoustic", "mark", "pilot"]) == 0
    assert storage.load(folder)[1] == {p: [48000, 96000] for p in storage.BY_ID}
    answers(monkeypatch, "1.1 2.5")
    assert main(["acoustic", "mark", "pilot", "--prompt", "en-01"]) == 0
    assert storage.load(folder)[1]["en-01"] == [52800, 120000]
    for before, item in zip(originals, takes):
        assert np.array_equal(before, storage.read_pcm(folder, item))
    dataset.write_json(folder / "marks.json", {"en-01": [100, 0]})
    with pytest.raises(ValueError, match="annotation"):
        storage.load(folder)


def test_timed_take(monkeypatch):
    pcm, times, _ = take(None, None, 8)
    monkeypatch.setattr(live, "frames", lambda *a, **kw: zip(times, pcm.reshape(-1, 960)))
    monkeypatch.setattr(live, "monotonic", lambda: 3.2)
    raw, arrivals, events = live.receive("duck", lambda samples: "speech", 8)
    assert np.array_equal(raw, pcm)
    assert arrivals == times
    assert events == [{"start": 38400, "end": 124800, "time": 3.2}]

def test_private_report_and_integrity(folder, monkeypatch, capsys):
    from denise_vr.acoustic import replay

    answers(monkeypatch, "n", "a", "", "a", "q")
    assert main(ARGS) == 0
    answers(monkeypatch, "1 2")
    assert main(["acoustic", "mark", "pilot"]) == 0
    monkeypatch.setattr(replay, "turbo", lambda: (lambda samples: "private speech", MODEL))
    monkeypatch.setattr(replay, "host_info", lambda: {"chip": "Replay"})
    capsys.readouterr()
    args = ["acoustic", "replay", "pilot"]
    assert main(args) == 0
    out = capsys.readouterr()
    assert "private speech" not in out.out + out.err and "Denise" not in out.out
    report = next(folder.glob("acoustic-report-*.json"))
    data = json.loads(report.read_bytes())
    assert data["model"] == MODEL and len(data["dataset_sha256"]) == 64
    assert data["capture_host"]["chip"] == "Test" and data["replay_host"]["chip"] == "Replay"
    assert data["summary"]["receiver"]["median_ms"] == 1220
    assert data["summary"]["annotated"] == 1
    assert data["takes"][1]["automatic"]["text"] == "private speech"
    assert report.stat().st_mode & 0o077 == 0
    assert main(args) == 0
    next(folder.glob("*.wav")).write_bytes(b"corrupt")
    assert main(args) == 1
    assert len(list(folder.glob("acoustic-report-*.json"))) == 2

def test_record_settings_and_old_session_replay(folder, monkeypatch):
    from denise_vr.acoustic import replay

    answers(monkeypatch, "", "a", "q")
    assert main([*ARGS, "--threshold", "0.0008", "--buffer-profile", "short"]) == 0
    data, _ = storage.load(folder)
    assert data["threshold"] == 0.0008 and data["buffer_profile"] == "short"
    kwargs = recorder.receive.call_args.kwargs
    assert not kwargs["shared"] and kwargs["buffer_profile"] == "short"
    assert kwargs["detector"].info == data["detector"] == {
        "name": "rms", "version": 1, "threshold": 0.0008}
    assert main([*ARGS, "--threshold", "0.0008"]) == 1
    assert main([*ARGS, "--buffer-profile", "short"]) == 1

    # Reproduce the previous manifest format, with no buffer field and a quiet take.
    data.pop("buffer_profile")
    data.pop("detector")
    data["version"] = 1
    data["threshold"] = 0.01
    data["takes"] = []
    pcm, times, _ = take(None, None, storage.SPEECH_SECONDS)
    pcm[pcm != 0] = 33
    storage.accept(folder, data, "fr-01", pcm, times, [])
    dataset.write_json(folder / "marks.json", {"fr-01": [48000, 96000]})
    original = (folder / "acoustic.json").read_bytes()
    monkeypatch.setattr(replay, "turbo", lambda: (lambda samples: "Denise assis", MODEL))
    monkeypatch.setattr(replay, "host_info", lambda: {"chip": "Test"})
    baseline = json.loads(replay.replay("pilot").read_bytes())
    assert baseline["threshold"] == 0.01 and baseline["buffer_profile"] == "default"
    assert baseline["takes"][0]["missed"]
    assert main(["acoustic", "replay", "pilot", "--threshold", "0.0005"]) == 0
    comparison = next(r for p in folder.glob("acoustic-report-*.json")
                      if (r := json.loads(p.read_bytes()))["threshold"] == 0.0005)
    assert comparison["capture_threshold"] == 0.01 and not comparison["takes"][0]["missed"]
    assert comparison["dataset_sha256"] == baseline["dataset_sha256"]
    assert (folder / "acoustic.json").read_bytes() == original
    assert np.array_equal(storage.read_pcm(folder, data["takes"][0]), pcm)
    answers(monkeypatch, "", "a", "q")
    assert main([*ARGS, "--threshold", "0.01"]) == 0
    resumed, _ = storage.load(folder)
    assert resumed["version"] == 1 and len(resumed["takes"]) == 2


def test_live_quiet_signal_preserved(monkeypatch):
    pcm, times, _ = take(None, None, storage.SPEECH_SECONDS)
    pcm[pcm != 0] = 33

    def frames(target, seconds, *, stop, shared, buffer_profile):
        assert shared and buffer_profile == "short"
        yield from zip(times, pcm.reshape(-1, 960))

    monkeypatch.setattr(live, "frames", frames)
    monkeypatch.setattr(live, "monotonic", lambda: 3.2)
    decode = Mock(return_value="speech")
    for threshold, count in [(0.01, 0), (0.0005, 1)]:
        raw, _, events = live.receive("duck", decode, 8, shared=True, threshold=threshold,
                                      buffer_profile="short")
        assert len(events) == count
        assert np.array_equal(raw, pcm)
    decode.assert_called_once()
    assert np.max(np.abs(decode.call_args.args[0])) < 0.002


def test_silero_recording_and_model_free_annotations(folder, monkeypatch):
    from denise_vr.acoustic import silero

    args = [*ARGS, "--shared", "--buffer-profile", "short", "--detector", "silero"]
    model = Mock(version="1.32.0")
    factory = Mock(return_value=model)
    monkeypatch.setattr(silero, "Model", factory)
    assert main([*args, "--threshold", "0.01"]) == 1
    factory.assert_not_called()
    answers(monkeypatch, "n", "", "", "a", "q")
    assert main(args) == 0
    data, _ = storage.load(folder)
    assert data["version"] == 2 and data["threshold"] is None
    assert data["detector"]["sha256"] == silero.SHA256
    assert data["detector"]["onnxruntime"] == "1.32.0"
    assert recorder.receive.call_args.kwargs["shared"]
    assert len(list(folder.glob("*.wav"))) == 1
    assert storage.read_pcm(folder, data["takes"][0]).tobytes() == take(None, None, 8)[0].tobytes()
    recorder.receive.reset_mock()
    assert main(args[:-2]) == 1
    model.version = "other"
    assert main(args) == 1
    recorder.receive.assert_not_called()
    model.version = "1.32.0"
    answers(monkeypatch, "", "a", "q")
    assert main(args) == 0
    factory.side_effect = AssertionError("Marking should not load a model")
    answers(monkeypatch, "1 2", "1 2")
    assert main(["acoustic", "mark", "pilot"]) == 0
    data, marks = storage.load(folder)
    assert len(marks) == 2
    data["detector"]["sha256"] = "wrong"
    dataset.write_json(folder / "acoustic.json", data)
    with pytest.raises(ValueError, match="detector"):
        storage.load(folder)



@pytest.mark.parametrize("capture", ["rms", "silero"])
def test_paired_replay_and_attribution(capture, folder, monkeypatch, capsys):
    from denise_vr.acoustic import replay, silero, stream

    monkeypatch.setattr(silero, "Model", lambda: Mock(version="1.32.0", probability=lambda f: 0))
    answers(monkeypatch, "n", "a", "", "a", "q")
    assert main([*ARGS, "--detector", capture]) == 0
    answers(monkeypatch, "1 2")
    assert main(["acoustic", "mark", "pilot"]) == 0
    original = (folder / "acoustic.json").read_bytes()
    forbid = Mock(side_effect=AssertionError("Unexpected capture"))
    monkeypatch.setattr(stream, "frames", forbid)
    monkeypatch.setattr(live, "frames", forbid)
    monkeypatch.setattr(live, "receive", forbid)
    decode = Mock(return_value="Denise assis")
    monkeypatch.setattr(replay, "turbo", lambda: (decode, MODEL))
    monkeypatch.setattr(replay, "host_info", lambda: {})
    capsys.readouterr()
    other = "silero" if capture == "rms" else "rms"
    default = json.loads(replay.replay("pilot").read_bytes())
    assert default["replay_detector"]["name"] == capture
    assert main(["acoustic", "replay", "pilot", "--detector", other]) == 0
    output = capsys.readouterr()
    assert "Denise assis" not in output.out + output.err
    assert f"Capture and receiver timing | {capture}" in output.out
    assert decode.call_count == 3  # Two marked controls and one automatic RMS event.
    reports = list(folder.glob("acoustic-report-*.json"))
    assert len(reports) == 2 and all(not p.stat().st_mode & 0o077 for p in reports)
    for path in reports:
        report = json.loads(path.read_bytes())
        assert report["dataset_sha256"] == default["dataset_sha256"]
        assert report["capture_detector"]["name"] == report["receiver_detector"] == capture
        summary = report["summary"]
        assert summary["receiver"]["median_ms"] == 1220
        assert summary["offline_detector_per_take"]["count"] == 2
        assert summary["noise"]["nonempty_per_min"] == 0
        assert summary["offline_marked"]["count"] == 1
        fr = summary["languages"]["fr"]
        assert fr["marked"]["exact"] == 1
        if report["replay_detector"]["name"] == "silero":
            assert summary["offline_events"] is None and fr["missed"] == 1
            assert fr["automatic"]["exact"] == 0 and fr["automatic"]["wer"] == 1
            assert report["threshold"] is None
        else:
            assert fr["automatic"]["equivalent"] == 1 and not fr["missed"]
            assert report["threshold"] == 0.0005
    assert (folder / "acoustic.json").read_bytes() == original
    args = [] if capture == "silero" else ["--detector", "silero"]
    assert main(["acoustic", "replay", "pilot", *args, "--threshold", "0.01"]) == 1
    forbid.assert_not_called()
