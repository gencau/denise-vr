from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from denise_vr.benchmark import runner
from denise_vr.benchmark.prompts import PROMPTS


def test_paired_schedule(complete_set, monkeypatch):
    _, clips = runner.load_set(complete_set)
    pools = []
    jobs = []

    def submit(fn, name, mode, samples, languages, seed):
        assert fn is runner.worker and samples is clips
        assert languages == [p.language if mode == "fixed" else "auto" for p in PROMPTS]
        jobs.append((name, mode, seed))
        return MagicMock(result=lambda: {"rows": [{} for _ in clips]})

    def executor(max_workers, mp_context):
        assert max_workers == 1 and mp_context.get_start_method() == "spawn"
        if pools:
            pools[-1].__exit__.assert_called_once()
        pool = MagicMock()
        pool.__enter__.return_value.submit = submit
        pools.append(pool)
        return pool

    monkeypatch.setattr(runner, "ProcessPoolExecutor", executor)
    results = runner.compare(clips, seeds=runner.SEEDS)
    assert len(results) == len(pools) == 30
    assert sum(len(r["rows"]) for r in results) == 660
    configs = [(name, mode) for name in runner.MODELS for mode in ("auto", "fixed")]
    for i, seed in enumerate(range(42, 47)):
        assert jobs[6*i:6*i+6] == [(*c, seed) for c in configs[i:] + configs[:i]]


def test_warmup_seed_reset(monkeypatch):
    events = []
    mx = MagicMock()
    mx.random.seed.side_effect = events.append

    model = SimpleNamespace(decode=lambda mel, options: None)
    monkeypatch.setattr(runner, "_loaded_model", lambda: model)

    def decode(sample):
        events.append(sample)
        for temperature in ([0, 0.2, 0.4, 0] if sample == 0 else [0]):
            model.decode(sample, SimpleNamespace(temperature=temperature))
        return "" if sample == 0 else "test"

    monkeypatch.setattr(runner, "prepare", lambda _: decode)
    samples = list(range(len(PROMPTS)))
    result = runner.evaluate("small", "auto", samples, ["auto"] * len(samples), mx, 46)
    assert events == [46, 0, 46, *samples]
    assert result["seed"] == 46
    assert result["rows"][0]["temperatures"] == [0, 0.2, 0.4, 0]
    assert result["rows"][0]["text"] == ""
    assert [r["retries"] for r in result["rows"]] == [2] + [0] * 21
    assert [r["id"] for r in result["rows"]] == [p.id for p in PROMPTS]


def test_failed_retry_restores_method(monkeypatch):
    class Fake:
        def decode(self, mel, options):
            raise ValueError("failed")

    model = Fake()
    monkeypatch.setattr(runner, "_loaded_model", lambda: model)
    with pytest.raises(ValueError, match="failed"):
        with runner.observe_attempts() as calls:
            model.decode(None, SimpleNamespace(temperature=0.2))
    assert calls == [0.2]
    assert "decode" not in vars(model)
    assert model.decode.__func__ is Fake.decode


def test_missing_observation_fails(monkeypatch):
    monkeypatch.setattr(runner, "_loaded_model", lambda: SimpleNamespace(decode=lambda: ""))
    monkeypatch.setattr(runner, "prepare", lambda _: lambda x: "")
    with pytest.raises(RuntimeError, match="No decoder calls observed for fr-01"):
        runner.evaluate("small", "auto", [1], ["auto"], MagicMock(), 42)


@pytest.mark.parametrize("expected,spoken,language,category,equivalent", [
    ("dis oui", "dit oui", "fr", "command", True),
    ("dis non", "dit non", "fr", "command", True),
    ("viens ici", "vient ici", "fr", "command", True),
    ("dis oui", "dit non", "fr", "command", False),
    ("dis non", "dit oui", "fr", "command", False),
    ("dis oui", "dit oui demain", "fr", "command", False),
    ("dis oui", "", "fr", "command", False),
    ("dis oui", "dit oui", "en", "command", False),
    ("dis oui", "dit oui", "fr", "conversation", None),
    ("say yes", "say yes", "en", "command", True),
])
def test_full_phrase_only(expected, spoken, language, category, equivalent):
    from denise_vr.benchmark.prompts import Prompt
    from denise_vr.benchmark.repeatability import score_trial
    from denise_vr.benchmark.scoring import score

    prompt = Prompt("test", language, category, f"Denise, {expected}")
    result = {"text": f"Denise, {spoken}!" if spoken else ""}
    row = score_trial(prompt, result)
    assert row.pop("equivalent_match") is equivalent
    assert row == score(prompt, result)
    if language == "fr" and equivalent:
        assert row["word_edits"] == 1 and row["command_match"] is False


