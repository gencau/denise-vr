"""Guided capture with independent speech boundary annotations."""

import numpy as np

from ..benchmark.dataset import write_json
from ..benchmark.prompts import PROMPTS, VERSION
from ..benchmark.report import host_info
from .detectors import prepare_detector
from .live import receive, turbo
from .signal import levels
from .storage import (BY_ID, NOISE_SECONDS, SPEECH_SECONDS, accept, load, read_pcm,
                      session, validate_condition)
from .stream import RATE, destination


def record(args):
    destination(args.target)
    condition = dict(motion=args.motion, background=args.background,
                     distance_m=args.distance, speaker=args.speaker)
    validate_condition(condition)
    detector = prepare_detector(args.detector, args.threshold)
    with session(args.session, create=True) as folder:
        print(f"Private session at {folder}. Accepted audio and measurements remain until deleted.")
        print("Only record consenting speakers. Motion is a label. You control Denise separately.")
        decode, identity = turbo()
        initial = dict(version=2, prompt_version=VERSION, rate=RATE,
                       detector=detector.info, threshold=detector.info.get("threshold"),
                       buffer_profile=args.buffer_profile,
                       model=identity, host=host_info(), condition=condition, takes=[])
        data, _ = load(folder, initial)
        while True:
            ids = {t["id"] for t in data["takes"]}
            noise = sum(i.startswith("noise-") for i in ids)
            prompt = next((p for p in PROMPTS if p.id not in ids), None)
            print(f"{len(ids)-noise}/{len(PROMPTS)} prompts, {noise * NOISE_SECONDS} s of noise.")
            if prompt:
                print(f"{prompt.id}  {prompt.reference}")
                print(f"Enter starts {SPEECH_SECONDS} s. Speak once after Receiving, then pause.")
            action = input(f"n starts {NOISE_SECONDS} s without speech, q to finish > ").strip()
            if action == "q":
                return
            if action == "n":
                key, seconds = f"noise-{noise + 1}", NOISE_SECONDS
            elif action == "" and prompt:
                key, seconds = prompt.id, SPEECH_SECONDS
            else:
                continue
            pcm, times, events = receive(args.target, decode, seconds, shared=args.shared,
                                         detector=detector, buffer_profile=args.buffer_profile)
            info = levels(pcm, times)
            print(f"Capture closed. Peak {info['peak_dbfs']} dBFS, "
                  f"{info['clipped']} full-scale samples, {info['gaps']} delivery gaps.")
            choice = input("a accepts and saves, q exits, Enter discards > ").strip()
            if choice == "q":
                return
            if choice == "a":
                accept(folder, data, key, pcm, times, events)
            del pcm, times, events


def waveform(pcm):
    """One character per 100 ms, with whole-second ticks. No speech detector input."""
    bins = pcm.astype(float).reshape(-1, RATE // 10) / 32768
    rms = np.sqrt(np.mean(bins**2, axis=1))
    db = 20 * np.log10(np.maximum(rms, 1e-6))
    symbols = "".join(" .:-=+*#%@"[i] for i in np.clip((db + 72) // 6, 0, 9).astype(int))
    print("".join(f"{i:<10}" for i in range(len(symbols) // 10)))
    print(symbols)


def mark(name, only=None):
    with session(name) as folder:
        data, bounds = load(folder)
        takes = [t for t in data["takes"] if t["id"] in BY_ID and (not only or only == t["id"])]
        if not takes:
            raise ValueError("No matching prompted take")
        for take in takes:
            key = take["id"]
            existing = [i / RATE for i in bounds.get(key, [])]
            print(key, BY_ID[key].reference, existing, take["filename"])
            waveform(read_pcm(folder, take))
            while True:
                answer = input("Speech start and end in seconds, Enter keeps current, q exits > ")
                if answer.strip() == "q":
                    return
                if not answer.strip():
                    break
                try:
                    start, end = (round(float(s) * RATE) for s in answer.split())
                    if 0 <= start < end <= SPEECH_SECONDS * RATE:
                        bounds[key] = [start, end]
                        write_json(folder / "marks.json", bounds)
                        break
                except (ValueError, OverflowError):
                    pass
                print(f"Use two increasing times between 0 and {SPEECH_SECONDS} seconds.")
