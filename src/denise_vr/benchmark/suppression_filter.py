"""Silero-guided spectral attenuation for the offline benchmark only."""

from time import perf_counter

import numpy as np

from ..acoustic.silero import FRAME
from .mixtures import RATE, checked

HOP = FRAME // 2
QUIET_FRAMES = 5
THRESHOLD = 0.20


def eligible_frames(samples, model):
    """A decision covers one original 32 ms frame. Incomplete tails stay protected."""
    model.reset()
    quiet = 0
    eligible = []
    try:
        for start in range(0, len(samples) - FRAME + 1, FRAME):
            probability = model.probability(samples[start:start + FRAME])
            quiet = quiet + 1 if probability < THRESHOLD else 0
            eligible.append(quiet >= QUIET_FRAMES)
    finally:
        model.reset()
    return eligible


def can_update(eligible, start):
    # A half-hop offset can span two VAD frames. Both must be confident noise.
    first = start // FRAME
    last = (start + FRAME - 1) // FRAME
    return first >= 0 and last < len(eligible) and eligible[first] and eligible[last]


INITIAL_UPDATES = 5
TIME_CONSTANT = 0.5
MIN_GAIN = 0.5
SMOOTHING = 0.5
WINDOW = np.hanning(FRAME + 1)[:-1]
SETTINGS = {
    "version": 1, "vad_threshold": THRESHOLD, "quiet_frames": QUIET_FRAMES,
    "frame": FRAME, "hop": HOP, "window": "periodic Hann", "initial_updates": INITIAL_UPDATES,
    "time_constant_s": TIME_CONSTANT, "min_gain": MIN_GAIN, "smoothing": SMOOTHING,
    "frequency_kernel": [0.25, 0.5, 0.25],
}


def spectral_gain(power, estimate, previous):
    ratio = np.divide(estimate, power, out=np.zeros_like(power), where=power > 0)
    gain = np.sqrt(np.clip(1 - ratio, MIN_GAIN ** 2, 1))
    smooth = np.convolve(np.pad(gain, 1, mode="edge"), SETTINGS["frequency_kernel"], mode="valid")
    return SMOOTHING * previous + (1 - SMOOTHING) * smooth


def attenuate(samples, eligible):
    """Keep estimator and overlap state local to a single synthetic example."""
    padded = np.pad(samples, (HOP, HOP + (-len(samples) % HOP)))
    output = np.zeros_like(padded, dtype=np.float64)
    weights = np.zeros_like(output)
    estimate = np.zeros(FRAME // 2 + 1)
    gain = np.ones_like(estimate)
    updates = 0
    alpha = 1 - np.exp(-HOP / (RATE * TIME_CONSTANT))
    for offset in range(0, len(samples) + HOP, HOP):
        span = slice(offset, offset + FRAME)
        spectrum = np.fft.rfft(padded[span] * WINDOW)
        power = np.abs(spectrum) ** 2
        if can_update(eligible, offset - HOP):
            updates += 1
            step = 1 / updates if updates <= INITIAL_UPDATES else alpha
            estimate += step * (power - estimate)
        if updates >= INITIAL_UPDATES:
            gain = spectral_gain(power, estimate, gain)
        output[span] += np.fft.irfft(spectrum * gain) * WINDOW
        weights[span] += WINDOW ** 2

    if updates < INITIAL_UPDATES:
        return samples.copy(), updates
    original = slice(HOP, HOP + len(samples))
    return (output[original] / weights[original]).astype(np.float32), updates


def paired_audio(samples, model):
    candidate = samples.copy()
    start = perf_counter()
    eligible = eligible_frames(candidate, model)
    filtered, updates = attenuate(candidate, eligible)
    elapsed = (perf_counter() - start) * 1000
    if filtered.shape != samples.shape:
        raise ValueError("Suppression changed the decoder window")
    info = {"updates": updates, "active": updates >= INITIAL_UPDATES,
            "eligible_frames": sum(eligible), "vad_frames": len(eligible), "filter_ms": elapsed}
    return {"control": samples, "filtered": checked(filtered)}, info
