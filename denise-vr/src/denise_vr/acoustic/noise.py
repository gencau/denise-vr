"""Index and compare accepted noise takes from private acoustic sessions."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from uuid import uuid4

from ..audio import at_16khz
from ..benchmark.dataset import write_json
from . import noise_spectrum, storage
from .signal import db, levels, power
from .stream import BLOCK, RATE

PILOT = ("stationary", "slow", "fast")
LABELS = (*PILOT, "unknown")


def sample_ranges(intervals):
    ranges = {}
    for name, key, begin, end in intervals:
        if (name, key) in ranges:
            raise ValueError("Use one interval per noise take")
        start, stop = float(begin), float(end)
        if not 0 <= start < stop <= storage.NOISE_SECONDS:
            raise ValueError(f"Use increasing times between 0 and {storage.NOISE_SECONDS} seconds")
        first, last = round(start * RATE), round(stop * RATE)
        if first >= last:
            raise ValueError("Interval contains no samples")
        ranges[name, key] = first, last
    return ranges


def select(sources, intervals=()):
    """Yield a portable reference and the validated source audio, one take at a time."""
    ranges = sample_ranges(intervals)
    sessions = {}
    for label, name in sources:
        if label not in LABELS:
            raise ValueError(f"Expected one of {', '.join(LABELS)}")
        if name in sessions:
            raise ValueError("Select each session only once")
        sessions[name] = label
    if not sessions:
        raise ValueError("Select at least one noise source")

    seen = set()
    for name, label in sorted(sessions.items()):
        with storage.session(name) as folder:
            data, _ = storage.load(folder)
            condition = data["condition"]
            expected = "stationary" if label == "stationary" else "walking"
            if condition["motion"] != expected:
                raise ValueError(f"Label {label} requires a {expected} session")
            takes = [t for t in data["takes"] if t["id"].startswith("noise-")]
            if not takes:
                raise ValueError("Session has no accepted noise takes")
            for take in takes:
                pcm = storage.read_pcm(folder, take)
                if take["sha256"] in seen and pcm.any():
                    raise ValueError("Duplicate noise recording. Select each recording once.")
                seen.add(take["sha256"])
                start, end = ranges.pop((name, take["id"]), (0, len(pcm)))
                ref = {
                    "session": name, "id": take["id"], "sha256": take["sha256"],
                    "label": label, "background": condition["background"],
                    "motion": condition["motion"], "rate": RATE,
                    "start": start, "end": end, "original_samples": len(pcm),
                    "capture_detector": storage.capture_info(data),
                    "buffer_profile": data.get("buffer_profile", "default"),
                }
                yield ref, pcm, take["arrivals"]
    if ranges:
        raise ValueError("Interval must refer to a selected noise take")


def measure(ref, pcm, arrivals):
    start, end = ref["start"], ref["end"]
    samples = pcm[start:end]
    times = arrivals[start // BLOCK:(end + BLOCK - 1) // BLOCK]
    audio = at_16khz(samples.astype("float32") / 32768, RATE).astype("float64")
    if samples.min() == samples.max():
        # Do not measure edge effects from resampling a constant signal.
        audio.fill(samples[0] / 32768)
    return {"source": ref, "original": levels(pcm, arrivals),
            "bands": noise_spectrum.bands(audio),
            "rhythm": noise_spectrum.rhythm(audio),
            "selected": levels(samples, times), "power": power(samples)}


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        source = row["source"]
        groups[source["background"], source["label"]].append(row)
    results = []
    for background in sorted({bg for bg, _ in groups}):
        for label in LABELS:
            group = groups[background, label]
            if label == "unknown" and not group:
                continue
            selected = [r["selected"] for r in group]
            duration = sum(s["seconds"] for s in selected)
            usable = sum(s["seconds"] for s in selected if not s["silent"])
            energy = sum(r["power"] * r["selected"]["seconds"] for r in group)
            coverage = "missing"
            if label == "unknown":
                coverage = "reference"
            elif group:
                coverage = "complete" if len(group) >= 2 and usable >= 30 else "partial"
            results.append({
                "background": background, "label": label, "coverage": coverage,
                "takes": len(group), "original_seconds": sum(r["original"]["seconds"] for r in group),
                "selected_seconds": duration, "usable_seconds": usable,
                "silent_takes": sum(s["silent"] for s in selected),
                "rms_dbfs": db(energy / duration) if duration else None,
                "peak_dbfs": max((s["peak_dbfs"] for s in selected if not s["silent"]), default=None),
                "clipped": sum(s["clipped"] for s in selected),
                "gaps": sum(s["gaps"] for s in selected),
                "original_clipped": sum(r["original"]["clipped"] for r in group),
                "original_gaps": sum(r["original"]["gaps"] for r in group),
                "bands": noise_spectrum.pooled_bands(group),
                "rhythm": noise_spectrum.pooled_rhythm(group),
            })
    return results


def profile(sources, intervals=()):
    """Validate everything before publishing a private index alongside the first session."""
    rows = [measure(*selection) for selection in select(sources, intervals)]
    # select visits sorted session names and validated manifest order.
    canonical = json.dumps([r["source"] for r in rows], sort_keys=True, separators=(",", ":"))
    report = {
        "schema_version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
        "selection_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "analysis": noise_spectrum.SETTINGS, "takes": rows, "groups": summarize(rows),
    }
    with storage.session(rows[0]["source"]["session"]) as folder:
        path = folder / f"noise-profile-{uuid4().hex}.json"
        write_json(path, report)
    return path, report


def display(report):
    print(f"Selection SHA-256 {report['selection_sha256']}")
    edges = report["analysis"]["band_edges_hz"]
    print("Bands in Hz | " + " | ".join(f"{a}–{b}" for a, b in zip(edges, edges[1:])))
    for group in report["groups"]:
        print("{background} | {label} | {coverage} | {takes} takes | "
              "{selected_seconds:g}/{original_seconds:g} s selected | "
              "{usable_seconds:g} s usable".format(**group))
        if not group["takes"]:
            continue
        if group["rms_dbfs"] is None:
            print("  Digital silence. RMS and peak unavailable.")
        else:
            print("  RMS {rms_dbfs:.2f} dBFS | peak {peak_dbfs:.2f} dBFS".format(**group))
        print("  Full-scale samples {clipped}/{original_clipped} | gaps {gaps}/{original_gaps} "
              "(selected/original) | silent takes {silent_takes}".format(**group))
        bands = group["bands"]
        if bands["shares"] is None:
            print(f"  Bands unavailable. {bands['unavailable']}")
        else:
            print(f"  Power ({bands['seconds']} s) | " +
                  " | ".join(f"{v:.1%}" for v in bands["shares"]))
        rhythm = group["rhythm"]
        if rhythm["windows"]:
            print("  Rhythm {median_hz:.2f} Hz median | {min_hz:.2f}–{max_hz:.2f} Hz | "
                  "{windows} windows".format(**rhythm))
        else:
            print(f"  Rhythm unavailable. {rhythm['unavailable']}")
