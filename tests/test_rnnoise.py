import json
from unittest.mock import Mock

import numpy as np
import pytest

from denise_vr.benchmark import rnnoise as rn
from denise_vr.benchmark import dataset, mixtures, rnnoise_benchmark as bench
from denise_vr.benchmark.rnnoise_report import analyze


@pytest.fixture
def library(tmp_path, monkeypatch):
    binary = tmp_path / rn.LIBRARY
    binary.write_bytes(b"test library")
    (tmp_path / "build.json").write_text(json.dumps({**rn.PIN, "library_sha256": rn.digest(binary)}))
    lib = Mock()
    lib.rnnoise_get_frame_size.return_value = rn.FRAME
    monkeypatch.setattr(rn.ctypes, "CDLL", Mock(return_value=lib))
    return lib


@pytest.mark.parametrize("problem", ["missing", "tampered", "weights", "abi", "frame"])
def test_preflight(library, tmp_path, problem):
    if problem == "missing":
        (tmp_path / rn.LIBRARY).unlink()
    elif problem == "tampered":
        (tmp_path / rn.LIBRARY).write_bytes(b"other")
    elif problem == "weights":
        (tmp_path / "build.json").write_text("{}")
    elif problem == "abi":
        del library.rnnoise_process_frame
    else:
        library.rnnoise_get_frame_size.return_value = 240
    with pytest.raises(RuntimeError, match="prepare_rnnoise"):
        rn.Model(tmp_path)
    if problem in ("missing", "tampered", "weights"):
        rn.ctypes.CDLL.assert_not_called()


def test_state_per_clip(library, tmp_path):
    model = rn.Model(tmp_path)
    pcm = np.full(960, .125, np.float32)
    library.rnnoise_create.side_effect = [1, 2, 3, None]
    library.rnnoise_process_frame.side_effect = lambda state, dst, src: np.copyto(dst, src)
    for _ in range(2):
        np.testing.assert_array_equal(model.process(pcm), pcm)
    assert [c.args[0] for c in library.rnnoise_process_frame.call_args_list] == [1, 1, 2, 2]
    library.rnnoise_process_frame.side_effect = KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        model.process(pcm)
    with pytest.raises(RuntimeError, match="state"):
        model.process(pcm)
    assert [c.args[0] for c in library.rnnoise_destroy.call_args_list] == [1, 2, 3]


@pytest.fixture
def pilot(complete_set, make_session):
    make_session("idle", motion="stationary", count=2, version=1)
    make_session("walk1", count=2)
    make_session("walk2", count=2)
    return complete_set


SOURCES = [("stationary", "idle"), ("slow", "walk1"), ("fast", "walk2")]


class Passthrough:
    identity = {"revision": "fixture"}

    def process(self, pcm):
        self.input = pcm.copy()
        return np.roll(pcm, bench.DELAY)


def test_selection(pilot):
    fingerprint, examples = bench.mixtures.prepare(["test"], SOURCES[::-1])
    expected, _ = mixtures.prepare(["test"], SOURCES)
    assert fingerprint == expected and len(examples) == 66
    for record, raw in examples[:3]:
        _, details = bench.windows(raw, Passthrough())
        assert details["sha256"]["raw"] == record["mixture_sha256"]
    with pytest.raises(ValueError):
        bench.mixtures.prepare(["test"], SOURCES[:-1])


