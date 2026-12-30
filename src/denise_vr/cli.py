import argparse
from pathlib import Path
import sys

from .config import read_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="denise-vr")
    commands = parser.add_subparsers(required=True)
    transcribe = commands.add_parser("transcribe", help="Print local microphone transcripts")
    transcribe.add_argument("--config", type=Path, help="Optional TOML settings file")
    args = parser.parse_args(argv)
    try:
        settings = read_settings(args.config)
        from .session import listen

        listen(settings)
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"denise-vr: {exc}", file=sys.stderr)
        return 1
    return 0
