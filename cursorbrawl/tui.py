"""Curses tug-of-war playback of a fixed arbitration demo sequence.

Run with ``python3 -m cursorbrawl.tui``. This builds a tick history by
driving :class:`ArbitrationEngine` over the same hardcoded sequence used by
``cursorbrawl.demo``, then hands the resulting history to
:func:`cursorbrawl.rope_renderer.play_history` for animated playback. Like
the plain-text demo, this reads no external input and makes no network
calls.
"""

from __future__ import annotations

from typing import List, Tuple

from .arbiter import ArbitrationEngine, TickResult
from .demo import SAMPLE_SEQUENCE
from .rope_renderer import play_history

DEFAULT_ROPE_LENGTH = 5


def build_history(rope_length: int = DEFAULT_ROPE_LENGTH) -> Tuple[List[TickResult], int]:
    """Replay the sample sequence through a fresh engine and return its history."""
    engine = ArbitrationEngine(rope_length=rope_length)
    for requests in SAMPLE_SEQUENCE:
        if engine.winner is not None:
            break
        engine.submit_tick(requests)
    return engine.history, rope_length


def main() -> None:
    history, rope_length = build_history()
    play_history(history, rope_length)


if __name__ == "__main__":
    main()
