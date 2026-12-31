import shutil

import numpy as np
import pytest

from denise_vr.benchmark import dataset, mixtures
from denise_vr.benchmark import suppression_filter as filt
from denise_vr.benchmark.prompts import PROMPTS

SOURCES = [("stationary", "idle"), ("slow", "walk1"), ("fast", "walk2")]


@pytest.fixture
def pilot(complete_set, make_session):
    make_session("idle", motion="stationary", count=2, version=1)
    make_session("walk1", count=2)
    make_session("walk2", count=2)
    return complete_set


def test_selection(pilot):
    speech, noise = mixtures.inputs(["test"], SOURCES)
    assert len(speech["test"][2]) == 22
    assert [t[0]["buffer_profile"] for t in noise["stationary"]] == ["default"] * 2
    assert all(len(takes) == 2 for takes in noise.values())
    with pytest.raises(ValueError, match="Duplicate"):
        shutil.copytree(pilot, pilot.parent / "copy")
        mixtures.inputs(["test", "copy"], SOURCES)
    with pytest.raises(ValueError, match="Incomplete"):
        dataset.session_dir("empty", create=True)
        mixtures.inputs(["empty"], SOURCES)
    next(pilot.glob("*.wav")).write_bytes(b"broken")
    with pytest.raises(ValueError, match="changed"):
        mixtures.inputs(["test"], SOURCES)


@pytest.mark.parametrize("problem", ["background", "motion", "duplicate", "missing", "silent",
                                     "clipped", "corrupt"])
def test_bad_noise_sources(pilot, make_session, problem):
    sources = SOURCES.copy()
    opts = {"count": 2}
    if problem == "background":
        opts["background"] = "other"
    if problem == "motion":
        opts["motion"] = "stationary"
    if problem == "missing":
        opts["count"] = 1
    if problem in ("silent", "clipped"):
        opts["pcm"] = np.full(720000, 32767 if problem == "clipped" else 0, np.int16)
    folder = make_session("extra", **opts)
    if problem == "corrupt":
        next(folder.glob("*.wav")).write_bytes(b"broken")
    sources[-1] = ("fast", "walk1" if problem == "duplicate" else "extra")
    with pytest.raises(ValueError):
        mixtures.inputs(["test"], sources)


def test_schedule_and_offsets(pilot):
    _, examples = mixtures.prepare(["test"], SOURCES[::-1])
    assert len(examples) == 66
    for lang in ("fr", "en"):
        picks = [r for r, _ in examples if r["id"].startswith(lang)]
        for condition, _ in SOURCES:
            ids = [r["noise"]["id"] for r in picks if r["condition"] == condition]
            assert set(ids) == {"noise-1", "noise-2"} and len(ids) == 11
    for p in PROMPTS:
        rows = [r for r, _ in examples if r["id"] == p.id]
        assert len({r["start_16k"] for r in rows}) == len({r["speech_gain"] for r in rows}) == 1
        assert all(r["start_16k"] >= 48000 and r["end_16k"] <= 240000 for r in rows)


def test_mix_snr_and_retained_noise():
    clip = np.full(16000, 0.1, np.float32)
    background = np.full(48000, 0.002, np.float32)
    background[2000:3000] *= 2
    before = background.copy()
    mixed, ref = mixtures.mix(clip, background, "one")
    np.testing.assert_array_equal(background, before)
    np.testing.assert_array_equal(mixed[:16000], before[:16000])
    np.testing.assert_array_equal(mixed[-16000:], before[-16000:])
    np.testing.assert_allclose(mixed[16000:32000], 0.003, atol=1e-8)
    assert ref["snr_db"] == pytest.approx(-6.0206, abs=0.001)


@pytest.mark.parametrize("level,length", [(0.9999, 48000), (0, 48000), (np.nan, 48000),
                                          (np.inf, 48000), (0.01, 47999)])
