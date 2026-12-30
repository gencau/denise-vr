"""Only explicit remote subcommands can request a microphone."""

import sys


def add_acoustic(commands):
    group = commands.add_parser("acoustic", help="Evaluate Denise's microphone on the Studio")
    actions = group.add_subparsers(dest="action", required=True)
    check = actions.add_parser("check", help="Measure five seconds of audio without saving")
    check.set_defaults(handler=diagnose)
    listen = actions.add_parser("listen", help="Print live bilingual Turbo transcripts")
    listen.set_defaults(handler=listen_live)
    record = actions.add_parser("record", help="Collect private noise and speech takes")
    record.add_argument("session")
    for remote in (check, listen, record):
        remote.add_argument("--target", required=True, help="Trusted SSH host alias or user@host")
        remote.add_argument("--shared", action="store_true",
                            help="Require the authenticated OpenSSH session from ACOUSTICS.md")
    record.add_argument("--speaker", required=True, help="Pseudonym")
    record.add_argument("--motion", required=True, choices=("stationary", "walking"),
                        help="Label only. The owner controls movement separately.")
    record.add_argument("--background", required=True, help="Room or background label")
    record.add_argument("--distance", type=float, help="Distance in metres, omit if unknown")
    record.set_defaults(handler=record_takes)
    mark = actions.add_parser("mark", help="Mark speech boundaries offline in seconds")
    mark.add_argument("session")
    mark.add_argument("--prompt", help="Review only one prompt ID")
    mark.set_defaults(handler=mark_takes)
    replay = actions.add_parser("replay", help="Compare marked and detected speech offline")
    replay.add_argument("session")
    replay.set_defaults(handler=replay_takes)


def replay_takes(args):
    from .replay import replay
    replay(args.session)


def record_takes(args):
    from .recorder import record
    record(args)


def mark_takes(args):
    from .recorder import mark
    mark(args.session, args.prompt)


def listen_live(args):
    from .live import turbo, receive
    from .stream import destination

    destination(args.target)
    decode, _ = turbo()
    receive(args.target, decode, shared=args.shared)


def diagnose(args):
    from .stream import frames
    from .signal import levels
    import numpy as np

    times, blocks = zip(*frames(args.target, 5, shared=args.shared))
    info = levels(np.concatenate(blocks), times)
    if info["silent"]:
        raise RuntimeError("Digital silence for 5 s at 48 kHz mono PCM16. Check microphone routing.")
    print("48 kHz mono PCM16 | {seconds:.2f} s | RMS {rms_dbfs} dBFS | peak {peak_dbfs} dBFS | "
          "full-scale samples {clipped} | arrival gaps over 100 ms {gaps}".format(**info))
    if info["clipped"] or info["gaps"]:
        print("Check clipping or uneven audio delivery before recording.", file=sys.stderr)
