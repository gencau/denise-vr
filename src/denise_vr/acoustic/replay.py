"""Score manually bounded and automatically detected speech from the same PCM."""

from datetime import datetime, timezone
import hashlib
import json
from statistics import median
from time import perf_counter, perf_counter_ns
from uuid import uuid4

from ..audio import at_16khz
from ..benchmark.dataset import write_json
from ..benchmark.repeatability import EQUIVALENCE_VERSION, FRENCH_VARIANTS, latency, score_trial
from ..benchmark.report import host_info
from ..recognition import DECODE_OPTIONS, MAX_COMPRESSION_RATIO
from . import THRESHOLD
from .detectors import RMS, describe, prepare_detector
from .live import turbo
from .signal import levels, noise_rates, power, snr, spectrum
from .storage import BY_ID, capture_info, load, read_pcm, session
from .stream import BLOCK, RATE


def transcribe(decode, signal):
    samples = at_16khz(signal, RATE)
    start = perf_counter()
    text = decode(samples).strip()
    return {"text": text, "decode_ms": (perf_counter() - start) * 1000}


def detect(pcm, decode, detector):
    detector.reset()
    try:
        # Takes are bounded. Finish timing detection before any decoder work.
        start = perf_counter_ns()
        phrases = [p for block in pcm.reshape(-1, BLOCK) if (p := detector.push(block))]
        elapsed_ms = (perf_counter_ns() - start) / 1_000_000
        unfinished = detector.unfinished
    finally:
        detector.reset()
    events = [{"start": p.start, "end": p.end, "capped": p.capped,
               **transcribe(decode, p.samples)} for p in phrases]
    return events, unfinished, elapsed_ms


