"""Interactive terminal recording. No model or decoding is needed here."""

import select
import sys

import numpy as np

from ..audio import BLOCKS_PER_SECOND, microphone
from ..config import Settings
from .dataset import accept, read_manifest, session_dir
from .prompts import PROMPTS


def stop_requested():
    if not select.select([sys.stdin], [], [], 0)[0]:
        return False
    if not sys.stdin.readline():
        raise EOFError
    return True


def take(settings: Settings):
    blocks = []
    with microphone(settings.device, recording=True) as (stream, rate):
        for _ in range(10 * BLOCKS_PER_SECOND):
            samples, overflow = stream.read(rate // BLOCKS_PER_SECOND)
            if overflow:
                print("Input overflow. Please retry.")
                return None
            blocks.append(samples[:, 0])
            if stop_requested():
                break
        else:
            print("Reached the 10 second limit. Please retry.")
            return None

    levels = np.sqrt(np.mean(np.square(blocks), axis=1))
    if np.count_nonzero(levels >= settings.threshold) < 3:
        print("No clear speech detected. Check the microphone and retry.")
        return None
    return np.concatenate(blocks), rate


def record_session(name: str, settings: Settings):
    folder = session_dir(name, create=True)
    start = len(read_manifest(folder)["clips"])
    print(f"Private session: {folder}")
    print("Only accepted takes are saved. They stay here until you delete the session.")
    print("Read each prompt after you see Recording. Press Enter to stop within 10 seconds.")
    for index, prompt in enumerate(PROMPTS[start:], start + 1):
        while True:
            print(f"\n{index}/{len(PROMPTS)}  [{prompt.language}]  {prompt.reference}")
            action = input("Enter to start, q to quit: ").strip().lower()
            if action == "q":
                return
            if action:
                continue
            result = take(settings)
            if result is None:
                continue
            samples, rate = result
            print(f"Mic off. Captured {len(samples) / rate:.1f} seconds.")
            action = input("a to accept and save, q to quit, Enter to retry: ").strip().lower()
            if action == "q":
                return
            if action == "a":
                accept(folder, prompt, samples, rate)
                print(f"Saved {prompt.id}.")
                break
    print(f"All {len(PROMPTS)} takes accepted for {name}.")
