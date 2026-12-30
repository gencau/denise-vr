from unittest.mock import MagicMock

import numpy as np

from denise_vr.benchmark import runner
from denise_vr.benchmark.prompts import PROMPTS


def test_identical_audio_and_language_hints(complete_set, monkeypatch):
    _, clips = runner.load_set(complete_set)
    worker_args = []
    calls = []
    pools = []

    def prepare(settings):
        def decode(samples):
            calls.append((settings.language, samples))
            return "test"
        return decode

    def submit(fn, name, mode, samples, languages):
        assert fn is runner.worker
        assert all(isinstance(s, np.ndarray) for s in samples)
        assert all(lang in {"auto", "fr", "en"} for lang in languages)
        worker_args.append((name, mode))
        result = runner.evaluate(name, mode, samples, languages, MagicMock())
        return MagicMock(result=lambda: result)

    def executor(max_workers, mp_context):
        assert max_workers == 1 and mp_context.get_start_method() == "spawn"
        if pools:
            pools[-1].__exit__.assert_called_once()
        pool = MagicMock()
        pool.__enter__.return_value.submit = submit
        pools.append(pool)
        return pool

    monkeypatch.setattr(runner, "prepare", prepare)
    monkeypatch.setattr(runner, "ProcessPoolExecutor", executor)
    results = runner.compare(clips)
    assert len(results) == len(pools) == 6
    assert worker_args == [(name, mode) for name in runner.MODELS for mode in ("auto", "fixed")]
    for result in results:
        assert len(result["rows"]) == len(clips)
        for i in [0, *range(len(clips))]:
            lang, waveform = calls.pop(0)
            assert waveform is clips[i]
            assert lang == ("auto" if result["mode"] == "auto" else PROMPTS[i].language)
    assert not calls


def test_clock_boundaries_and_peak(monkeypatch):
    events = []
    ticks = iter([0, 2, 3, 13, 14, 15, 16, 19])

    def clock():
        events.append("clock")
        return next(ticks)

    mx = MagicMock()
    mx.synchronize.side_effect = lambda: events.append("sync")
    mx.reset_peak_memory.side_effect = lambda: events.append("reset")
    mx.get_peak_memory.return_value = 12345
    monkeypatch.setattr(runner, "perf_counter", clock)
    monkeypatch.setattr(runner, "prepare", lambda _: lambda samples: "ok")
    result = runner.evaluate("small", "auto", [1, 2], ["auto", "auto"], mx)
    assert result["preparation_ms"] == 2000
    assert result["first_decode_ms"] == 10000
    assert result["median_ms"] == 2000 and result["slowest_ms"] == 3000
    assert result["peak_mlx_bytes"] == 12345
    assert len(result["rows"]) == 2
    assert events == ["sync", "reset", "clock", "sync", "clock"] + [
        "sync", "clock", "sync", "clock"
    ] * 3


def test_private_report_and_repeat_runs(complete_set, monkeypatch, capsys):
    import json
    import pytest
    from denise_vr.benchmark import report
    from denise_vr.cli import main

    monkeypatch.setattr(report.subprocess, "check_output",
                        lambda args, text: "1234" if args[-1] == "hw.memsize" else "M3")
    monkeypatch.setattr(runner, "check_models", lambda: dict.fromkeys(runner.MODELS, "fingerprint"))
    monkeypatch.setattr(runner, "prepare", lambda _: lambda samples: "Denise, ASSIS!")
    monkeypatch.setattr(runner, "compare", lambda samples: [
        runner.evaluate(name, mode, samples, ["auto"] * len(samples), MagicMock(get_peak_memory=lambda: 99))
        for name in runner.MODELS for mode in ("auto", "fixed")
    ])
    first = runner.run_session("test")
    original = first.read_bytes()
    second = runner.run_session("test")
    assert first != second and first.stat().st_mode & 0o777 == 0o600
    data = json.loads(original)
    assert data["host"]["chip"] == "M3" and data["host"]["ram_bytes"] == 1234
    assert data["host"]["packages"]["mlx-whisper"]
    assert data["decoding"]["seed"] == runner.SEED
    assert data["decoding"]["initial_prompt"] == "Denise, bonjour ! Hello, Denise!"
    assert data["dataset_sha256"] == json.loads(second.read_bytes())["dataset_sha256"]
    assert sum(len(r["rows"]) for r in data["runs"]) == 132
    row = data["runs"][0]["rows"][0]
    assert row["command_match"] and row["text"] == "Denise, ASSIS!"
    assert row["reference_words"] == row["recognized_words"] == ["denise", "assis"]
    output = capsys.readouterr().out
    assert "1/7" in output and "ASSIS" not in output
    monkeypatch.setattr(runner, "prepare", lambda _: MagicMock(side_effect=RuntimeError("failure")))
    assert main(["benchmark", "run", "test"]) == 1
    assert "small auto clip 1" in capsys.readouterr().err
    assert first.read_bytes() == original
    assert len(list(complete_set.glob("report-*.json"))) == 2
    with pytest.raises(ValueError, match="Incomplete model"):
        report.publish(complete_set, "", data["models"], [], 42)
