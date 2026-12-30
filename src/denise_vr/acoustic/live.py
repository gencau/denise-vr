"""Keep stream reads independent of Studio inference."""

from pathlib import Path
from queue import Empty, Full, Queue
import sys
from threading import Event, Thread
from time import monotonic

import numpy as np

from ..audio import Segmenter, at_16khz
from ..benchmark.models import MODELS, check_models
from ..config import Settings
from ..recognition import prepare
from . import THRESHOLD
from .stream import BLOCK, RATE, frames

TURBO = "large-v3-turbo"
CONFIG_SHA256 = "b34fc29e4e11e0a25e812775dd67f4dd16fc2c8eb43d28ae25ff7d660ecb6379"


def turbo():
    print("Checking local FP16 Turbo…", file=sys.stderr)
    identity = check_models([TURBO])[TURBO]
    if identity["config_sha256"] != CONFIG_SHA256:
        raise ValueError("Unexpected Turbo config. Prepare the pinned revision in README.md.")
    path = Path("models", MODELS[TURBO][0])
    return prepare(Settings(model=path, language="auto")), identity


def push(detector, block, end):
    """Return half-open sample offsets and the same float samples as the Mac detector."""
    phrase = detector.push(block.astype(np.float32) / 32768)
    if phrase is not None:
        return end - len(phrase), end, phrase


def receive(target, decode, seconds=None, *, shared=False, threshold=THRESHOLD,
            buffer_profile="default"):
    """A bounded take retains raw audio in memory. Live listening keeps only pending speech."""
    recording = seconds is not None
    blocks, arrivals, emissions = [], [], []
    pending = Queue(maxsize=2)
    done, stop = Event(), Event()
    errors = []

    def read():
        detector = Segmenter(threshold)
        try:
            source = frames(target, seconds, stop=stop, shared=shared, buffer_profile=buffer_profile)
            for index, (arrival, pcm) in enumerate(source, 1):
                if recording:
                    blocks.append(pcm)
                    arrivals.append(arrival)
                event = push(detector, pcm, index * BLOCK)
                if event is None:
                    continue
                try:
                    pending.put_nowait(event)
                except Full:
                    if recording:
                        raise RuntimeError("Decoder behind. Take dropped, retry recording.")
                    print("Decoder behind. Dropped incoming phrase.", file=sys.stderr)
        except Exception as exc:
            errors.append(exc)
        finally:
            done.set()

    reader = Thread(target=read, name="acoustic-input")
    reader.start()
    try:
        while not done.is_set() or not pending.empty():
            if errors:
                raise errors[0]
            try:
                start, end, samples = pending.get(timeout=0.1)
            except Empty:
                continue
            text = decode(at_16khz(samples, RATE)).strip()
            if recording:
                if text:
                    emissions.append({"start": start, "end": end, "time": monotonic()})
            elif text:
                print(text, flush=True)
        if errors:
            raise errors[0]
    finally:
        stop.set()
        reader.join()
    if recording:
        origin = arrivals[0]
        for event in emissions:
            event["time"] -= origin
        return np.concatenate(blocks), [t - origin for t in arrivals], emissions
