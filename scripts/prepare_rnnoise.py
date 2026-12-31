"""One-time Apple silicon build of Xiph RNNoise with the standard embedded model."""

import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from denise_vr.benchmark.rnnoise import LIBRARY, PIN, ROOT, digest, verified

# Portable source list from Makefile.am at the pinned revision.
SOURCES = ("denoise", "rnn", "pitch", "kiss_fft", "celt_lpc", "nnet", "nnet_default",
           "parse_lpcnet_weights", "rnnoise_data", "rnnoise_tables")


def archive(folder, url, checksum):
    path = folder / f"{checksum}.tar.gz"
    subprocess.run(["curl", "-fsSL", "--retry", "2", "--proto", "=https", url,
                    "-o", str(path)], check=True)
    if digest(path) != checksum:
        raise ValueError(f"Unexpected checksum for {url}")
    return tarfile.open(path)


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ROOT) as temp:
        folder = Path(temp).resolve()
        revision, weights = PIN["revision"], PIN["weights_sha256"]
        with archive(folder, f"https://codeload.github.com/xiph/rnnoise/tar.gz/{revision}",
                     PIN["source_sha256"]) as source:
            source.extractall(folder, filter="data")
        src = folder / f"rnnoise-{revision}"
        if (src / "model_version").read_text().strip() != weights:
            raise ValueError("RNNoise model version mismatch")
        with archive(folder, f"https://media.xiph.org/rnnoise/models/rnnoise_data-{weights}.tar.gz",
                     weights) as model:
            for name in ("src/rnnoise_data.c", "src/rnnoise_data.h"):
                model.extract(name, src, filter="data")

        subprocess.run(["/usr/bin/clang", "-arch", "arm64", "-O3", "-dynamiclib",
                        "-Iinclude", "-Isrc", *[f"src/{name}.c" for name in SOURCES],
                        "-o", str(folder / LIBRARY)], cwd=src, check=True)
        build = {**PIN, "library_sha256": digest(folder / LIBRARY)}
        (folder / "build.json").write_text(json.dumps(build, indent=2) + "\n")
        verified(folder)
        for name in (LIBRARY, "build.json"):
            (folder / name).replace(ROOT / name)
    print("Verified RNNoise", verified(ROOT))


if __name__ == "__main__":
    main()
