"""Signal measurements on raw PCM16 at the receiver."""

import numpy as np

from .stream import RATE


def db(value):
    return round(float(10 * np.log10(value)), 2) if value > 0 else None


def levels(pcm, times):
    signal = pcm.astype(np.float64) / 32768
    return {
        "seconds": len(pcm) / RATE,
        "silent": not bool(pcm.any()),
        "rms_dbfs": db(np.mean(signal ** 2)),
        "peak_dbfs": db(np.max(signal ** 2)),
        "clipped": int(np.count_nonzero((pcm == 32767) | (pcm == -32768))),
        "gaps": int(np.sum(np.diff(times) > 0.1)),
    }

def power(pcm):
    return float(np.mean((pcm.astype(np.float64) / 32768) ** 2))


def spectrum(pcm):
    from scipy.signal import welch

    frequency, density = welch(pcm.astype(float) / 32768, fs=RATE, nperseg=4096)
    return {"bin_hz": float(frequency[1]), "power_per_hz": density.tolist(),
            "peak_hz": float(frequency[np.argmax(density)]) if density.any() else None}


def snr(mixed, noise, clipped):
    if noise is None:
        return None, "No matching noise take"
    if clipped:
        return None, "Full-scale samples"
    if noise <= 0 or mixed <= noise:
        return None, "Zero noise power or no measurable excess speech power"
    return db((mixed - noise) / noise), None


def noise_rates(rows):
    seconds = sum(row["levels"]["seconds"] for row in rows)
    triggers = sum(len(row["events"]) for row in rows)
    texts = sum(bool(evt["text"]) for row in rows for evt in row["events"])
    return {
        "seconds": seconds, "triggers": triggers, "nonempty": texts,
        "triggers_per_min": triggers * 60 / seconds if seconds else None,
        "nonempty_per_min": texts * 60 / seconds if seconds else None,
    }
