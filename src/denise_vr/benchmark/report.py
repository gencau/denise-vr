"""Keep transcripts in the private report. Print just the summary."""

from datetime import datetime, timezone
from importlib.metadata import version
import platform
import subprocess
from uuid import uuid4

from ..recognition import DECODE_OPTIONS, MAX_COMPRESSION_RATIO
from .dataset import write_json
from .prompts import PROMPTS, VERSION
from .scoring import score, summarize


def host_info():
    def sysctl(key):
        return subprocess.check_output(["/usr/sbin/sysctl", "-n", key], text=True).strip()

    return {
        "chip": sysctl("machdep.cpu.brand_string"),
        "ram_bytes": int(sysctl("hw.memsize")),
        "architecture": platform.machine(),
        "macos": platform.mac_ver()[0],
        "python": platform.python_version(),
        "packages": {p: version(p) for p in ("denise-vr", "mlx", "mlx-whisper", "numpy", "scipy")},
    }


def publish(folder, fingerprint, models, results, seed):
    expected = [(name, mode) for name in models for mode in ("auto", "fixed")]
    if [(r["model"], r["mode"]) for r in results] != expected:
        raise ValueError("Incomplete model comparison")
    runs = []
    for result in results:
        rows = [score(p, r) for p, r in zip(PROMPTS, result["rows"], strict=True)]
        runs.append({**result, "rows": rows, "metrics": summarize(rows)})

    now = datetime.now(timezone.utc)
    report = {
        "schema_version": 1, "created_utc": now.isoformat(),
        "prompt_version": VERSION, "dataset_sha256": fingerprint,
        "host": host_info(), "models": models,
        "decoding": {**DECODE_OPTIONS, "max_compression_ratio": MAX_COMPRESSION_RATIO,
                     "seed": seed, "sample_rate": 16000},
        "runs": runs,
    }
    path = folder / f"report-{now:%Y%m%dT%H%M%SZ}-{uuid4().hex}.json"
    write_json(path, report)
    print("Offline recognition. Times in ms, peak MLX in MiB.")
    print("Model           Mode     FR hits   WER   EN hits   WER    Load   First  Median   Worst    Peak")
    for run in runs:
        fields = []
        for lang in ("fr", "en"):
            group = run["metrics"][lang]
            hits = f"{group['command_hits']}/{group['commands']}"
            fields.append(f"{hits:>7} {group['wer']:6.1%}")
        print(f"{run['model']:<15} {run['mode']:<6} {' '.join(fields)}"
              f" {run['preparation_ms']:7.0f} {run['first_decode_ms']:7.0f}"
              f" {run['median_ms']:7.0f} {run['slowest_ms']:7.0f}"
              f" {run['peak_mlx_bytes'] / 2**20:7.0f}")
    print(f"Private report: {path}")
    return path
