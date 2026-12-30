"""Acoustic detectors consume mono PCM16 blocks and emit 48 kHz source intervals."""

from collections import deque
from dataclasses import dataclass
import sys

import numpy as np

from ..audio import BLOCKS_PER_SECOND, Segmenter
from . import THRESHOLD, silero
from .stream import BLOCK, RATE


@dataclass
class Phrase:
    start: int
    end: int
    samples: np.ndarray
    capped: bool


class RMS:
    def __init__(self, threshold):
        self.segmenter = Segmenter(threshold)
        self.reset()

    def reset(self):
        self.segmenter.reset()
        self.end = 0

    @property
    def unfinished(self):
        return bool(self.segmenter.blocks)

    @property
    def info(self):
        return {"name": "rms", "version": 1, "threshold": self.segmenter.threshold}

    def push(self, pcm):
        self.end += BLOCK
        elapsed = self.segmenter.elapsed + 1
        phrase = self.segmenter.push(pcm.astype(np.float32) / 32768)
        if phrase is not None:
            return Phrase(self.end - len(phrase), self.end, phrase, elapsed >= 10 * BLOCKS_PER_SECOND)


START = 0.5
RELEASE = 0.35
MIN_MS = 250
QUIET_MS = 600
PRE_MS = 200
CAP_MS = 10000
FRAME_MS = silero.FRAME // 16


def silero_info(runtime):
    return {"name": "silero", "version": 1, "sha256": silero.SHA256, "model": "6.3",
            "onnxruntime": runtime, "start": START, "release": RELEASE, "min_ms": MIN_MS,
            "quiet_ms": QUIET_MS, "pre_ms": PRE_MS, "cap_ms": CAP_MS,
            "preprocessing": "fir61-48k-16k-v1"}


class Silero:
    """Use probabilities for detection and original 48 kHz samples for the decoder."""

    def __init__(self, model):
        self.model = model
        self.framer = silero.Framer()
        # Retain pre-roll and at most one extra model frame plus block rounding.
        self.blocks = deque(maxlen=(CAP_MS + PRE_MS) // 20 + 4)
        self.reset()

    @property
    def info(self):
        return silero_info(self.model.version)

    def reset(self):
        self.model.reset()
        self.framer.reset()
        self.blocks.clear()
        self.end = self.last_end = 0
        self.peak = 0.0
        self.active = self.frames = 0
        self._close()

    def _close(self):
        self.start = None
        self.elapsed = self.quiet = 0

    @property
    def unfinished(self):
        return self.start is not None

    def push(self, pcm):
        block = pcm.astype(np.float32) / 32768
        self.blocks.append(block)
        self.end += BLOCK
        # A 20 ms input block completes at most one 32 ms model frame.
        for position, frame in self.framer.frames(block):
            probability = self.model.probability(frame)
            self.frames += 1
            self.active += int(probability >= START)
            self.peak = max(self.peak, probability)
            if self.start is None:
                if probability < START:
                    continue
                onset = position - 3 * silero.FRAME
                self.start = max(self.last_end, (onset - PRE_MS * RATE // 1000) // BLOCK * BLOCK)
            if probability < RELEASE:
                if self.elapsed < MIN_MS:
                    self._close()
                    continue
                self.quiet += FRAME_MS
            else:
                self.quiet = 0
            self.elapsed += FRAME_MS
            capped = self.elapsed >= CAP_MS
            if not capped and self.quiet < QUIET_MS:
                continue

            # Round the delay-corrected end outward, using only real captured samples.
            end = min(self.end, (position + BLOCK - 1) // BLOCK * BLOCK)
            first = self.end - len(self.blocks) * BLOCK
            interval = slice((self.start - first) // BLOCK, (end - first) // BLOCK)
            samples = np.concatenate(list(self.blocks)[interval])
            phrase = Phrase(self.start, end, samples, capped)
            self.last_end = end
            self._close()
            return phrase


def describe(info):
    if info["name"] == "rms":
        return f"rms (threshold {info['threshold']:g})"
    return ("silero (VAD {model}, ONNX Runtime {onnxruntime}, start {start}, release {release}, "
            "minimum {min_ms} ms, quiet {quiet_ms} ms, pre-roll {pre_ms} ms, cap {cap_ms} ms)"
            .format(**info))


def prepare_detector(name, threshold=None):
    if name == "rms":
        detector = RMS(THRESHOLD if threshold is None else threshold)
    elif name == "silero":
        if threshold is not None:
            raise ValueError("--threshold is for RMS. Use --detector rms or omit --threshold.")
        detector = Silero(silero.Model())
    else:
        raise ValueError("Expected rms or silero")
    print(f"Detector | {describe(detector.info)}", file=sys.stderr)
    return detector
