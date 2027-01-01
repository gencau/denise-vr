"""Microphone input and phrase boundaries. One block is 20 ms."""

from collections import deque
from contextlib import ExitStack, contextmanager
import sys
from threading import Condition, Event

import numpy as np
from scipy.signal import resample_poly

BLOCKS_PER_SECOND = 50
INPUT_HELP = (
    "Check the input with 'uv run --offline python -m sounddevice' and allow "
    "microphone access for your terminal in System Settings > Privacy & Security > Microphone."
)


def check_permission():
    # Core Audio can deliver zeros when macOS denies access.
    import AVFoundation as av

    capture = av.AVCaptureDevice
    audio = av.AVMediaTypeAudio
    status = capture.authorizationStatusForMediaType_(audio)
    if status == av.AVAuthorizationStatusNotDetermined:
        answered = Event()
        capture.requestAccessForMediaType_completionHandler_(audio, lambda allowed: answered.set())
        while not answered.wait(0.1):
            pass  # Keep Ctrl-C responsive while the system prompt is visible.
        status = capture.authorizationStatusForMediaType_(audio)
    if status != av.AVAuthorizationStatusAuthorized:
        raise PermissionError("macOS denied microphone access")


@contextmanager
def microphone(device, *, recording=False):
    import sounddevice as sd

    with ExitStack() as stack:
        try:
            info = sd.query_devices(device, kind="input")
            rate = int(info["default_samplerate"])
            check_permission()
            stream = stack.enter_context(sd.InputStream(
                device=info["index"], samplerate=rate, channels=1, dtype="float32",
                blocksize=rate // BLOCKS_PER_SECOND,
            ))
        except (sd.PortAudioError, OSError, ValueError) as exc:
            raise RuntimeError(f"Microphone error: {exc}. {INPUT_HELP}") from exc
        status = "Recording" if recording else "Listening"
        stop = "Enter" if recording else "Ctrl-C"
        print(f"{status} on {info['name']} ({rate} Hz). Press {stop} to stop.", file=sys.stderr)
        yield stream, rate


class Segmenter:
    """Accumulate 20 ms blocks, with pre-roll only while waiting for speech."""

    def __init__(self, threshold: float):
        self.threshold = threshold
        self.reset()

    def reset(self):
        self.pre_roll = deque(maxlen=BLOCKS_PER_SECOND // 5)
        self.blocks = []
        self.elapsed = 0
        self.quiet = 0
        self.voiced = 0

    def push(self, block: np.ndarray) -> np.ndarray | None:
        active = np.sqrt(np.mean(block * block)) >= self.threshold
        if not self.blocks:
            if not active:
                self.pre_roll.append(block)
                return None
            self.blocks.extend(self.pre_roll)
        self.blocks.append(block)
        self.elapsed += 1
        if active:
            self.voiced += 1
        self.quiet = 0 if active else self.quiet + 1
        if self.quiet < 30 and self.elapsed < 10 * BLOCKS_PER_SECOND:
            return None
        # Ignore clicks and taps with less than 60 ms of above-threshold audio.
        phrase = np.concatenate(self.blocks) if self.voiced >= 3 else None
        self.reset()
        return phrase


def at_16khz(samples: np.ndarray, rate: int) -> np.ndarray:
    if rate == 16000:
        return samples
    return resample_poly(samples, 16000, rate).astype(np.float32, copy=False)


class Capture:
    """One producer and one consumer. Prefer recent speech under load."""

    def __init__(self, threshold: float):
        self.segmenter = Segmenter(threshold)
        self.pending = deque(maxlen=2)
        self.ready = Condition()
        self.stop = Event()
        self.error = None

    def read_stream(self, stream, rate: int):
        try:
            while not self.stop.is_set():
                if not stream.active:
                    raise RuntimeError("Microphone stream stopped unexpectedly")
                data, overflow = stream.read(rate // BLOCKS_PER_SECOND)
                if overflow:
                    self.segmenter.reset()
                    print("Input overflow. Lost audio, restarting phrase.", file=sys.stderr)
                phrase = self.segmenter.push(data[:, 0])
                if phrase is not None:
                    with self.ready:
                        if len(self.pending) == self.pending.maxlen:
                            print("Decoder behind. Dropped oldest phrase.", file=sys.stderr)
                        self.pending.append(phrase)
                        self.ready.notify()
        except Exception as exc:
            with self.ready:
                self.error = exc
                self.ready.notify()

    def next_phrase(self):
        with self.ready:
            while not self.pending and self.error is None:
                self.ready.wait(timeout=0.1)
            if self.error is not None:
                raise RuntimeError(f"Microphone read failed: {self.error}. {INPUT_HELP}") from self.error
            return self.pending.popleft()
