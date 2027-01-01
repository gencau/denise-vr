"""Version 1 final transcription events for acoustic listen."""

from contextlib import suppress
import json
import sys
from uuid import uuid4

import numpy as np

from .signal import db

MAX_TEXT_BYTES = 4096
MAX_LINE_BYTES = 16384


class EventWriter:
    """Single-session counters. Only the capture thread updates gaps and queue losses."""

    def __init__(self, mode, detector):
        self.session = uuid4().hex
        self.mode = mode
        self.detector = detector
        self.last_arrival = None
        self.gaps = 0
        self.queue_losses = 0
        self.oversize = 0

    def observe(self, arrival):
        if self.last_arrival is None:
            print(f"Session {self.session} | first audio block at 0 ms", file=sys.stderr)
        elif arrival > self.last_arrival + 0.1:
            self.gaps += 1
        self.last_arrival = arrival

    def emit(self, seq, phrase, text, decode_ms):
        if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
            self._drop(seq)
            return
        # Both detectors already convert PCM16 to normalized float samples.
        energy = np.square(phrase.samples, dtype=np.float64)
        event = {
            "v": 1, "session": self.session, "seq": seq, "mode": self.mode,
            "text": text, "start": phrase.start, "end": phrase.end, "capped": phrase.capped,
            "model": "large-v3-turbo-fp16", "detector": self.detector,
            "rms_dbfs": db(energy.mean()), "peak_dbfs": db(energy.max()),
            "decode_ms": round(decode_ms, 3), "gaps": self.gaps,
            "dropped": self.queue_losses + self.oversize,
        }
        line = json.dumps(event, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")).encode("utf-8") + b"\n"
        if len(line) > MAX_LINE_BYTES:
            self._drop(seq)
            return
        output = sys.stdout.buffer
        try:
            output.write(line)
            output.flush()
        except BrokenPipeError as exc:
            # Don't let interpreter shutdown retry a buffered write to a dead reader.
            with suppress(BrokenPipeError):
                output.close()
            raise RuntimeError("Transcript output pipe closed.") from exc

    def _drop(self, seq):
        self.oversize += 1
        print(f"Dropped oversize event {seq}.", file=sys.stderr)

    def finish(self):
        print(f"Session {self.session} | gaps {self.gaps} | dropped "
              f"{self.queue_losses + self.oversize} (queue {self.queue_losses}, "
              f"oversize {self.oversize})", file=sys.stderr)