def test_variation_agreement_retries_and_timing():
    from denise_vr.benchmark.prompts import Prompt
    from denise_vr.benchmark.repeatability import score_trial, summarize_trials, trial_metrics

    trials = []
    for i in range(5):
        rows = [
            score_trial(Prompt("a", "fr", "command", "Denise dis oui"),
                        {"text": "Denise dit oui" if i == 0 else "Denise dis oui",
                         "decode_ms": 1 + i, "retries": 2 if i == 0 else 0}),
            score_trial(Prompt("b", "en", "command", "Say yes"),
                        {"text": "No", "decode_ms": 6 + i, "retries": 0}),
            score_trial(Prompt("c", "fr", "conversation", "Allô"),
                        {"text": "", "decode_ms": 11 + i, "retries": 0}),
            score_trial(Prompt("d", "en", "conversation", "Test"),
                        {"text": "Test", "decode_ms": 16 + i, "retries": 0}),
        ]
        trials.append({"rows": rows, "metrics": trial_metrics(rows)})
    result = summarize_trials(trials)
    fr, en = result["languages"]["fr"], result["languages"]["en"]
    assert fr["exact_accuracy"]["mean"] == 0.8
    assert fr["exact_accuracy"]["sample_sd_pp"] == pytest.approx(44.72135955)
    assert fr["equivalent_accuracy"] == {"mean": 1, "sample_sd_pp": 0}
    assert fr["wer"]["mean"] == pytest.approx(0.3)
    assert fr["agreement"]["a"] == {"distinct": 2, "modal_share": 0.8}
    assert fr["stable"] == 1 and en["stable"] == 2
    assert en["exact_accuracy"]["mean"] == 0 and not en["sampling_observed"]
    assert result["retry_calls"] == 2 and result["retried"] == 1
    assert result["retry_rate"] == 0.05
    assert result["latency"] == {"count": 20, "median_ms": 10.5, "p95_ms": 19}
    assert result["command_latency"] == {"count": 10, "median_ms": 5.5, "p95_ms": 10}


@pytest.fixture
def experiment():
    return [
        {"model": model, "mode": mode, "seed": seed,
         "rows": [{"id": p.id, "text": p.reference, "decode_ms": 100,
                   "temperatures": [0.0], "retries": 0} for p in PROMPTS]}
        for seed in runner.SEEDS for model, mode in runner.CONFIGS
    ]


@pytest.mark.parametrize("failure", ["missing", "duplicate", "id", "short", "retry"])
def test_bad_trials_cannot_publish(experiment, tmp_path, failure):
    from denise_vr.benchmark.repeatability import publish_experiment

    rows = experiment[0]["rows"]
    if failure == "missing":
        experiment.pop()
    elif failure == "duplicate":
        experiment[-1] = experiment[0]
    elif failure == "id":
        rows[1] = rows[0]
    elif failure == "short":
        rows.pop()
    else:
        rows[0].pop("temperatures")
    with pytest.raises(ValueError):
        publish_experiment(tmp_path, "dataset", {}, experiment)
    assert not list(tmp_path.iterdir())


def test_private_experiment(complete_set, experiment, monkeypatch, capsys):
    import json
    from denise_vr.benchmark import repeatability as rep
    from denise_vr.cli import main

    monkeypatch.setattr(rep, "host_info", lambda: {"chip": "test"})
    monkeypatch.setattr(runner, "check_models", lambda: dict.fromkeys(runner.MODELS, "hash"))
    monkeypatch.setattr(runner, "compare", lambda samples, seeds: experiment)
    assert main(["benchmark", "repeat", "test"]) == 0
    path, = complete_set.glob("repeat-*.json")
    original = path.read_bytes()
    data = json.loads(original)
    assert data["observations"] == 660 and data["recordings"] == 22
    assert len(data["trials"]) == 30 and len(data["summaries"]) == 6
    assert data["seeds"] == [42, 43, 44, 45, 46]
    assert data["models"]["small"] == "hash" and data["host"]["chip"] == "test"
    assert data["equivalence"] == {"version": 1, "fr": dict(rep.FRENCH_VARIANTS)}
    assert data["decoding"]["temperature"] == [0, 0.2, 0.4]
    assert path.stat().st_mode & 0o777 == 0o600
    assert data["dataset_sha256"] == runner.load_set(complete_set)[0]
    output = capsys.readouterr().out
    assert "no sampling observed" in output and "Denise" not in output
    other = complete_set.parent / "another"
    other.mkdir(mode=0o700)
    new = rep.publish_experiment(other, "another", data["models"], experiment)
    assert json.loads(new.read_bytes())["dataset_sha256"] != data["dataset_sha256"]
    monkeypatch.setattr(runner, "compare", MagicMock(side_effect=RuntimeError("worker failed")))
    assert main(["benchmark", "repeat", "test"]) == 1
    assert "worker failed" in capsys.readouterr().err
    assert list(complete_set.glob("repeat-*.json")) == [path]
    assert path.read_bytes() == original
