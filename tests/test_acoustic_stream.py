import os
from threading import Event
from unittest.mock import MagicMock

import numpy as np
import pytest

from denise_vr.acoustic import stream


@pytest.fixture
def fake(monkeypatch):
    def launch(data=b"", errors=b"", status=0, running=False):
        proc = MagicMock()
        proc.poll.return_value = None if running else status
        proc.wait.return_value = status
        for name, buf in [("stdout", data), ("stderr", errors)]:
            read, write = os.pipe()
            if buf:
                os.write(write, buf)
            os.close(write)
            setattr(proc, name, os.fdopen(read, "rb", buffering=0))
        popen = MagicMock(return_value=proc)
        monkeypatch.setattr(stream.subprocess, "Popen", popen)
        return proc, popen
    return launch


@pytest.mark.parametrize("name", ["", "-V", "host;echo", "user@-option", "a b", "x\n", "x/y"])
def test_invalid_target(name):
    with pytest.raises(ValueError):
        list(stream.frames(name))


@pytest.mark.parametrize("error", [b"Permission denied", b"Device busy", b"arecord not found",
                                   b"Host key verification failed"])
def test_fixed_command_and_failure(fake, error):
    proc, popen = fake(errors=error, status=1)
    with pytest.raises(RuntimeError, match=error.decode()):
        list(stream.frames("user@duck", 5))
    popen.assert_called_once()
    args = popen.call_args.args[0]
    assert args[-3:] == ["--", "user@duck", "arecord -q -D default -f S16_LE -r 48000 -c 1 -t raw -d 5"]
    assert {"-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oClearAllForwardings=yes"} <= set(args)
    assert args[args.index("-S") + 1] == "none"
    assert "-oProxyCommand=/usr/bin/false" not in args
    assert proc.stdout.closed and proc.stderr.closed


@pytest.mark.parametrize("action", ["check", "listen"])
def test_shared_expired_no_fallback(action, fake, monkeypatch, capsys):
    from denise_vr.acoustic import live
    from denise_vr.cli import main

    monkeypatch.setattr(live, "turbo", lambda **kwargs: (None, {}))
    proc, popen = fake(errors=b"Connection closed", status=255)
    assert main(["acoustic", action, "--target", "duck", "--shared"]) == 1
    assert "Shared SSH session unavailable" in capsys.readouterr().err
    popen.assert_called_once()
    args = popen.call_args.args[0]
    assert args[args.index("-S") + 1] == "~/.ssh/denise-vr-%C"
    assert {"-oControlMaster=no", "-oProxyCommand=/usr/bin/false", "-oBatchMode=yes",
            "-oStrictHostKeyChecking=yes", "-oClearAllForwardings=yes"} <= set(args)
    assert args[-3:-1] == ["--", "duck"]
    assert args[-1] == stream.COMMAND + (" -d 5" if action == "check" else "")
    assert proc.stdout.closed and proc.stderr.closed


def test_shared_busy_device_remains_a_capture_error(fake):
    fake(errors=b"Device busy", status=1)
    with pytest.raises(RuntimeError, match="SSH/arecord failed.*Device busy"):
        list(stream.frames("duck", 5, shared=True))


def test_partial_and_multiple_reads(fake, monkeypatch):
    proc, _ = fake(b"x")
    payload = np.arange(stream.RATE, dtype="<i2").tobytes()
    pieces = iter([payload[:1], payload[1:999], payload[999:12000], payload[12000:], b""])
    read = os.read
    monkeypatch.setattr(os, "read", lambda fd, size: next(pieces) if fd == proc.stdout.fileno()
                        else read(fd, size))
    blocks = list(stream.frames("duck", 1))
    assert len(blocks) == 50
    assert b"".join(b.tobytes() for _, b in blocks) == payload


@pytest.mark.parametrize("data,errors,reason", [
    (b"", b"", "No audio"), (b"x", b"", "truncated"),
    (bytes(1920), b"", "Interrupted"), (b"", b"overrun", "overrun")])
def test_incomplete(fake, data, errors, reason):
    fake(data, errors)
    with pytest.raises(RuntimeError, match=reason):
        list(stream.frames("duck", 1))


def test_stall_and_cancel(fake, monkeypatch):
    proc, _ = fake(bytes(1920), running=True)
    times = iter([0, 0, 0, 5])
    monkeypatch.setattr(stream, "monotonic", lambda: next(times))
    with pytest.raises(RuntimeError, match="stalled"):
        list(stream.frames("duck"))
    proc.terminate.assert_called_once()
    proc.wait.assert_called_once()
    proc, _ = fake(running=True)
    stop = Event()
    stop.set()
    monkeypatch.setattr(stream, "monotonic", lambda: 0)
    assert not list(stream.frames("duck", stop=stop))
    proc.terminate.assert_called_once()
    proc.wait.assert_called_once()
    assert proc.stderr.closed and proc.stdout.closed

def test_levels_and_check(monkeypatch, tmp_path, capsys):
    from denise_vr.acoustic.signal import levels
    from denise_vr.cli import main

    pcm = np.array([-16384, 16384], dtype=np.int16)
    info = levels(pcm, [0, 0.2])
    assert info["rms_dbfs"] == info["peak_dbfs"] == -6.02
    assert info["gaps"] == 1
    assert levels(np.array([-32768, 32767], dtype=np.int16), [0])["clipped"] == 2
    monkeypatch.chdir(tmp_path)
    block = np.zeros(960, dtype=np.int16)
    monkeypatch.setattr(stream, "frames", lambda target, seconds, *, shared, buffer_profile:
                        ((i/50, block) for i in range(seconds * 50)))
    args = ["acoustic", "check", "--target", "duck"]
    assert main(args) == 1
    assert "Digital silence" in capsys.readouterr().err
    block[:] = 16384
    assert main(args) == 0
    assert "5.00 s | RMS -6.02" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())

