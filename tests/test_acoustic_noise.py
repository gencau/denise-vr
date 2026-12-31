import json
import shutil

import numpy as np
import pytest

from denise_vr.acoustic import live, noise, noise_spectrum as spectrum, storage
from denise_vr.acoustic.stream import BLOCK, RATE
from denise_vr.benchmark import dataset

N = RATE * storage.NOISE_SECONDS


@pytest.fixture
def make_session(tmp_path, monkeypatch):
    monkeypatch.setattr(dataset, "ROOT", tmp_path.resolve() / "private")

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected inference or live capture")

    monkeypatch.setattr(live, "turbo", forbidden)
    monkeypatch.setattr(live, "frames", forbidden)
    monkeypatch.setattr("denise_vr.acoustic.silero.Model", forbidden)
    rng = np.random.default_rng(11)

    def make(name="pilot", *, motion="walking", background="quiet", version=2,
             count=1, speech=False, pcm=None, arrivals=None):
        folder = dataset.session_dir(name, create=True, acoustic=True)
        data = dict(version=version, rate=RATE, threshold=0.0005, prompt_version=storage.VERSION,
                    condition=dict(motion=motion, background=background,
                                   distance_m=None, speaker="private-person"),
                    host={}, model=dict(weights_sha256=live.MODELS[live.TURBO][2],
                                        config_sha256=live.CONFIG_SHA256), takes=[])
        if version == 2:
            data.update(detector=storage.RMS(0.0005).info, buffer_profile="short")
        for i in range(count):
            raw = pcm if pcm is not None else rng.integers(-900, 900, N, dtype=np.int16)
            times = arrivals if arrivals is not None else [j / 50 for j in range(N // BLOCK)]
            storage.accept(folder, data, f"noise-{i+1}", raw, times, [])
        if speech:
            raw = np.ones(RATE * storage.SPEECH_SECONDS, np.int16)
            storage.accept(folder, data, "fr-01", raw, [i / 50 for i in range(len(raw) // BLOCK)], [])
        return folder

    return make


def test_only_noise_and_explicit_labels(make_session):
    make_session("slow", version=1, speech=True)
    make_session("still", motion="stationary")
    picks = list(noise.select([("stationary", "still"), ("unknown", "slow")]))
    assert [(r["id"], r["label"], r["buffer_profile"]) for r, _, _ in picks] == [
        ("noise-1", "unknown", "default"), ("noise-1", "stationary", "short")]
    assert all(len(pcm) == N for _, pcm, _ in picks)


def test_invalid_sources(make_session):
    folder = make_session()
    make_session("speech", count=0, speech=True)
    shutil.copytree(folder, folder.parent / "copy")
    for sources in ([], [("fast", "speech")], [("stationary", "pilot")],
                    [("slow", "pilot"), ("fast", "pilot")], [("turn", "pilot")],
                    [("slow", "pilot"), ("fast", "copy")], [("unknown", "../pilot")]):
        with pytest.raises(ValueError):
            list(noise.select(sources))


@pytest.mark.parametrize("damage", ["contents", "permissions"])
def test_invalid_audio(make_session, damage):
    wav = next(make_session().glob("*.wav"))
    if damage == "contents":
        wav.write_bytes(b"changed")
    else:
        wav.chmod(0o644)
    with pytest.raises(ValueError, match="changed|private"):
        list(noise.select([("unknown", "pilot")]))


def test_preserve_turn_and_source_bytes(make_session):
    folder = make_session(count=2)
    original = {p: p.read_bytes() for p in folder.iterdir()}
    sources = [("fast", "pilot")]
    picks = list(noise.select(sources, [("pilot", "noise-1", "2", "9")]))
    assert [(r["start"], r["end"]) for r, _, _ in picks] == [(2 * RATE, 9 * RATE), (0, N)]
    assert all(p.read_bytes() == contents for p, contents in original.items())
    assert noise.sample_ranges([("pilot", "noise-1", "0.00002", "0.00006")]) == {
        ("pilot", "noise-1"): (1, 3)}


@pytest.mark.parametrize("begin,end", [("-1", "4"), ("2", "2"), ("8", "4"), ("nan", "1"),
                                       ("0", "inf"), ("0", "15.01"), ("0", "0.000001")])
def test_invalid_range(begin, end):
    with pytest.raises(ValueError):
        noise.sample_ranges([("pilot", "noise-1", begin, end)])


def test_wrong_take_or_duplicate_range(make_session):
    make_session(speech=True)
    pick = ("pilot", "noise-1", "0", "1")
    for ranges in ([pick, pick], [("pilot", "fr-01", "1", "2")], [("other", "noise-1", "0", "2")]):
        with pytest.raises(ValueError):
            list(noise.select([("fast", "pilot")], ranges))


def test_coverage_by_background(make_session):
    make_session("old", count=4, version=1)
    make_session("slow")
    make_session("fast", count=2)
    make_session("room", motion="stationary", background="birds")
    sources = [("unknown", "old"), ("slow", "slow"), ("fast", "fast"), ("stationary", "room")]
    groups = noise.summarize([noise.measure(*s) for s in noise.select(sources)])
    status = {(g["background"], g["label"]): g["coverage"] for g in groups}
    assert status["quiet", "unknown"] == "reference"
    assert status["quiet", "slow"] == status["birds", "stationary"] == "partial"
    assert status["quiet", "fast"] == "complete"
    assert status["quiet", "stationary"] == status["birds", "slow"] == "missing"


def test_interval_levels_and_warnings(make_session):
    pcm = np.full(N, 16384, np.int16)
    pcm[RATE] = -32768
    pcm[5 * RATE] = 32767
    times = [i / 50 + (i >= 90) + (i >= 150) for i in range(N // BLOCK)]
    make_session(pcm=pcm, arrivals=times)
    picks = noise.select([("slow", "pilot")], [("pilot", "noise-1", "2", "9")])
    row = noise.measure(*next(picks))
    group = noise.summarize([row])[1]
    assert group["original_seconds"] == 15 and group["selected_seconds"] == 7
    assert group["original_gaps"] == group["original_clipped"] == 2
    assert group["gaps"] == group["clipped"] == 1
    assert group["rms_dbfs"] == -6.02 and group["peak_dbfs"] == 0
    assert row["selected"]["seconds"] == 7


def test_silence_is_unusable(make_session):
    make_session(count=2, pcm=np.zeros(N, np.int16))
    group = noise.summarize([noise.measure(*s) for s in noise.select([("slow", "pilot")])])[1]
    assert group["silent_takes"] == 2 and group["coverage"] == "partial"
    assert group["usable_seconds"] == 0 and group["selected_seconds"] == 30
    assert group["rms_dbfs"] is group["peak_dbfs"] is None


def tone(hz, seconds=1):
    return np.sin(2 * np.pi * hz * np.arange(spectrum.RATE * seconds) / spectrum.RATE)


def test_band_edges_and_nyquist():
    freq = np.array(spectrum.EDGES)
    fractions = spectrum.band_shares(freq, np.eye(len(freq)))
    np.testing.assert_array_equal(fractions, np.vstack((np.eye(6), np.eye(6)[-1])))


def test_equal_seconds_and_clipped_impulse():
    impact = np.zeros(spectrum.RATE)
    impact[8000] = 1
    quiet = tone(600, 2) * 1e-5
    aligned = spectrum.bands(np.r_[quiet, impact])
    separate = spectrum.pooled_bands([{"bands": spectrum.bands(s)} for s in (quiet, impact)])
    np.testing.assert_allclose(aligned["shares"], separate["shares"])
    assert 2/3 <= aligned["shares"][2] < 0.71
    assert sum(aligned["shares"]) == pytest.approx(1)
    assert separate["seconds"] == 3


def test_band_exclusions_and_quiet_tones():
    assert spectrum.bands(np.zeros(16000))["unavailable"]
    assert spectrum.bands(tone(60)[:-1])["unavailable"]
    result = spectrum.bands(np.r_[np.zeros(16000), tone(4200) * 1e-6, tone(40)[:200]])
    assert result["seconds"] == result["zero_power_seconds"] == 1
    assert result["trailing_samples"] == 200 and result["shares"][4] > 0.999


def pulsing(rate, seconds):
    return tone(500, seconds) * (1 + 0.6 * tone(rate, seconds))


def test_rhythm_tracks_level_changes():
    changing = np.r_[pulsing(2, 4), pulsing(3.5, 4)]
    peaks = spectrum.rhythm(changing)["peaks_hz"]
    assert len(peaks) == 5
    assert peaks[0] == pytest.approx(2, abs=0.02)
    assert peaks[-1] == pytest.approx(3.5, abs=0.02)
    stats = spectrum.pooled_rhythm([{"rhythm": spectrum.rhythm(pulsing(r, 4))} for r in (2, 3.5)])
    assert stats["windows"] == 2 and stats["median_hz"] == pytest.approx(2.75, abs=0.02)


def test_no_rhythm_on_constant_or_short_takes():
    for samples in (np.zeros(64000), np.ones(64000), tone(500, 4), pulsing(2, 3)):
        assert spectrum.rhythm(samples)["unavailable"]
    rows = [{"rhythm": spectrum.rhythm(pulsing(hz, 3))} for hz in (2, 3)]
    assert spectrum.pooled_rhythm(rows)["windows"] == 0


def test_rhythm_keeps_unknown_label(make_session):
    samples = np.arange(N) / RATE
    pcm = (1000 * np.sin(2 * np.pi * 500 * samples) *
           (1 + 0.5 * np.sin(2 * np.pi * 3.5 * samples))).astype(np.int16)
    make_session(pcm=pcm)
    row = noise.measure(*next(noise.select([("unknown", "pilot")])))
    assert row["source"]["label"] == "unknown"
    assert len(row["rhythm"]["peaks_hz"]) == 12
    assert row["bands"]["shares"][2] > 0.99


def test_portable_index_and_fresh_private_reports(make_session, monkeypatch):
    first = make_session("a", count=2)
    second = make_session("b", version=1)
    evidence = {p: p.read_bytes() for folder in [first, second] for p in folder.iterdir()}
    sources = [("unknown", "b"), ("fast", "a")]
    path, report = noise.profile(sources)
    assert path.parent == first and path.stat().st_mode & 0o077 == 0
    original = path.read_bytes()
    saved = json.loads(original)
    assert saved["schema_version"] == saved["analysis"]["version"] == 1
    assert len(saved["takes"]) == 3 and len(saved["selection_sha256"]) == 64
    assert b"private-person" not in original and str(first).encode() not in original
    assert b"emissions" not in original and b"transcript" not in original
    assert all(p.read_bytes() == payload for p, payload in evidence.items())
    assert sum(len(list(d.glob("*.wav"))) for d in (first, second)) == 3
    again, repeated = noise.profile(sources[::-1])
    digest = report["selection_sha256"]
    assert again != path and path.read_bytes() == original
    assert repeated["selection_sha256"] == digest
    relocated = dataset.ROOT.with_name("another-mac")
    shutil.copytree(dataset.ROOT, relocated)
    monkeypatch.setattr(dataset, "ROOT", relocated)
    assert noise.profile(sources)[1]["selection_sha256"] == digest
    assert noise.profile([("slow", "a"), ("unknown", "b")])[1]["selection_sha256"] != digest
    assert noise.profile(sources, [("b", "noise-1", 0, 14)])[1]["selection_sha256"] != digest


def test_no_publication_on_late_failure(make_session):
    first = make_session("a")
    second = make_session("b")
    sources = [("slow", "a"), ("fast", "b")]
    with pytest.raises(ValueError, match="Interval"):
        noise.profile(sources, [("b", "noise-3", 0, 5)])
    next(second.glob("*.wav")).write_bytes(b"broken")
    with pytest.raises(ValueError, match="changed"):
        noise.profile(sources)
    assert not list(first.parent.glob("*/noise-profile-*.json"))


def test_cli_complete_and_partial(make_session, capsys):
    from denise_vr.cli import main

    folder = make_session("motor-fast-01", count=2)
    make_session("motor-still-01", motion="stationary", count=2)
    make_session("motor-slow-01", count=2)
    make_session("walking-1m", count=4, version=1)
    command = ["acoustic", "noise-profile"]
    reference = ["--source", "unknown", "walking-1m"]
    assert main([*command, *reference]) == 0
    out = capsys.readouterr().out
    assert out.count(" | missing |") == 3 and "reference | 4 takes | 60/60 s" in out
    complete = [*command, "--source", "stationary", "motor-still-01",
                "--source", "slow", "motor-slow-01", "--source", "fast", "motor-fast-01", *reference]
    assert main(complete) == 0
    out = capsys.readouterr().out
    assert out.count(" | complete | 2 takes") == 3
    assert "private-person" not in out and "motor-fast-01" not in out and "noise-1" not in out
    assert "Rhythm" in out and "Power (30 s)" in out
    assert len(list(folder.glob("noise-profile-*.json"))) == 1
    assert main([*complete, "--interval", "motor-fast-01", "noise-1", "2", "9"]) == 0
    assert "fast | partial | 2 takes | 22/30 s" in capsys.readouterr().out


def test_cli_silence_and_invalid_input(make_session, capsys):
    from denise_vr.cli import main

    make_session(pcm=np.zeros(N, np.int16))
    command = ["acoustic", "noise-profile", "--source"]
    assert main([*command, "slow", "pilot"]) == 0
    out = capsys.readouterr().out
    assert "Digital silence" in out and "Bands unavailable" in out and "Rhythm unavailable" in out
    assert main([*command, "turn", "pilot"]) == 1
    with pytest.raises(SystemExit):
        main([*command, "slow", "pilot", "--target", "duck"])