def receiver_delay(take, start, end):
    times = [e["time"] for e in take["emissions"] if e["start"] < end and e["end"] > start]
    if not times:
        return None, "No live output overlapping the marked speech"
    delay = max(times) - take["arrivals"][(end - 1) // BLOCK]
    if delay < 0:
        return None, "Output preceded the end of speech"
    return round(delay * 1000, 2), None


def evaluate(take, pcm, bounds, decode, detector=None):
    if detector is None:
        detector = RMS(THRESHOLD)
    events, unfinished, detector_ms = detect(pcm, decode, detector)
    key = take["id"]
    row = {"id": key, "levels": levels(pcm, take["arrivals"]), "events": events,
           "unfinished": unfinished, "detector_ms": detector_ms}
    if key not in BY_ID:
        return {**row, "noise_power": power(pcm), "spectrum": spectrum(pcm)}
    if key not in bounds:
        return {**row, "unavailable": "Speech boundaries missing"}
    start, end = bounds[key]
    signal = pcm[start:end]
    matched = [e for e in events if e["start"] < end and e["end"] > start]
    joined = " ".join(e["text"] for e in matched if e["text"])
    delay, reason = receiver_delay(take, start, end)
    return {
        **row, "missed": not matched, "extra_fragments": max(0, len(matched) - 1),
        "outside": len(events) - len(matched), "interval_power": power(signal),
        "receiver_ms": delay, "timing_unavailable": reason,
        "marked": score_trial(BY_ID[key], transcribe(decode, signal.astype("float32") / 32768)),
        "automatic": score_trial(BY_ID[key], {"text": joined}),
    }


def scores(rows):
    edits = sum(r["word_edits"] for r in rows)
    words = sum(len(r["reference_words"]) for r in rows)
    commands = [r for r in rows if r["category"] == "command"]
    return {
        "clips": len(rows), "words": words, "edits": edits, "wer": edits / words if words else None,
        "commands": len(commands), "exact": sum(r["command_match"] for r in commands),
        "equivalent": sum(r["equivalent_match"] for r in commands),
    }


def summarize(rows):
    noise = [r for r in rows if "noise_power" in r]
    paired = [r for r in rows if "marked" in r]
    duration = sum(r["levels"]["seconds"] for r in noise)
    baseline = (sum(r["noise_power"] * r["levels"]["seconds"] for r in noise) / duration
                if duration else None)
    clipped_noise = any(r["levels"]["clipped"] for r in noise)
    for row in paired:
        row["snr_db"], row["snr_unavailable"] = snr(
            row["interval_power"], baseline, clipped_noise or row["levels"]["clipped"])
    by_language = {}
    for language in ("fr", "en"):
        group = [r for r in paired if r["marked"]["language"] == language]
        by_language[language] = {
            "marked": scores([r["marked"] for r in group]),
            "automatic": scores([r["automatic"] for r in group]),
            "missed": sum(r["missed"] for r in group),
            "fragmented": sum(r["extra_fragments"] > 0 for r in group),
            "outside": sum(r["outside"] for r in group),
        }
    receiver = [{"decode_ms": r["receiver_ms"]} for r in paired if r["receiver_ms"] is not None]
    detection = [{"decode_ms": r["detector_ms"]} for r in rows]
    automatic = [e for row in rows for e in row["events"]]
    ratios = [row["snr_db"] for row in paired if row["snr_db"] is not None]
    noise_levels = [row["levels"]["rms_dbfs"] for row in noise
                    if row["levels"]["rms_dbfs"] is not None]
    return {
        "noise": noise_rates(noise), "languages": by_language,
        "noise_rms_median_dbfs": median(noise_levels) if noise_levels else None,
        "median_snr_db": median(ratios) if ratios else None,
        "snr_count": len(ratios),
        "prompts": len(rows) - len(noise), "annotated": len(paired), "expected": len(BY_ID),
        "unfinished": sum(r["unfinished"] for r in rows),
        "capped": sum(e["capped"] for e in automatic),
        "gaps": sum(r["levels"]["gaps"] for r in rows),
        "full_scale_samples": sum(r["levels"]["clipped"] for r in rows),
        "receiver": latency(receiver) if receiver else None,
        "offline_detector_per_take": latency(detection) if detection else None,
        "offline_marked": latency([r["marked"] for r in paired]) if paired else None,
        "offline_events": latency(automatic) if automatic else None,
        "end_to_end_unavailable": "No synchronized source timestamps",
    }


def display(summary):
    print("Prompted takes {prompts}/{expected}, annotated {annotated}. "
          "Unfinished {unfinished}, capped {capped}, gaps {gaps}, "
          "full-scale samples {full_scale_samples}.".format(**summary))
    noise = summary["noise"]
    if noise["seconds"]:
        print("Noise {seconds:.1f} s | triggers/min {triggers_per_min:.2f} | "
              "nonempty/min {nonempty_per_min:.2f}".format(**noise))
        if summary["noise_rms_median_dbfs"] is not None:
            print("Median noise RMS {noise_rms_median_dbfs:.1f} dBFS".format(**summary))
        if summary["snr_count"]:
            print("Median estimated SNR {median_snr_db:.1f} dB | n={snr_count}".format(**summary))
        else:
            print("SNR unavailable. Check annotations, clipping and noise power.")
    else:
        print("Noise rates and SNR unavailable without a matching noise take.")
    for language, group in summary["languages"].items():
        if not group["marked"]["clips"]:
            print(f"{language} | no annotated speech")
            continue
        print(f"{language} | missed {group['missed']} | fragmented {group['fragmented']} | "
              f"outside {group['outside']}")
        for mode in ("marked", "automatic"):
            s = group[mode]
            print(f"  {mode} | {s['clips']} clips | WER {s['wer']:.1%} | "
                  f"exact {s['exact']}/{s['commands']} | equivalent {s['equivalent']}/{s['commands']}")
    for key in ("receiver", "offline_detector_per_take", "offline_marked", "offline_events"):
        times = summary[key]
        if times:
            print(f"{key} ms | median {times['median_ms']:.1f} | p95 {times['p95_ms']:.1f} "
                  f"| n={times['count']}")


def replay(name, threshold=None, detector_name=None):
    with session(name) as folder:
        data, marks = load(folder)
        if not data["takes"]:
            raise ValueError("No accepted acoustic takes")
        capture = capture_info(data)
        selected = detector_name or capture["name"]
        if selected == "rms" and threshold is None:
            threshold = data["threshold"]
        detector = prepare_detector(selected, threshold)
        decode, identity = turbo()
        if identity != data["model"]:
            raise ValueError("Capture and replay checkpoints differ")
        profile = data.get("buffer_profile", "default")
        print(f"Capture and receiver timing | {describe(capture)} | buffer profile {profile}")
        print(f"Offline replay | {selected}")
        rows = [evaluate(take, read_pcm(folder, take), marks, decode, detector)
                for take in data["takes"]]
        summary = summarize(rows)
        fingerprint = hashlib.sha256(json.dumps([data, marks], sort_keys=True).encode()).hexdigest()
        report = {
            "schema_version": 2, "created_utc": datetime.now(timezone.utc).isoformat(),
            "session": name, "dataset_sha256": fingerprint, "condition": data["condition"],
            "capture_host": data["host"], "replay_host": host_info(), "model": identity,
            "prompt_version": data["prompt_version"], "equivalence_version": EQUIVALENCE_VERSION,
            "variants": dict(FRENCH_VARIANTS), "threshold": detector.info.get("threshold"),
            "capture_detector": capture, "replay_detector": detector.info,
            "receiver_detector": capture["name"], "marks": marks,
            "capture_threshold": data["threshold"], "buffer_profile": profile,
            "decoding": {**DECODE_OPTIONS, "max_compression_ratio": MAX_COMPRESSION_RATIO,
                         "language": "auto", "sample_rate": 16000},
            "summary": summary, "takes": rows,
        }
        path = folder / f"acoustic-report-{uuid4().hex}.json"
        write_json(path, report)
        print(f"Dataset SHA-256 {fingerprint}")
        display(summary)
        print(f"Private report at {path}")
        return path
