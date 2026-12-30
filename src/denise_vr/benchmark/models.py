"""Pin the three reference checkpoints. Validate them before any inference."""

import hashlib
import json
from pathlib import Path

# Directory, expected weights, Hugging Face LFS SHA-256.
MODELS = {
    "small": (
        "whisper-small-mlx", "weights.npz",
        "55b6674c9b339702d486e2b1573839a66f8ec8f821ed2886993ef717a86b09f5",
    ),
    "large-v3-turbo": (
        "whisper-large-v3-turbo", "weights.safetensors",
        "951ed3fc1203e6a62467abb2144a96ce7eafca8fa77e3704fdb8635ff3e7f8a6",
    ),
    "large-v3": (
        "whisper-large-v3-mlx", "weights.npz",
        "05ff791ce3630fae47e7c51004e9666204d786246ec07cac6110af768099b40d",
    ),
}


def check_models(names=None):
    identities = {}
    for name in MODELS if names is None else names:
        folder, filename, expected = MODELS[name]
        path = Path("models", folder)
        config = path / "config.json"
        weights = path / filename
        if not config.is_file() or not weights.is_file():
            raise ValueError(f"Missing {name}. Prepare {config} and {weights} as in README.md.")
        # The MLX loader gives safetensors priority over NPZ.
        if filename == "weights.npz" and (path / "weights.safetensors").exists():
            raise ValueError(f"Unexpected weights.safetensors would override {weights}")
        raw = config.read_bytes()
        try:
            params = json.loads(raw)
        except ValueError as exc:
            raise ValueError(f"Invalid {config}: {exc}") from exc
        layers = {"small": 12, "large-v3-turbo": 4, "large-v3": 32}
        if not isinstance(params, dict) or params.get("n_text_layer") != layers[name]:
            raise ValueError(f"Wrong configuration for {name}: {config}")
        with weights.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != expected:
            raise ValueError(f"Unexpected {weights}. Check the revision in README.md.")
        identities[name] = {"repository": f"mlx-community/{folder}", "weights_sha256": digest,
                            "config_sha256": hashlib.sha256(raw).hexdigest()}
    return identities
