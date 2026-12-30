"""One-time model extraction. Do not install the upstream Python wrapper or PyTorch."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from denise_vr.acoustic.silero import MODEL, SHA256, Model, verified


def main():
    if not MODEL.exists():
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as folder:
            subprocess.run(["uv", "pip", "install", "--only-binary", ":all:", "--no-deps",
                            "--target", folder, "silero-vad==6.3"], check=True)
            payload = verified(Path(folder) / "silero_vad/data/silero_vad.onnx")
            with MODEL.open("xb") as out:
                out.write(payload)
    model = Model()
    print(f"Verified {MODEL} (SHA-256 {SHA256}) with ONNX Runtime {model.version}")


if __name__ == "__main__":
    main()
