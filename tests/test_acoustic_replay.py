from unittest.mock import Mock

import numpy as np
import pytest

from denise_vr.acoustic import replay
from denise_vr.acoustic.signal import noise_rates, snr, spectrum
from denise_vr.acoustic.stream import RATE


def trial(raw, decode, bounds=(RATE, RATE * 2), key="fr-03"):
    timings = [i / 50 for i in range(len(raw) // 960)]
    take = {"id": key, "emissions": [], "arrivals": timings}
    return replay.evaluate(take, raw, {key: bounds} if bounds else {}, decode)


def test_miss_and_homophone():
    raw = np.zeros(4 * RATE, dtype=np.int16)
    raw[RATE:2*RATE] = 20
    decode = Mock(return_value="Denise dit oui")
    row = trial(raw, decode)
    assert row["missed"] and row["marked"]["equivalent_match"]
    assert not row["marked"]["command_match"] and row["marked"]["word_edits"] == 1
    assert row["automatic"]["word_edits"] == 3 and not row["automatic"]["equivalent_match"]
    decode.assert_called_once()
    (samples,) = decode.call_args.args
    assert len(samples) == 16000 and not decode.call_args.kwargs
    summary = replay.summarize([row])
    assert row["snr_db"] is None and row["timing_unavailable"]
    assert summary["receiver"] is None
    assert summary["languages"]["fr"]["automatic"]["wer"] == 1
    assert summary["languages"]["en"]["marked"]["wer"] is None


def test_split_outside_and_empty():
    raw = np.zeros(6 * RATE, dtype=np.int16)
    for sec in (1, 2, 4):
        raw[sec*RATE:sec*RATE+9600] = 4000
    decode = Mock(side_effect=["Denise", "dis oui", "ignored", ""])
    row = trial(raw, decode, (RATE, 2*RATE+9600))
    assert row["extra_fragments"] == row["outside"] == 1
    assert row["automatic"]["command_match"] and not row["marked"]["equivalent_match"]
    assert row["receiver_ms"] is None
    assert replay.summarize([row])["languages"]["fr"]["fragmented"] == 1


def test_unfinished_noise_and_spectrum():
    seconds = 15
    raw = np.full(RATE * seconds, 5000, dtype=np.int16)
    row = trial(raw, lambda samples: "spurious", None, "noise-1")
    summary = replay.summarize([row])
    assert summary["unfinished"] == summary["capped"] == 1
    assert summary["noise"]["nonempty_per_min"] == 4
    assert summary["languages"]["fr"]["automatic"]["commands"] == 0
    assert summary["prompts"] == 0
    tone = (10000 * np.sin(2 * np.pi * 750 * np.arange(RATE) / RATE)).astype(np.int16)
    assert spectrum(tone)["peak_hz"] == 750


def test_noise_denominators_and_snr():
    noise = [{"events": [{"text": "one"}, {"text": ""}], "levels": {"seconds": 15}},
             {"events": [{"text": ""}], "levels": {"seconds": 45}}]
    rates = noise_rates(noise)
    assert rates["triggers_per_min"] == 3 and rates["nonempty_per_min"] == 1
    assert noise_rates([])["triggers_per_min"] is None
    assert snr(0.11, 0.01, False) == (10, None)
    for power, clipped in [(0, False), (0.01, True), (0.11, False), (0.12, False)]:
        value, reason = snr(0.11, power, clipped)
        assert value is None and reason


def test_missing_annotations_and_separate_times(monkeypatch):
    raw = np.zeros(RATE * 4, dtype=np.int16)
    row = trial(raw, Mock(), None)
    assert row["unavailable"] and replay.summarize([row])["annotated"] == 0
    clock = iter([10.0, 10.125])
    monkeypatch.setattr(replay, "perf_counter", lambda: next(clock))
    row = trial(raw, lambda samples: "speech")
    assert row["marked"]["decode_ms"] == 125
    data = {"arrivals": [i / 50 for i in range(200)],
            "emissions": [{"start": 0, "end": 144000, "time": 3.2}]}
    assert replay.receiver_delay(data, RATE, RATE * 2) == (1220, None)
    data["emissions"][0]["time"] = 1
    assert replay.receiver_delay(data, RATE, RATE * 2)[0] is None

def test_matched_background_estimate():
    background = np.full(RATE * 2, 1000, dtype=np.int16)
    speech = np.full(RATE * 3, 3000, dtype=np.int16)
    speech[RATE * 2:] = 0
    noise = trial(background, lambda samples: "", None, "noise-1")
    row = trial(speech, lambda samples: "Denise dis oui")
    results = replay.summarize([row, noise])
    assert results["snr_count"] == 1
    assert results["median_snr_db"] == 9.03
    assert results["noise_rms_median_dbfs"] == -30.31