def test_bad_mixture(level, length):
    with pytest.raises(ValueError):
        mixtures.mix(np.ones(16000, np.float32), np.full(length, level, np.float32), "one")


def test_stable_fingerprint_and_evidence(pilot):
    other = dataset.session_dir("more", create=True)
    for i, p in enumerate(PROMPTS):
        dataset.accept(other, p, np.full(3200, (i + 1) / 250), 16000)
    originals = {f: f.read_bytes() for f in dataset.ROOT.rglob("*") if f.is_file()}
    a, samples = mixtures.prepare(["test", "more"], SOURCES)
    b, reordered = mixtures.prepare(["more", "test"], SOURCES[::-1])
    assert a == b and len(a) == 64
    for (ref, audio), (again, second) in zip(samples, reordered, strict=True):
        assert ref == again
        np.testing.assert_array_equal(audio, second)
    assert all(f.read_bytes() == payload for f, payload in originals.items())
    single, _ = mixtures.prepare(["test"], SOURCES)
    assert a != single
    path = next(other.glob("*.wav"))
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        mixtures.prepare(["more", "test"], SOURCES)


class Scripted:
    version = "fixture"

    def __init__(self, probabilities=()):
        self.probabilities = probabilities
        self.frames = []

    def reset(self):
        self.script = iter(self.probabilities)

    def probability(self, frame):
        self.frames.append(frame.copy())
        return next(self.script, 0.0)


def test_vad_freeze_reset_and_frame_overlap():
    probabilities = [0.19] * 6 + [0.2, 0.8] + [0.01] * 5
    model = Scripted(probabilities)
    pcm = np.arange(len(probabilities) * 512 + 17, dtype=np.float32)
    expected = [False] * 4 + [True] * 2 + [False] * 6 + [True]
    assert filt.eligible_frames(pcm, model) == expected
    np.testing.assert_array_equal(np.concatenate(model.frames), pcm[:-17])
    assert not filt.can_update(expected, -256)
    assert not filt.can_update(expected, 4 * 512 - 256)
    assert filt.can_update(expected, 4 * 512 + 256)
    assert not filt.can_update(expected, 6 * 512 - 256)
    assert not filt.can_update(expected, 12 * 512 + 256)
    assert filt.eligible_frames(pcm, model) == expected


