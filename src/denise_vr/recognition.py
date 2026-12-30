"""Offline MLX Whisper inference. Only the setup command may fetch weights."""

import os
import sys

from .config import Settings

PREPARE = (
    "Prepare the multilingual model first with 'uv run hf download "
    "mlx-community/whisper-small-mlx config.json weights.npz "
    "--local-dir models/whisper-small-mlx' or check your model setting."
)


def _load(directory: str):
    # Use the same cache as transcribe so the model loads only once.
    import mlx.core as mx
    from mlx_whisper.transcribe import ModelHolder, transcribe

    model = ModelHolder.get_model(directory, mx.float16)
    if not model.is_multilingual:
        raise ValueError("An English-only model cannot transcribe French")
    return transcribe


def prepare(settings: Settings):
    os.environ["HF_HUB_OFFLINE"] = "1"
    directory = settings.model.resolve()
    if not (directory / "config.json").is_file() or not any(
        (directory / name).is_file() for name in ("weights.npz", "weights.safetensors")
    ):
        raise ValueError(f"Incomplete local model at {directory}. {PREPARE}")
    try:
        transcribe = _load(str(directory))
    except Exception as exc:
        raise RuntimeError(f"Cannot load model at {directory}: {exc}. {PREPARE}") from exc

    def decode(samples):
        result = transcribe(
            samples,
            path_or_hf_repo=str(directory),
            language=None if settings.language == "auto" else settings.language,
            task="transcribe",
            condition_on_previous_text=False,
            initial_prompt="Denise, bonjour ! Hello, Denise!",
            # Retry repetitive output. Do not override a high no-speech score
            # just because the guessed text has high token probabilities.
            temperature=(0.0, 0.2, 0.4),
            logprob_threshold=None,
            verbose=None,
        )
        if any(segment["compression_ratio"] > 2.4 for segment in result["segments"]):
            print("Whisper repeated itself. Skipping unreliable phrase.", file=sys.stderr)
            return ""
        return result["text"].strip()

    return decode
