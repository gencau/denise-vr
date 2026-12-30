import argparse
from pathlib import Path
import sys

from .config import read_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="denise-vr")
    commands = parser.add_subparsers(dest="command", required=True)
    transcribe = commands.add_parser("transcribe", help="Print local microphone transcripts")
    transcribe.add_argument("--config", type=Path, help="Optional TOML settings file")
    benchmark = commands.add_parser("benchmark", help="Compare local Whisper models")
    actions = benchmark.add_subparsers(dest="action", required=True)
    record = actions.add_parser("record", help="Collect private reference clips")
    record.add_argument("session", help="New or incomplete session name")
    record.add_argument("--config", type=Path, help="TOML device and threshold settings")
    run = actions.add_parser("run", help="Compare all three checkpoints offline")
    run.add_argument("session", help="Completed recording session name")
    repeat = actions.add_parser("repeat", help="Measure offline repeatability across five seeds")
    repeat.add_argument("session", help="Completed recording session name")
    from .acoustic.commands import add_acoustic
    add_acoustic(commands)
    args = parser.parse_args(argv)
    try:
        if args.command == "acoustic":
            args.handler(args)
        elif args.command == "transcribe":
            from .session import listen

            listen(read_settings(args.config))
        elif args.action == "record":
            from .benchmark.recorder import record_session

            record_session(args.session, read_settings(args.config))
        elif args.action == "repeat":
            from .benchmark.runner import repeat_session

            repeat_session(args.session)
        else:
            from .benchmark.runner import run_session

            run_session(args.session)
    except EOFError:
        print("Input closed. No pending take saved.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"denise-vr: {exc}", file=sys.stderr)
        return 1
    return 0
