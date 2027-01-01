from threading import Event
from unittest.mock import Mock

import numpy as np
import pytest

from denise_vr.acoustic import live
from denise_vr.cli import main


def test_missing_and_invalid_preflight(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["acoustic", "listen", "--target", "duck"]
    assert main(args) == 1
    path = tmp_path / "models" / live.MODELS[live.TURBO][0]
    path.mkdir(parents=True)
    (path / "config.json").write_text('{"n_text_layer": 4}')
    (path / "weights.safetensors").write_bytes(b"bad weights")
    assert main(args) == 1
    prepare = Mock()
    monkeypatch.setattr(live, "prepare", prepare)
    check = Mock(return_value={live.TURBO: {"config_sha256": "bad"}})
    monkeypatch.setattr(live, "check_models", check)
    assert main(args) == 1
    prepare.assert_not_called()
    check.return_value[live.TURBO]["config_sha256"] = live.CONFIG_SHA256
    live.turbo()
    check.assert_called_with(["large-v3-turbo"])
    settings = prepare.call_args.args[0]
    assert settings.model.resolve() == path and settings.language == "auto"


def stream(count=1):
    for i in range(40 * count):
        yield i / 50, np.full(960, 2048 if i % 40 < 10 else 0, dtype=np.int16)


def test_live(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(live, "frames", lambda *a, **k: stream(2))
    decode = Mock(side_effect=["bonjour", "hello"])
    live.receive("duck", decode)
    assert capsys.readouterr().out.splitlines() == ["bonjour", "hello"]
    assert all(len(call.args[0]) == 12800 for call in decode.call_args_list)
    assert not list(tmp_path.iterdir())


def test_continuous_noise_and_disconnect(monkeypatch):
    def interrupted(*a, **kw):
        for i in range(501):
            yield i / 50, np.full(960, 2048, dtype=np.int16)
        raise RuntimeError("lost stream")
    monkeypatch.setattr(live, "frames", interrupted)
    decode = Mock(return_value="")
    with pytest.raises(RuntimeError, match="lost stream"):
        live.receive("duck", decode)
    assert decode.call_count <= 1
    if decode.called:
        assert len(decode.call_args.args[0]) == 160000


def test_cancel(monkeypatch):
    stopped = Event()
    def wait(*a, stop, shared, buffer_profile):
        assert not shared
        assert buffer_profile == "default"
        yield from stream()
        if stop.wait(2):
            stopped.set()
    monkeypatch.setattr(live, "frames", wait)
    with pytest.raises(KeyboardInterrupt):
        live.receive("duck", Mock(side_effect=KeyboardInterrupt))
    assert stopped.is_set()


def test_backlog(monkeypatch, capsys):
    end = Event()
    def fast(*a, **kw):
        yield from stream(5)
        end.set()
    monkeypatch.setattr(live, "frames", fast)
    live.receive("duck", lambda samples: "" if end.wait(2) else "timeout")
    assert "Dropped incoming phrase" in capsys.readouterr().err
    end.clear()
    with pytest.raises(RuntimeError, match="Take dropped"):
        live.receive(
            "duck", lambda samples: (end.wait(0.2), "")[1], seconds=4)


@pytest.mark.parametrize("flags, mode, output", [
    ([], "auto", "text"),
    (["--language", "en"], "en", "text"),
    (["--output", "jsonl"], "auto", "jsonl"),
    (["--language", "en", "--output", "jsonl"], "en", "jsonl"),
])
def test_listen_flags(monkeypatch, flags, mode, output):
    prepare = Mock()
    receive = Mock()
    monkeypatch.setattr(live, "check_models", lambda names: {
        live.TURBO: {"config_sha256": live.CONFIG_SHA256}})
    monkeypatch.setattr(live, "prepare", prepare)
    monkeypatch.setattr(live, "receive", receive)
    assert main(["acoustic", "listen", "--target", "duck", *flags]) == 0
    assert prepare.call_args.args[0].language == mode
    assert receive.call_args.kwargs["language"] == mode
    assert receive.call_args.kwargs["output"] == output
    assert receive.call_args.kwargs["detector"].info["name"] == "rms"


@pytest.mark.parametrize("action, flag, value", [
    ("listen", "--output", "yaml"), ("listen", "--language", "fr"),
    ("check", "--language", "en"), ("check", "--output", "jsonl"),
    ("replay", "--output", "jsonl"),
])
def test_bad_listener_options_fail_before_connection(action, flag, value, monkeypatch):
    prepare = Mock()
    monkeypatch.setattr(live, "turbo", prepare)
    args = ["pilot"] if action == "replay" else ["--target", "duck"]
    with pytest.raises(SystemExit) as exc:
        main(["acoustic", action, *args, flag, value])
    assert exc.value.code == 2
    prepare.assert_not_called()
