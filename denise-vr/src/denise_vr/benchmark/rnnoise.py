"""Pinned native RNNoise for offline comparisons only."""

import ctypes
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path("models/rnnoise")
LIBRARY = "librnnoise.dylib"
PIN = {
    "revision": "70f1d256acd4b34a572f999a05c87bf00b67730d",
    "source_sha256": "f61ee0b3f4c4cd337303e003d333357c5eaf25ef5d75a742109ee59e9a0a3932",
    "weights_sha256": "0a8755f8e2d834eff6a54714ecc7d75f9932e845df35f8b59bc52a7cfe6e8b37",
}
PREPARE = "Run 'uv run scripts/prepare_rnnoise.py' in the project root."


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified(root):
    manifest = json.loads((root / "build.json").read_text())
    if manifest != {**PIN, "library_sha256": digest(root / LIBRARY)}:
        raise ValueError("RNNoise build or checksum mismatch")
    return manifest


FRAME = 480


class Model:
    """Process complete 48 kHz frames in floating-point PCM16 units."""

    def __init__(self, root=ROOT):
        try:
            self.identity = verified(root)
            lib = ctypes.CDLL(str((root / LIBRARY).resolve()))
            state = ctypes.c_void_p
            frame = np.ctypeslib.ndpointer(dtype=np.float32, shape=(FRAME,), flags="C_CONTIGUOUS")
            lib.rnnoise_get_frame_size.argtypes = []
            lib.rnnoise_get_frame_size.restype = ctypes.c_int
            if lib.rnnoise_get_frame_size() != FRAME:
                raise ValueError("Unexpected RNNoise frame size")
            lib.rnnoise_create.argtypes = [state]
            lib.rnnoise_create.restype = state
            lib.rnnoise_destroy.argtypes = [state]
            lib.rnnoise_destroy.restype = None
            lib.rnnoise_process_frame.argtypes = [state, frame, frame]
            lib.rnnoise_process_frame.restype = ctypes.c_float
            self.lib = lib
        except (ValueError, OSError, AttributeError) as exc:
            raise RuntimeError(f"Cannot load RNNoise ({exc}). {PREPARE}") from exc

    def process(self, pcm):
        if pcm.dtype != np.float32 or pcm.ndim != 1 or not pcm.size or pcm.size % FRAME:
            raise ValueError("Expected complete 480-sample float32 frames")
        state = self.lib.rnnoise_create(None)
        if not state:
            raise RuntimeError(f"Cannot create RNNoise state. {PREPARE}")
        try:
            output = np.empty_like(pcm)
            for src, dst in zip(pcm.reshape(-1, FRAME), output.reshape(-1, FRAME), strict=True):
                self.lib.rnnoise_process_frame(state, dst, src)
            return output
        finally:
            self.lib.rnnoise_destroy(state)
