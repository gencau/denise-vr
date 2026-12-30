"""Local CPU inference for the Silero VAD 6.3 ONNX model."""

import hashlib
from pathlib import Path

import numpy as np

MODEL = Path("models/silero-vad/silero_vad.onnx")
SHA256 = "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"
PREPARE = "Run 'uv sync --locked --extra silero' and 'uv run --extra silero scripts/prepare_silero.py' in the project root."
FRAME = 512
CONTEXT = 64


def verified(path):
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise ValueError(f"Unexpected Silero checksum for {path}")
    return payload


class Model:
    def __init__(self):
        try:
            payload = verified(MODEL)
            import onnxruntime as ort

            ort.disable_telemetry_events()
            options = ort.SessionOptions()
            options.intra_op_num_threads = options.inter_op_num_threads = 1
            self.session = ort.InferenceSession(payload, sess_options=options,
                                                providers=["CPUExecutionProvider"])
            self.version = ort.__version__
            if ({i.name for i in self.session.get_inputs()} != {"input", "state", "sr"}
                    or {o.name for o in self.session.get_outputs()} != {"output", "stateN"}):
                raise ValueError("Unexpected Silero input or output names")
            self.reset()
            self.probability(np.zeros(FRAME, dtype=np.float32))
            self.reset()
        except Exception as exc:
            raise RuntimeError(f"Cannot prepare Silero VAD ({exc}). {PREPARE}") from exc

    def reset(self):
        self.context = np.zeros(CONTEXT, dtype=np.float32)
        self.state = np.zeros((2, 1, 128), dtype=np.float32)

    def probability(self, frame):
        inputs = {"input": np.concatenate((self.context, frame))[None, :],
                  "state": self.state, "sr": np.array(16000, dtype=np.int64)}
        output, state = self.session.run(["output", "stateN"], inputs)
        if (output.shape != (1, 1) or not 0 <= output.item() <= 1
                or state.shape != self.state.shape or not np.isfinite(state).all()):
            raise ValueError("Invalid Silero VAD output")
        self.context[:] = frame[-CONTEXT:]
        self.state = state
        return float(output.item())


# The causal version of the 3:1 polyphase filter used by scipy.signal.resample_poly.
# Its group delay is 30 input samples. Carry both the FIR history and frame remainder.
DELAY = 30


class Framer:
    def __init__(self):
        from scipy.signal import firwin
        self.taps = firwin(2 * DELAY + 1, 1 / 3, window=("kaiser", 5.0)).astype(np.float32)
        self.reset()

    def reset(self):
        self.history = np.zeros(len(self.taps) - 1, dtype=np.float32)
        self.remainder = np.empty(0, dtype=np.float32)
        self.consumed = 0
        self.phase = 0

    def frames(self, samples):
        from scipy.signal import lfilter
        filtered, self.history = lfilter(self.taps, [np.float32(1)], samples, zi=self.history)
        down = filtered[self.phase::3]
        self.phase = (self.phase - len(samples)) % 3
        available = np.concatenate((self.remainder, down))
        used = len(available) // FRAME * FRAME
        self.remainder = available[used:].copy()
        for frame in available[:used].reshape(-1, FRAME):
            self.consumed += 3 * FRAME
            yield self.consumed - DELAY, frame