@pytest.mark.parametrize("length", [1, 255, 256, 257, 511, 512, 16000, 16384, 16641])
def test_unity_overlap_and_boundaries(length, monkeypatch):
    x = np.random.default_rng(10).normal(0, 0.01, length).astype(np.float32)
    x[0], x[-1] = 0.75, -0.5
    original = x.copy()
    monkeypatch.setattr(filt, "spectral_gain", lambda p, e, g: np.ones_like(g))
    y, updates = filt.attenuate(x, [True] * (length // 512))
    assert len(y) == len(x) and y.dtype == np.float32
    assert updates == max(0, 2 * (length // 512) - 1)
    np.testing.assert_allclose(y, original, atol=1e-7)
    np.testing.assert_array_equal(x, original)


def test_attenuation_and_frozen_estimate(monkeypatch):
    x = np.random.default_rng(11).normal(0, 0.01, 64000).astype(np.float32)
    eligibility = [True] * 30 + [False] * 95
    estimates = []
    real = filt.spectral_gain

    def observe(power, estimate, previous):
        estimates.append(estimate.copy())
        gain = real(power, estimate, previous)
        assert np.isfinite(gain).all() and gain.min() >= 0.5 and gain.max() <= 1
        return gain

    monkeypatch.setattr(filt, "spectral_gain", observe)
    y, updates = filt.attenuate(x, eligibility)
    assert updates == 59 and np.mean(y[20000:]**2) < 0.85 * np.mean(x[20000:]**2)
    np.testing.assert_array_equal(estimates[-1], estimates[-100])
    silent = np.zeros_like(x)
    np.testing.assert_array_equal(filt.attenuate(silent, eligibility)[0], silent)
    np.testing.assert_array_equal(filt.attenuate(x, eligibility)[0], y)
    np.testing.assert_array_equal(filt.attenuate(x, [False] * 125)[0], x)


def test_inactive_pair_preserves_both_inputs():
    x = np.full(8000, 0.1, np.float32)
    pair, stats = filt.paired_audio(x, Scripted([0.9] * 16))
    assert not stats["active"] and stats["updates"] == 0 and stats["filter_ms"] >= 0
    assert not np.shares_memory(pair["control"], pair["filtered"])
    np.testing.assert_array_equal(pair["control"], pair["filtered"])


def test_decode_pairs_and_warmup(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import Mock
    from denise_vr.benchmark import suppression as bench

    attempts = []
    monkeypatch.setattr(bench, "observe_attempts", lambda: nullcontext(attempts))
    mx = Mock()
    seen = []

    def decode(samples):
        seen.append(samples)
        attempts.extend([0.0, 0.2])
        return "test"

    clip = np.random.default_rng(9).normal(0, 0.01, 8192).astype(np.float32)
    out = bench.evaluate([({}, clip), ({}, clip)], Scripted(), decode, mx)
    assert len(seen) == 21 and seen[0] is clip
    assert seen[1] is clip and seen[4] is clip and seen[12] is clip
    assert all(len(x) == len(clip) for x in seen)
    assert [c.args[0] for c in mx.random.seed.call_args_list] == [
        42, *[seed for seed in range(42, 47) for _ in range(2)] * 2]
    assert out[0]["trials"][0]["order"] == out[1]["trials"][1]["order"] == list(bench.ARMS)
    for result in out:
        for trial in result["trials"]:
            assert all(arm["temperatures"] == [0, 0.2] and arm["retries"] == 1
                       and arm["decode_ms"] >= 0 for arm in trial["arms"].values())


def test_both_arms_reach_decoder_even_without_noise(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import Mock
    from denise_vr.benchmark import suppression as bench

    attempts = []
    monkeypatch.setattr(bench, "observe_attempts", lambda: nullcontext(attempts))
    calls = []

    def decode(x):
        attempts.append(0)
        calls.append(x)
        return ""

    x = np.ones(1600, np.float32) / 100
    result, = bench.evaluate([({}, x)], Scripted(), decode, Mock())
    assert not result["filter"]["active"] and len(calls) == 11
    assert all(np.array_equal(c, x) for c in calls)


@pytest.fixture
def trials():
    def row(text):
        return {"text": text, "decode_ms": 2, "retries": 0, "temperatures": [0]}

    records = []
    for label, _ in SOURCES:
        for prompt in PROMPTS:
            ref = dict(session="test", id=prompt.id, condition=label, snr_db=-3)
            runs = []
            for seed in range(42, 47):
                before = after = prompt.reference
                if prompt.id == "fr-03":
                    before = "Denise dit oui"
                    if label == "stationary" and seed == 42:
                        after = ""
                if prompt.id == "en-02" and label == "fast":
                    before = ""
                if prompt.id == "fr-09" and label == "slow":
                    after = ""
                runs.append(dict(seed=seed, order=["control", "filtered"],
                                 arms={"control": row(before), "filtered": row(after)}))
            records.append({"source": ref, "filter": {"filter_ms": 1, "active": True},
                            "trials": runs})
    return records


def test_paired_counts_and_regressions(trials):
    from denise_vr.benchmark.suppression_report import analyze

    stats = analyze(trials, ["test"])
    assert stats["pairs"] == 330 and stats["unique_clips"] == 22
    assert stats["stationary_regression"]
    fr = stats["by_session"]["test"]["stationary"]["languages"]["fr"]
    assert fr["clips"] == 11 and fr["pairs"] == 55
    assert fr["equivalent"]["lost"] == fr["filtered"]["empty"] == 1
    assert fr["exact"]["gained"] == 4 and fr["exact"]["missed"] == 1
    assert fr["filtered"]["wer_sd_pp"] > 0 and fr["control"]["wer_sd_pp"] == 0
    assert fr["filtered"]["per_seed"][0]["word_edits"] == 3
    slow = stats["conditions"]["slow"]["languages"]["fr"]
    assert slow["filtered"]["mean_wer"] > 0 and slow["equivalent"]["lost"] == 0
    fast = stats["conditions"]["fast"]["languages"]["en"]
    assert fast["exact"]["gained"] == 5 and fast["equivalent"]["gained_clips"] == 1
    assert fast["equivalent"]["retained"] == 30 and fast["filtered"]["mean_wer"] == 0


@pytest.mark.parametrize("fault", ["missing", "duplicate", "seed", "arm", "order", "retry"])
def test_reject_broken_matrix(trials, fault):
    from denise_vr.benchmark.suppression_report import analyze

    trial = trials[0]["trials"][0]
    if fault == "missing":
        trials.pop()
    elif fault == "duplicate":
        trials[-1] = trials[0]
    elif fault == "seed":
        trial["seed"] = 43
    elif fault == "arm":
        del trial["arms"]["filtered"]
    elif fault == "order":
        trial["order"] = ["filtered", "filtered"]
    else:
        trial["arms"]["control"]["retries"] = 2
    with pytest.raises(ValueError):
        analyze(trials, ["test"])


def test_cli_reports_and_cancellation(pilot, monkeypatch, capsys):
    import json
    import sys
    from contextlib import nullcontext
    from types import SimpleNamespace
    from unittest.mock import Mock
    from denise_vr.benchmark import suppression as bench
    from denise_vr.cli import main
    from denise_vr.recognition import DECODE_OPTIONS

    args = ["benchmark", "suppression", "--speech", "test", "--stationary", "idle",
            "--slow", "walk1", "--fast", "walk2"]
    files = set(dataset.ROOT.rglob("*.wav"))
    settings = DECODE_OPTIONS.copy()
    monkeypatch.setattr(bench.silero, "Model", Mock(side_effect=RuntimeError("missing Silero")))
    assert main(args) == 1
    monkeypatch.setattr(bench.silero, "Model", Scripted)
    monkeypatch.setattr(bench.live, "turbo", Mock(side_effect=ValueError("missing Turbo")))
    assert main(args) == 1
    assert not list(pilot.glob("suppression-*.json"))
    mx = Mock()
    monkeypatch.setitem(sys.modules, "mlx", SimpleNamespace(core=mx))
    monkeypatch.setitem(sys.modules, "mlx.core", mx)
    monkeypatch.setattr(bench, "host_info", lambda: {"chip": "test"})
    attempts = []
    monkeypatch.setattr(bench, "observe_attempts", lambda: nullcontext(attempts))

    def decode(samples):
        attempts.append(0.0)
        return "private transcription"

    monkeypatch.setattr(bench.live, "turbo", lambda: (decode, {}))
    for _ in range(2):
        assert main(args) == 0
    output = capsys.readouterr()
    assert "private transcription" not in output.out + output.err
    assert "330 matched seed pairs" in output.out
    reports = list(pilot.glob("suppression-*.json"))
    assert len(reports) == 2 and all(p.stat().st_mode & 0o077 == 0 for p in reports)
    report = json.loads(reports[0].read_bytes())
    assert report["synthetic"] and report["summary"]["pairs"] == 330
    assert report["decoding"]["language"] == "auto" and DECODE_OPTIONS == settings
    assert "private transcription" in reports[0].read_text()
    monkeypatch.setattr(bench.live, "turbo", lambda: (Mock(side_effect=KeyboardInterrupt), {}))
    assert main(args) == 130
    assert set(pilot.glob("suppression-*.json")) == set(reports)
    assert files == set(dataset.ROOT.rglob("*.wav"))
