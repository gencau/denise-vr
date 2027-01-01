"""Keep stream reads independent of Studio inference."""

from pathlib import Path
from queue import Empty, Full, Queue
import sys
from threading import Event, Thread
from time import monotonic

import numpy as np

from ..audio import at_16khz
from ..benchmark.models import MODELS, check_models
from ..config import Settings
from ..recognition import prepare
from . import THRESHOLD
from .detectors import RMS
from .events import EventWriter
from .stream import RATE, frames

TURBO = "large-v3-turbo"
CONFIG_SHA256 = "b34fc29e4e11e0a25e812775dd67f4dd16fc2c8eb43d28ae25ff7d660ecb6379"


def turbo(*, language="auto"):
    print("Checking local FP16 Turbo…", file=sys.stderr)
    identity = check_models([TURBO])[TURBO]
    if identity["config_sha256"] != CONFIG_SHA256:
        raise ValueError("Unexpected Turbo config. Prepare the pinned revision in README.md.")
    path = Path("models", MODELS[TURBO][0])
    return prepare(Settings(model=path, language=language)), identity


def receive(target, decode, seconds=None, *, shared=False, threshold=THRESHOLD, detector=None,
            buffer_profile="default", language="auto", output="text"):
    """A bounded take retains raw audio in memory. Live listening keeps only pending speech."""
    recording = seconds is not None
    blocks, arrivals, emissions = [], [], []
    pending = Queue(maxsize=2)
    done, stop = Event(), Event()
    errors = []
    detector = detector if detector is not None else RMS(threshold)
    writer = EventWriter(language, detector.info["name"]) if output == "jsonl" and not recording else None
    detector.reset()

    def read():
        seq = 0
        try:
            source = frames(target, seconds, stop=stop, shared=shared, buffer_profile=buffer_profile)
            for arrival, pcm in source:
                if writer:
                    writer.observe(arrival)
                if recording:
                    blocks.append(pcm)
                    arrivals.append(arrival)
                event = detector.push(pcm)
                if event is None:
                    continue
                seq += 1
                try:
                    pending.put_nowait((seq, event))
                except Full:
                    if recording:
                        raise RuntimeError("Decoder behind. Take dropped, retry recording.")
                    if writer:
                        writer.queue_losses += 1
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
                seq, phrase = pending.get(timeout=0.1)
            except Empty:
                continue
            samples = at_16khz(phrase.samples, RATE)
            if writer:
                start = monotonic()
                text = decode(samples)
                writer.emit(seq, phrase, text, (monotonic() - start) * 1000)
                continue
            text = decode(samples).strip()
            if recording:
                if text:
                    emissions.append({"start": phrase.start, "end": phrase.end, "time": monotonic()})
            elif text:
                print(text, flush=True)
        if errors:
            raise errors[0]
        if recording and detector.unfinished:
            print("Unfinished phrase at take end. Skipped decoding the tail.", file=sys.stderr)
    finally:
        stop.set()
        reader.join()
        detector.reset()
        if writer:
            writer.finish()
    if recording:
        origin = arrivals[0]
        for event in emissions:
            event["time"] -= origin
        return np.concatenate(blocks), [t - origin for t in arrivals], emissions
