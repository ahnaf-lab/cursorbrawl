"""Pure-function tug-of-war rope renderer, driven by arbitration tick history.

The frame-building logic here (``render_frame`` / ``render_history``) has no
dependency on curses or any other terminal library. That is what makes it
possible to golden-test exact frame contents: given a tick history, the
frames it produces are a pure function of that history and never touch the
screen. A thin curses-based player (``play_history``) turns those frames
into an animation; the player itself makes no decisions, it only draws
whatever ``render_frame`` already computed.
"""

from __future__ import annotations

import curses
import time
from typing import List, Sequence

from .arbiter import TickResult

ROPE_CHAR = "#"
TRACK_CHAR = "-"


def render_rope_track(rope_position: int, rope_length: int) -> str:
    """Render the rope track as a single line, e.g. ``B[--#------]A``.

    ``rope_position`` is clamped to ``[-rope_length, rope_length]`` by the
    arbitration engine itself, so it always maps onto a valid index here.
    """
    span = rope_length * 2 + 1
    track = [TRACK_CHAR] * span
    track[rope_length + rope_position] = ROPE_CHAR
    return "B[" + "".join(track) + "]A"


def render_frame(result: TickResult, rope_length: int) -> List[str]:
    """Render one tick's result into a list of display lines (a "frame").

    This is a pure function of ``result`` and ``rope_length``: it reads no
    terminal state and has no side effects, which is what lets golden-frame
    tests assert on its exact output.
    """
    requested = ",".join(sorted(p.value for p in result.requested)) or "-"
    winner = result.winner.value if result.winner else "-"
    if result.contested:
        outcome = "contested"
    elif result.winner is not None:
        outcome = "clear"
    else:
        outcome = "idle"
    return [
        f"tick {result.tick:3d}",
        render_rope_track(result.rope_position, rope_length),
        f"requested={requested} winner={winner} ({outcome})",
    ]


def render_history(history: Sequence[TickResult], rope_length: int) -> List[List[str]]:
    """Render an entire tick history into one frame per tick, in order."""
    return [render_frame(result, rope_length) for result in history]


def play_history(
    history: Sequence[TickResult],
    rope_length: int,
    delay_seconds: float = 0.2,
) -> None:
    """Animate a tick history in the terminal using curses.

    Each frame produced by :func:`render_history` is drawn in turn with a
    short pause between them, giving the tug-of-war its motion. All of the
    actual rendering decisions were already made by ``render_history``; this
    function's only job is to put those pre-computed lines on the screen.
    """
    frames = render_history(history, rope_length)
    curses.wrapper(_play_frames, frames, delay_seconds)


def _play_frames(stdscr, frames: List[List[str]], delay_seconds: float) -> None:
    curses.curs_set(0)
    for frame in frames:
        stdscr.erase()
        for row, line in enumerate(frame):
            stdscr.addstr(row, 0, line)
        stdscr.refresh()
        time.sleep(delay_seconds)
