"""Match recording and JSON replay for the arbitration engine.

A match is the full sequence of :class:`~cursorbrawl.arbiter.TickResult`
objects an :class:`~cursorbrawl.arbiter.ArbitrationEngine` produces: for
every tick, which players requested the cursor and what the engine decided
(winner, contested flag, resulting rope position). ``MatchRecord`` captures
exactly that -- requests plus outcomes -- in a form that serializes to JSON
and back without loss, so a finished match can be saved to a file and
replayed later, including by someone who was not watching live.

Replay is also how a saved match is checked for integrity: feeding its
recorded requests back through a brand-new engine must reproduce the exact
same per-tick outcomes, because the engine is deterministic. If it doesn't,
the file was edited or corrupted and :func:`replay_match` says so.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .arbiter import ArbitrationEngine, Player, TickResult

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class MatchRecord:
    """A complete, serializable record of one match."""

    rope_length: int
    history: List[TickResult]
    winner: Optional[Player]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "rope_length": self.rope_length,
            "winner": self.winner.value if self.winner is not None else None,
            "ticks": [_tick_result_to_dict(result) for result in self.history],
        }

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MatchRecord":
        if data.get("schema_version") != SCHEMA_VERSION:
            raise ValueError(
                f"unsupported match schema_version: {data.get('schema_version')!r}"
            )
        winner_value = data["winner"]
        return cls(
            rope_length=data["rope_length"],
            history=[_tick_result_from_dict(tick) for tick in data["ticks"]],
            winner=Player(winner_value) if winner_value is not None else None,
        )

    @classmethod
    def from_json(cls, text: str) -> "MatchRecord":
        return cls.from_dict(json.loads(text))


def _tick_result_to_dict(result: TickResult) -> Dict[str, Any]:
    return {
        "tick": result.tick,
        "requested": sorted(player.value for player in result.requested),
        "winner": result.winner.value if result.winner is not None else None,
        "contested": result.contested,
        "rope_position": result.rope_position,
    }


def _tick_result_from_dict(data: Dict[str, Any]) -> TickResult:
    winner_value = data["winner"]
    return TickResult(
        tick=data["tick"],
        requested=frozenset(Player(value) for value in data["requested"]),
        winner=Player(winner_value) if winner_value is not None else None,
        contested=data["contested"],
        rope_position=data["rope_position"],
    )


class MatchRecorder:
    """Wraps an :class:`ArbitrationEngine`, producing a ``MatchRecord`` of it.

    Drive a match through :meth:`submit_tick` exactly as you would drive the
    engine directly, then call :meth:`to_record` (or :meth:`save`) once the
    match is finished, or at any point, to capture everything that has
    happened so far.
    """

    def __init__(self, rope_length: int = 10):
        self.engine = ArbitrationEngine(rope_length=rope_length)

    def submit_tick(self, requests) -> TickResult:
        return self.engine.submit_tick(requests)

    def to_record(self) -> MatchRecord:
        return MatchRecord(
            rope_length=self.engine.rope_length,
            history=list(self.engine.history),
            winner=self.engine.winner,
        )

    def save(self, path) -> None:
        save_match(path, self.to_record())


def save_match(path, record: MatchRecord) -> None:
    """Write a match record to ``path`` as JSON."""
    Path(path).write_text(record.to_json())


def load_match(path) -> MatchRecord:
    """Read a match record previously written by :func:`save_match`."""
    return MatchRecord.from_json(Path(path).read_text())


def replay_match(record: MatchRecord) -> ArbitrationEngine:
    """Re-run a recorded match's requests through a fresh engine.

    Returns the resulting engine. Raises ``ValueError`` if any replayed tick
    disagrees with what was recorded, which would mean the record does not
    describe a run of the deterministic arbitration protocol (for example,
    because the file was hand-edited).
    """
    engine = ArbitrationEngine(rope_length=record.rope_length)
    for recorded in record.history:
        replayed = engine.submit_tick(set(recorded.requested))
        if replayed != recorded:
            raise ValueError(
                f"replay diverged at tick {recorded.tick}: "
                f"recorded {recorded!r} but replay produced {replayed!r}"
            )
    if engine.winner != record.winner:
        raise ValueError(
            f"replay diverged on final winner: "
            f"recorded {record.winner!r} but replay produced {engine.winner!r}"
        )
    return engine


def main() -> None:
    """Record the bundled demo sequence to a JSON file, then replay it back.

    Run with ``python3 -m cursorbrawl.recorder [path]``; ``path`` defaults to
    ``match.json`` in the current directory. This writes no files other than
    the one explicitly named and makes no network calls.
    """
    from .demo import SAMPLE_SEQUENCE

    path = sys.argv[1] if len(sys.argv) > 1 else "match.json"

    recorder = MatchRecorder(rope_length=5)
    for requests in SAMPLE_SEQUENCE:
        if recorder.engine.winner is not None:
            break
        recorder.submit_tick(requests)
    record = recorder.to_record()
    save_match(path, record)
    print(f"recorded {len(record.history)} ticks to {path}")

    loaded = load_match(path)
    replay_match(loaded)
    print("replay verified: recorded outcomes reproduce exactly")


if __name__ == "__main__":
    main()
