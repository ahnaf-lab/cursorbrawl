"""Deterministic lock-step arbitration engine.

Two players (A and B) issue claim requests for exclusive write access to a
single shared cursor, one tick at a time. The engine resolves each tick into
at most one winner and tracks the result as a tug-of-war "rope" position
between the two players. The same sequence of per-tick requests always
produces the same sequence of winners and the same final rope position,
which is what makes the protocol lock-step: both sides (or a spectator
replaying the match) can compute the outcome independently and agree.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import FrozenSet, List, Optional, Set


class Player(Enum):
    A = "A"
    B = "B"


@dataclass(frozen=True)
class ClaimRequest:
    """A single player's request to own the cursor on a given tick."""

    player: Player
    tick: int


@dataclass(frozen=True)
class TickResult:
    """The outcome of resolving one tick."""

    tick: int
    requested: FrozenSet[Player]
    winner: Optional[Player]
    contested: bool
    rope_position: int


class ArbitrationEngine:
    """Resolves per-tick cursor-claim contention deterministically.

    Match state is a rope position in the inclusive range
    ``[-rope_length, rope_length]``. Each tick, whichever player is awarded
    the cursor pulls the rope one step toward their side (A pulls positive,
    B pulls negative). When both players request the same tick at once
    (a contested tick), the winner is chosen by round-robin alternation
    keyed on the number of contested ticks seen so far, rather than by
    wall-clock timing or randomness, so replaying an identical sequence of
    requests always yields an identical outcome.

    The match ends as soon as the rope reaches either end; no further
    ticks may be submitted afterward.
    """

    def __init__(self, rope_length: int = 10):
        if rope_length < 1:
            raise ValueError("rope_length must be at least 1")
        self.rope_length = rope_length
        self.rope_position = 0
        self.tick = 0
        self.contested_count = 0
        self.history: List[TickResult] = []
        self.winner: Optional[Player] = None

    def submit_tick(self, requests: Set[Player]) -> TickResult:
        """Resolve one tick given the set of players requesting the cursor.

        ``requests`` may be empty (nobody claims this tick), contain one
        player (an uncontested award), or contain both players (contested,
        resolved by deterministic round-robin).
        """
        if self.winner is not None:
            raise RuntimeError("match already decided; no more ticks accepted")

        if not requests:
            result = TickResult(self.tick, frozenset(), None, False, self.rope_position)
        elif len(requests) == 1:
            (player,) = requests
            result = self._award(player, requests, contested=False)
        else:
            ordered = sorted(requests, key=lambda p: p.value)
            chosen = ordered[self.contested_count % len(ordered)]
            self.contested_count += 1
            result = self._award(chosen, requests, contested=True)

        self.history.append(result)
        self.tick += 1
        if abs(self.rope_position) >= self.rope_length:
            self.winner = Player.A if self.rope_position > 0 else Player.B
        return result

    def _award(self, player: Player, requests: Set[Player], contested: bool) -> TickResult:
        self.rope_position += 1 if player is Player.A else -1
        return TickResult(
            tick=self.tick,
            requested=frozenset(requests),
            winner=player,
            contested=contested,
            rope_position=self.rope_position,
        )