def test_excess_input_stops(fake, monkeypatch):
    proc, _ = fake(b"x", running=True)
    read = os.read
    monkeypatch.setattr(os, "read", lambda fd, size: bytes(1920 * 51)
                        if fd == proc.stdout.fileno() else read(fd, size))
    with pytest.raises(RuntimeError, match="Excess audio"):
        list(stream.frames("duck", 1))
    proc.terminate.assert_called_once()


def test_explicit_destination_and_offline_commands():
    from denise_vr.cli import main

    for args in [["check"], ["listen"], ["record", "pilot"], ["replay", "pilot", "--target", "duck"],
                 ["mark", "pilot", "--target", "duck"], ["replay", "pilot", "--shared"],
                 ["mark", "pilot", "--shared"], ["check", "--shared"]]:
        with pytest.raises(SystemExit) as exc:
            main(["acoustic", *args])
        assert exc.value.code == 2

@pytest.mark.parametrize("args", [
    ["--threshold", "0"], ["--threshold", "-0.5"], ["--threshold", "nan"],
    ["--threshold", "inf"], ["--threshold", "1.01"], ["--buffer-profile", "short;exit"],
])
def test_bad_acoustic_options_never_start_ssh(args):
    from denise_vr.cli import main

    with pytest.raises(SystemExit):
        main(["acoustic", "check", "--target", "duck", *args])


def test_short_profile_is_fixed_per_capture(fake):
    _, popen = fake(errors=b"unsupported buffer", status=1)
    with pytest.raises(RuntimeError, match="unsupported buffer"):
        list(stream.frames("duck", 5, shared=True, buffer_profile="short"))
    popen.assert_called_once()
    assert popen.call_args.args[0][-1] == (
        stream.COMMAND + " --period-time=20000 --buffer-time=80000 -d 5"
    )


def test_quiet_gate_and_delivery_timing(monkeypatch, capsys):
    from denise_vr.cli import main
    from denise_vr.config import Settings

    def batched(target, seconds, *, shared, buffer_profile):
        assert shared and buffer_profile == "short"
        for i in range(250):
            # 13-block batches separated by 260 ms. Peak RMS is below the Mac gate.
            yield 5 + (i // 13) * 0.26, np.full(960, 33 if 50 <= i < 100 else 7, np.int16)

    monkeypatch.setattr(stream, "frames", batched)
    args = ["acoustic", "check", "--target", "duck", "--shared", "--buffer-profile", "short"]
    assert main([*args, "--timing"]) == 0
    out = capsys.readouterr().out
    assert "active 20 ms blocks 50/250" in out
    assert "completed phrases 1 | open at end False" in out
    assert "median 260.0 ms" in out and "0.0/13 260.0/13" in out
    assert "Threshold 0.0005 (-66.02 dBFS)" in out
    assert Settings.threshold == 0.01
    assert main([*args, "--threshold", "0.01"]) == 0
    assert "active 20 ms blocks 0/250" in capsys.readouterr().out


@pytest.mark.parametrize("failure", ["cancel", "pipe", "ssh"])
def test_jsonl_releases_shared_capture(failure, fake, monkeypatch, capsys, tmp_path):
    from denise_vr.acoustic import live
    from denise_vr.acoustic.detectors import Phrase
    from denise_vr.acoustic.events import EventWriter
    from denise_vr.cli import main

    monkeypatch.chdir(tmp_path)
    proc, popen = fake(status=255 if failure == "ssh" else 0, running=failure != "ssh")
    read, write = os.pipe()
    proc.stdout.close()
    proc.stdout = os.fdopen(read, "rb", buffering=0)
    if failure == "ssh":
        os.close(write)
    else:
        os.write(write, bytes(stream.BLOCK * 2))
    detector = MagicMock()
    detector.info = {"name": "rms"}
    detector.push.return_value = Phrase(0, stream.BLOCK, np.zeros(stream.BLOCK), False)
    monkeypatch.setattr("denise_vr.acoustic.detectors.prepare_detector", lambda *args: detector)

    def decode(samples):
        if failure == "cancel":
            raise KeyboardInterrupt
        return "private phrase"

    monkeypatch.setattr(live, "turbo", lambda **kwargs: (decode, {}))
    if failure == "pipe":
        monkeypatch.setattr(EventWriter, "emit", MagicMock(side_effect=BrokenPipeError()))
    try:
        result = main(["acoustic", "listen", "--target", "duck", "--shared",
                       "--language", "en", "--output", "jsonl"])
    finally:
        if failure != "ssh":
            os.close(write)
    out, err = capsys.readouterr()
    assert result == (130 if failure == "cancel" else 1)
    assert not out and "private phrase" not in err
    assert "SSH capture closed" in err and "dropped 0" in err
    assert not list(tmp_path.iterdir())
    assert proc.stdout.closed and proc.stderr.closed
    popen.assert_called_once()
    args = popen.call_args.args[0]
    assert args[args.index("-S") + 1] == stream.CONTROL_PATH
    assert "-oProxyCommand=/usr/bin/false" in args and "-O" not in args
    assert args[-1] == stream.COMMAND
    if failure != "ssh":
        proc.terminate.assert_called_once()
        proc.wait.assert_called_once()
    else:
        assert "Shared SSH session unavailable" in err
        proc.terminate.assert_not_called()
    assert detector.reset.call_count == 2
