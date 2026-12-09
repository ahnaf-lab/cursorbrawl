"""The ``cursorbrawl`` command-line entry point.

Currently implements a single subcommand, ``replay``, which loads a match
previously written by :mod:`cursorbrawl.recorder` and deterministically
re-renders it tick by tick. Before rendering anything, the recorded
requests are fed back through a brand-new :class:`~cursorbrawl.arbiter.
ArbitrationEngine` via :func:`~cursorbrawl.recorder.replay_match`; a match
file that has been hand-edited or corrupted fails that check and is
rejected rather than silently rendered.

By default the match plays as an animated curses rope, exactly like
:mod:`cursorbrawl.tui` but driven from the loaded file instead of a
hardcoded sequence. ``--text`` renders the same tick history as plain-text
frames instead, for output that is not a real terminal (pipes, logs,
scripting) or for environments without curses support.
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from .recorder import load_match, replay_match
from .rope_renderer import play_history, render_history


def _replay(args: argparse.Namespace) -> int:
    try:
        record = load_match(args.path)
    except (OSError, ValueError) as exc:
        print(f"cursorbrawl: cannot load {args.path}: {exc}", file=sys.stderr)
        return 1

    try:
        replay_match(record)
    except ValueError as exc:
        print(f"cursorbrawl: refusing to replay {args.path}: {exc}", file=sys.stderr)
        return 1

    if not record.history:
        print("match has no recorded ticks")
        return 0

    if args.text:
        for frame in render_history(record.history, record.rope_length):
            for line in frame:
                print(line)
            print()
    else:
        play_history(record.history, record.rope_length, delay_seconds=args.delay)

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cursorbrawl", description="cursorbrawl command-line tools"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    replay_parser = subparsers.add_parser(
        "replay",
        help="deterministically re-render a finished, recorded match",
        description=(
            "Load a match JSON file written by the recorder, verify that "
            "replaying its requests through a fresh engine reproduces the "
            "exact recorded outcomes, then render the tick history."
        ),
    )
    replay_parser.add_argument(
        "path", help="match JSON file previously written by the recorder"
    )
    replay_parser.add_argument(
        "--text",
        action="store_true",
        help="print plain-text frames instead of animating with curses",
    )
    replay_parser.add_argument(
        "--delay",
        type=float,
        default=0.2,
        help="seconds to pause between frames in curses mode (default: 0.2)",
    )
    replay_parser.set_defaults(func=_replay)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
