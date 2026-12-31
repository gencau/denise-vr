"""Frequency distribution and amplitude modulation on the decoder's sample clock."""

import numpy as np
from scipy import signal

RATE = 16000
EDGES = [0, 150, 300, 1000, 3000, 6000, 8000]
SEGMENT = 4096
FRAME = RATE // 100
FLOOR_DB = -120
RHYTHM_SECONDS = 4
NFFT = 10_000
SEARCH = (0.8, 10)
SETTINGS = {
    "version": 1, "sample_rate": RATE, "band_edges_hz": EDGES, "welch_samples": SEGMENT,
    "window": "hann", "welch_overlap": 0.5, "band_weighting": "equal nonzero seconds",
    "frame_ms": 10, "floor_dbfs": FLOOR_DB, "rhythm_seconds": RHYTHM_SECONDS,
    "hop_seconds": 1, "rhythm_fft": NFFT, "rhythm_range_hz": SEARCH,
}


def band_shares(frequencies, spectra):
    # Internal edges belong to the upper band. The final band includes Nyquist.
    edges = np.searchsorted(frequencies, EDGES[1:-1])
    powers = np.add.reduceat(spectra, np.r_[0, edges], axis=1)
    totals = powers.sum(axis=1)
    valid = totals > 0
    return powers[valid] / totals[valid, None]


def bands(samples):
    """Keep counts so a one-second excerpt cannot outweigh a longer take."""
    count, tail = divmod(len(samples), RATE)
    result = {"seconds": 0, "zero_power_seconds": 0, "trailing_samples": tail,
              "shares": None, "unavailable": None}
    if not count:
        result["unavailable"] = "Less than one full second"
        return result
    seconds = samples[:count * RATE].reshape(count, RATE)
    frequencies, spectra = signal.welch(seconds, RATE, window="hann", nperseg=SEGMENT,
                                        noverlap=SEGMENT // 2)
    fractions = band_shares(frequencies, spectra)
    result["seconds"] = len(fractions)
    result["zero_power_seconds"] = count - len(fractions)
    if len(fractions):
        result["shares"] = fractions.mean(axis=0).tolist()
    else:
        result["unavailable"] = "No spectral power in complete seconds"
    return result


def pooled_bands(rows):
    items = [r["bands"] for r in rows]
    valid = [item for item in items if item["seconds"]]
    weights = [item["seconds"] for item in valid]
    shares = np.average([item["shares"] for item in valid], axis=0, weights=weights) if valid else None
    return {
        "shares": shares.tolist() if valid else None, "seconds": sum(weights),
        "zero_power_seconds": sum(item["zero_power_seconds"] for item in items),
        "trailing_samples": sum(item["trailing_samples"] for item in items),
        "unavailable": None if valid else "No complete seconds with spectral power",
    }


def rhythm(samples):
    """Find peaks in the level envelope. Never combine samples across take boundaries."""
    count = len(samples) // FRAME
    frames = samples[:count * FRAME].reshape(count, FRAME)
    power = np.mean(frames ** 2, axis=1)
    envelope = 10 * np.log10(np.maximum(power, 10 ** (FLOOR_DB / 10)))
    peaks = []
    skipped = 0
    size = RHYTHM_SECONDS * 100
    for start in range(0, count - size + 1, 100):
        window = signal.detrend(envelope[start:start + size])
        if np.ptp(window) < 1e-6:
            skipped += 1
            continue
        freq, density = signal.periodogram(window, fs=100, window="hann", nfft=NFFT)
        candidates = (freq >= SEARCH[0]) & (freq <= SEARCH[1])
        peaks.append(float(freq[candidates][np.argmax(density[candidates])]))
    reason = None
    if not peaks:
        reason = "Constant or silent levels" if skipped else "Less than four seconds"
    return {"peaks_hz": peaks, "skipped_windows": skipped, "unavailable": reason}


def pooled_rhythm(rows):
    peaks = [hz for r in rows for hz in r["rhythm"]["peaks_hz"]]
    return {
        "windows": len(peaks),
        "skipped_windows": sum(r["rhythm"]["skipped_windows"] for r in rows),
        "median_hz": float(np.median(peaks)) if peaks else None,
        "min_hz": min(peaks, default=None), "max_hz": max(peaks, default=None),
        "unavailable": None if peaks else "No four-second windows with changing levels",
    }
