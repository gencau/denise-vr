from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class Settings:
    language: str = "auto"
    model: Path = Path("models/whisper-small-mlx")
    threshold: float = 0.01
    device: str | int | None = None


def read_settings(path: Path | None) -> Settings:
    if path is None:
        return Settings()
    try:
        values = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read configuration {path}: {exc}") from exc

    unknown = values.keys() - {"device", "model", "language", "threshold"}
    if unknown:
        raise ValueError(f"Unknown configuration fields: {', '.join(sorted(unknown))}")
    language = values.get("language", Settings.language)
    if language not in ("auto", "fr", "en"):
        raise ValueError("language must be auto, fr or en")
    threshold = values.get("threshold", Settings.threshold)
    if type(threshold) not in (int, float) or not 0 < threshold <= 1:
        raise ValueError("threshold must be a number greater than 0 and at most 1")
    device = values.get("device")
    if device is not None and not (
        (type(device) is int and device >= 0) or (isinstance(device, str) and device.strip())
    ):
        raise ValueError("device must be a nonnegative input index or a microphone name")
    model = Settings.model
    if "model" in values:
        name = values["model"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("model must be a local directory path")
        model = path.parent / Path(name).expanduser()
    return Settings(language, model.resolve(), threshold, device)