@pytest.mark.parametrize("length", [1, 159, 160, 161, 8193])
def test_matched_paths(length):
    raw = np.zeros(length, np.float32)
    raw[[0, length // 2, -1]] = .000012
    original = raw.copy()
    model = Passthrough()
    windows, detail = bench.windows(raw, model)
    np.testing.assert_array_equal(raw, original)
    assert windows["raw"] is raw
    assert all(x.shape == raw.shape and x.dtype == np.float32 for x in windows.values())
    np.testing.assert_array_equal(windows["converted"], windows["rnnoise"])
    assert detail["padding_samples"] == -(length * 3) % rn.FRAME
    assert len(model.input) == detail["frames"] * rn.FRAME
    assert not model.input[length * 3:].any()
    assert .39 < model.input[0] < .40
    if length > 1:
        peaks = np.argsort(abs(windows["rnnoise"]))[-3:]
        np.testing.assert_array_equal(np.sort(peaks), np.flatnonzero(original))


@pytest.mark.parametrize("bad", [np.nan, np.inf, 1, -1])
def test_bad_input(bad):
    with pytest.raises(ValueError):
        bench.windows(np.array([bad], np.float32), Passthrough())


@pytest.mark.parametrize("problem", ["nan", "short", "clipped"])
def test_bad_output(problem):
    model = Mock()
    model.process.side_effect = lambda x: (x[:-1] if problem == "short" else
                                          np.full_like(x, np.nan if problem == "nan" else 40000))
    with pytest.raises(ValueError):
        bench.windows(np.zeros(160, np.float32), model)


@pytest.mark.skipif(not (rn.ROOT / rn.LIBRARY).exists(), reason="Optional native RNNoise build")
def test_native_delay_and_boundaries():
    model = rn.Model()
    for at in (0, 4801, 9599):
        impulse = np.zeros(9600 + bench.DELAY, np.float32)
        impulse[at] = 100
        assert np.argmax(abs(model.process(impulse))) == at + bench.DELAY
    silent = np.zeros(8001, np.float32)
    assert not bench.windows(silent, model)[0]["rnnoise"].any()
    for at in (0, 4000, 8000):
        x = silent.copy()
        x[at] = .003
        result = bench.windows(x, model)[0]["rnnoise"]
        assert result.shape == x.shape and np.argmax(abs(result)) == at
        np.testing.assert_array_equal(result, bench.windows(x, model)[0]["rnnoise"])


def test_three_decodes_per_seed(monkeypatch):
    from contextlib import nullcontext

    mx = Mock()
    seen, attempts = [], []
    monkeypatch.setattr(bench, "observe_attempts", lambda: nullcontext(attempts))

    def decode(x):
        seen.append(x)
        attempts.extend([0, .2])
        return ""

    raw = np.zeros(1601, np.float32)
    rows = bench.evaluate([({}, raw)] * 2, Passthrough(), decode, mx)
    assert len(seen) == 31 and seen[0] is raw
    assert all(x.shape == raw.shape for x in seen)
    assert [c.args[0] for c in mx.random.seed.call_args_list] == [
        42, *[seed for seed in range(42, 47) for _ in range(3)] * 2]
    assert rows[0]["trials"][0]["order"] == list(bench.ARMS)
    assert rows[1]["trials"][0]["order"] == rows[0]["trials"][1]["order"]
    assert [t["order"][0] for t in rows[0]["trials"][:3]] == list(bench.ARMS)
    for row in rows:
        assert all(row["processing"][k] >= 0 for k in ("conversion_ms", "filter_ms"))
        for trial in row["trials"]:
            assert all(arm["retries"] == 1 and arm["temperatures"] == [0, .2] and
                       arm["decode_ms"] >= 0 for arm in trial["arms"].values())


@pytest.fixture
def triples():
    records = []
    for label, _ in SOURCES:
        for p in dataset.PROMPTS:
            trials = []
            for seed in bench.SEEDS:
                arms = {a: dict(text=p.reference, decode_ms=1, retries=0, temperatures=[0])
                        for a in bench.ARMS}
                if label == "stationary" and p.id == "fr-03":
                    arms["raw"]["text"] = "Denise dit oui"
                    if seed == 42:
                        arms["converted"]["text"] = arms["rnnoise"]["text"] = ""
                if label == "slow" and p.id == "en-01":
                    arms["raw"]["text"] = arms["converted"]["text"] = ""
                if label == "fast" and p.id == "fr-09":
                    arms["rnnoise"]["text"] = ""
                trials.append(dict(arms=arms, seed=seed, order=list(arms)))
            records.append(dict(source=dict(session="test", id=p.id, condition=label, snr_db=-5),
                                processing=dict(filter_ms=2, conversion_ms=1), trials=trials))
    return records


def test_changes(triples):
    summary = analyze(triples, ["test"])
    assert summary["triples"] == 330 and summary["decodes"] == 990
    assert summary["stationary_regressions"] == ["raw_to_converted", "raw_to_rnnoise"]
    group = summary["by_session"]["test"]
    fr = group["stationary"]["languages"]["fr"]
    assert fr["arms"]["rnnoise"]["empty"] == 1
    assert fr["arms"]["rnnoise"]["wer_sd_pp"] > 0
    diff = fr["comparisons"]
    assert diff["raw_to_rnnoise"]["exact"]["gained"] == 4
    assert diff["raw_to_rnnoise"]["equivalent"]["lost"] == 1
    assert diff["converted_to_rnnoise"]["equivalent"]["lost"] == 0
    en = group["slow"]["languages"]["en"]["comparisons"]["converted_to_rnnoise"]
    assert en["equivalent"]["gained"] == 5 and en["equivalent"]["gained_clips"] == 1
    conversation = group["fast"]["languages"]["fr"]
    assert conversation["arms"]["rnnoise"]["mean_wer"] > 0
    assert not conversation["comparisons"]["raw_to_rnnoise"]["exact"]["lost"]


@pytest.mark.parametrize("bad", ["example", "duplicate", "seed", "order", "arm", "retry"])
def test_incomplete(triples, bad):
    trial = triples[0]["trials"][0]
    if bad == "example":
        triples.pop()
    elif bad == "duplicate":
        triples.append(triples[-1])
    elif bad == "seed":
        trial["seed"] += 1
    elif bad == "order":
        trial["order"][-1] = "raw"
    elif bad == "arm":
        del trial["arms"]["converted"]
    else:
        trial["arms"]["raw"]["retries"] = 1
    with pytest.raises(ValueError):
        analyze(triples, ["test"])


def test_offline_cli(pilot, monkeypatch, capsys):
    import sys
    from contextlib import nullcontext
    from types import SimpleNamespace
    from denise_vr.cli import main
    from denise_vr.recognition import DECODE_OPTIONS

    args = ["benchmark", "rnnoise", "--speech", "test", "--stationary", "idle",
            "--slow", "walk1", "--fast", "walk2"]
    files = set(dataset.ROOT.rglob("*.wav"))
    options = DECODE_OPTIONS.copy()
    monkeypatch.setattr(bench, "host_info", lambda: {"chip": "fixture"})
    monkeypatch.setattr(bench.rnnoise, "Model", Mock(side_effect=RuntimeError("missing RNNoise")))
    assert main(args) == 1
    monkeypatch.setattr(bench.rnnoise, "Model", Passthrough)
    monkeypatch.setattr(bench.live, "turbo", Mock(side_effect=ValueError("missing Turbo")))
    assert main(args) == 1
    assert not list(pilot.glob("rnnoise-*.json"))

    mx = Mock()
    monkeypatch.setitem(sys.modules, "mlx", SimpleNamespace(core=mx))
    monkeypatch.setitem(sys.modules, "mlx.core", mx)
    attempts = []
    monkeypatch.setattr(bench, "observe_attempts", lambda: nullcontext(attempts))

    def decode(samples):
        attempts.append(0.)
        return "private transcription"

    monkeypatch.setattr(bench.live, "turbo", lambda: (decode, {}))
    for _ in range(2):
        assert main(args) == 0
    output = capsys.readouterr()
    assert "private transcription" not in output.out + output.err
    assert "private-person" not in output.out + output.err
    assert "330 matched triples | 990 decodes" in output.out
    paths = list(pilot.glob("rnnoise-*.json"))
    assert len(paths) == 2 and all(p.stat().st_mode & 0o077 == 0 for p in paths)
    report = json.loads(paths[0].read_bytes())
    assert report["synthetic"] and report["summary"]["triples"] == 330
    assert report["decoding"]["language"] == "auto" and DECODE_OPTIONS == options
    assert report["selection_sha256"] == mixtures.prepare(["test"], SOURCES)[0]
    first = report["examples"][0]
    assert first["source"]["session"] == "test"
    assert first["source"]["start_16k"] < first["source"]["end_16k"]
    assert first["source"]["mixture_sha256"] == first["processing"]["sha256"]["raw"]
    assert first["trials"][0]["seed"] == 42
    assert first["trials"][0]["arms"]["rnnoise"]["text"] == "private transcription"

    monkeypatch.setattr(bench.live, "turbo", lambda: (Mock(side_effect=KeyboardInterrupt), {}))
    assert main(args) == 130
    monkeypatch.setattr(bench, "evaluate", lambda *args: [])
    assert main(args) == 1
    assert set(pilot.glob("rnnoise-*.json")) == set(paths)
    assert set(dataset.ROOT.rglob("*.wav")) == files
