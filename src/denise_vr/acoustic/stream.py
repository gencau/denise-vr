"""One explicitly targeted, audio-only SSH session."""

from contextlib import contextmanager
import os
import re
import selectors
import subprocess
import sys
from time import monotonic

import numpy as np

from . import BUFFER_PROFILES

RATE = 48000
BLOCK = RATE // 50
COMMAND = "arecord -q -D default -f S16_LE -r 48000 -c 1 -t raw"
# OpenSSH expands %C from the effective connection parameters on this Mac.
CONTROL_PATH = "~/.ssh/denise-vr-%C"


def destination(value):
    if not re.fullmatch(r"(?:[\w][\w.-]*@)?[a-zA-Z0-9][\w.-]*", value, re.ASCII):
        raise ValueError("Use a trusted SSH alias or user@host")
    return value


@contextmanager
def connect(target, seconds, *, shared=False, buffer_profile="default"):
    destination(target)
    command = COMMAND + BUFFER_PROFILES[buffer_profile]
    if seconds is not None:
        if type(seconds) is not int or not 1 <= seconds <= 60:
            raise ValueError("Expected a duration of 1 to 60 seconds")
        command += f" -d {seconds}"
    args = [
        "/usr/bin/ssh", "-T", "-a", "-x", "-oControlMaster=no",
        "-S", CONTROL_PATH if shared else "none",
        "-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oUpdateHostKeys=no",
        "-oClearAllForwardings=yes", "-oConnectTimeout=8", "-oPermitLocalCommand=no",
    ]
    if shared:
        # OpenSSH normally reconnects if the master expires. Block that fallback
        # even if the socket disappears between takes or during startup.
        args.append("-oProxyCommand=/usr/bin/false")
    args.extend(["--", target, command])
    print(f"Opening audio from {target} over SSH…", file=sys.stderr)
    proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, bufsize=0)
    try:
        yield proc
    finally:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
        finally:
            proc.stdout.close()
            proc.stderr.close()
            print("SSH capture closed.", file=sys.stderr)


def frames(target, seconds=None, *, stop=None, shared=False, buffer_profile="default"):
    """Yield (arrival time, PCM16 block). Only an exact bounded capture may end normally."""
    capture = connect(target, seconds, shared=shared, buffer_profile=buffer_profile)
    with capture as proc, selectors.DefaultSelector() as sel:
        sel.register(proc.stdout, selectors.EVENT_READ)
        sel.register(proc.stderr, selectors.EVENT_READ)
        pending = bytearray()
        errors = bytearray()
        count = 0
        deadline = monotonic() + 12
        # Slow trickles must not keep a bounded diagnostics or recording session open.
        limit = deadline + seconds + 3 if seconds else None
        while sel.get_map():
            if stop is not None and stop.is_set():
                return
            if monotonic() >= deadline:
                reason = "Audio stalled" if count else "No audio received"
                raise RuntimeError(f"{reason} from {target}. Check SSH and microphone access.")
            for key, _ in sel.select(timeout=0.1):
                chunk = os.read(key.fd, 32768)
                if not chunk:
                    sel.unregister(key.fileobj)
                    continue
                if key.fileobj is proc.stderr:
                    errors.extend(chunk)
                    del errors[:-4096]
                    if b"overrun" in errors.lower():
                        raise RuntimeError("Microphone overrun. Discarding incomplete capture.")
                    continue
                arrival = monotonic()
                pending.extend(chunk)
                while len(pending) >= 2 * BLOCK:
                    block = np.frombuffer(pending[:2 * BLOCK], dtype="<i2")
                    del pending[:2 * BLOCK]
                    if not count:
                        print(f"Receiving {target} (48 kHz mono PCM16)", file=sys.stderr)
                    count += 1
                    if seconds and count > seconds * 50:
                        raise RuntimeError("Excess audio received. Check SSH and capture format.")
                    deadline = arrival + 3
                    if limit is not None:
                        deadline = min(deadline, limit)
                    yield arrival, block
        status = proc.wait(timeout=2)
        if status:
            detail = " ".join(errors.decode(errors="replace").split())
            if shared and status == 255:
                raise RuntimeError(
                    f"Shared SSH session unavailable or lost for {target}. "
                    f"Check or reopen it on this Mac as described in ACOUSTICS.md. {detail}"
                )
            raise RuntimeError(f"SSH/arecord failed ({status}). {detail or 'Check device access.'}")
        if not count:
            raise RuntimeError("No audio received" + (" (truncated sample)" if pending else ""))
        if pending or seconds is None or count != seconds * 50:
            raise RuntimeError(f"Interrupted or truncated audio stream ({count} blocks)")
