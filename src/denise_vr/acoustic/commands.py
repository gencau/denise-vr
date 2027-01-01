"""Only explicit remote subcommands can request a microphone."""

import argparse
import sys

from . import BUFFER_PROFILES, THRESHOLD


def rms_threshold(value):
    threshold = float(value)
    if not 0 < threshold <= 1:
        raise argparse.ArgumentTypeError("Use a linear RMS threshold greater than 0 and at most 1")
    return threshold


def add_acoustic(commands):
    group = commands.add_parser("acoustic", help="Evaluate Denise's microphone on the Studio")
    actions = group.add_subparsers(dest="action", required=True)
    check = actions.add_parser("check", help="Measure five seconds of audio without saving")
    check.add_argument("--timing", action="store_true",
                       help="Print arrival offsets and batch sizes for completed 20 ms blocks")
    check.set_defaults(handler=diagnose)
    listen = actions.add_parser("listen", help="Print live Turbo transcripts")
    listen.add_argument("--language", choices=("auto", "en"), default="auto",
                        help="Automatic language selection (default) or English decoding")
    listen.add_argument("--output", choices=("text", "jsonl"), default="text",
                        help="Plain text (default) or version 1 JSON Lines events")
    listen.set_defaults(handler=listen_live)
    record = actions.add_parser("record", help="Collect private noise and speech takes")
    record.add_argument("session")
    for remote in (check, listen, record):
        remote.add_argument("--target", required=True, help="Trusted SSH host alias or user@host")
        remote.add_argument("--shared", action="store_true",
                            help="Require the authenticated OpenSSH session from ACOUSTICS.md")
        remote.add_argument("--detector", choices=("rms", "silero"), default="rms",
                            help="Speech detector (default rms)")
        remote.add_argument("--threshold", type=rms_threshold,
                            help=f"Linear threshold for RMS only (default {THRESHOLD})")
        remote.add_argument("--buffer-profile", choices=BUFFER_PROFILES, default="default",
                            help="ALSA defaults or short (20 ms period, 80 ms buffer)")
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
    replay.add_argument("--detector", choices=("rms", "silero"),
                        help="Offline detector (default uses the capture detector)")
    replay.add_argument("--threshold", type=rms_threshold,
                        help="RMS only (default uses recorded threshold or 0.0005)")
    replay.set_defaults(handler=replay_takes)
    profile = actions.add_parser("noise-profile", help="Compare accepted noise recordings offline")
    profile.add_argument("--source", action="append", nargs=2, required=True,
                         metavar=("LABEL", "SESSION"),
                         help="Repeat with stationary, slow, fast or unknown and a session name")
    profile.add_argument("--interval", action="append", nargs=4, default=[],
                         metavar=("SESSION", "TAKE", "START", "END"),
                         help="One optional range in seconds per noise take (default whole take)")
    profile.set_defaults(handler=profile_noise)


def profile_noise(args):
    from .noise import display, profile
    path, report = profile(args.source, args.interval)
    display(report)
    print(f"Private report in the first session alphabetically | {path.name}")


def replay_takes(args):
    from .replay import replay
    replay(args.session, args.threshold, args.detector)


def record_takes(args):
    from .recorder import record
    record(args)


def mark_takes(args):
    from .recorder import mark
    mark(args.session, args.prompt)


def listen_live(args):
    from .detectors import prepare_detector
    from .live import turbo, receive
    from .stream import destination

    destination(args.target)
    detector = prepare_detector(args.detector, args.threshold)
    decode, _ = turbo(language=args.language)
    receive(args.target, decode, shared=args.shared, detector=detector,
            buffer_profile=args.buffer_profile, language=args.language, output=args.output)


def diagnose(args):
    from .detectors import prepare_detector
    from .stream import frames
    from .signal import check_detector, levels, print_arrivals
    import numpy as np

    detector = prepare_detector(args.detector, args.threshold)
    times, blocks = zip(*frames(args.target, 5, shared=args.shared, buffer_profile=args.buffer_profile))
    info = levels(np.concatenate(blocks), times)
    print(f"Requested buffer profile {args.buffer_profile} | "
          f"max block arrival gap {info['max_gap_ms']:.1f} ms")
    if info["gaps"]:
        print("Gaps over 100 ms | median {median_long_gap_ms:.1f} ms".format(**info))
    if args.timing:
        print_arrivals(times)
    if info["silent"]:
        raise RuntimeError("Digital silence for 5 s at 48 kHz mono PCM16. Check microphone routing.")
    print("48 kHz mono PCM16 | {seconds:.2f} s | RMS {rms_dbfs} dBFS | peak {peak_dbfs} dBFS | "
          "full-scale samples {clipped} | arrival gaps over 100 ms {gaps}".format(**info))
    check_detector(blocks, detector)
    if info["clipped"] or info["gaps"]:
        print("Check clipping or uneven audio delivery before recording.", file=sys.stderr)
