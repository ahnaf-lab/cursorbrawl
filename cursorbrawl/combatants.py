"""Toy reference combatants that decide, tick by tick, whether to request
the shared cursor, plus a runner that drives two of them against a fresh
:class:`~cursorbrawl.arbiter.ArbitrationEngine`.

A combatant only ever sees the previous tick's :class:`TickResult` (the same
information the arbitration protocol already hands back to real callers) and
which :class:`Player` it is playing as; it has no access to the other side's
internal state. That keeps every strategy here playable later against a real
external process, not just against another in-process object.

Two toy strategies are provided to demonstrate contention live:

- ``NaiveGreedyCombatant`` requests the cursor on every tick, win or lose.
- ``BackoffJitterCombatant`` requests on most ticks but, after losing a
  contested tick, skips a randomized number of ticks before trying again,
  so repeated losses against an aggressive opponent do not all turn into
  wasted contested ticks.

Both are deterministic for a fixed random seed, so a full match between two
combatants replays identically given the same seeds and the same arbitration
engine, exactly like the engine itself.
"""

from __future__ import annotations

import random
from typing import Dict, Optional

from .arbiter import ArbitrationEngine, Player, TickResult

DEFAULT_ROPE_LENGTH = 10
DEFAULT_MAX_TICKS = 500


class Combatant:
    """Base class for a tick-by-tick cursor-claim strategy.

    Subclasses implement :meth:`wants_cursor`, called once per tick with the
    outcome of the *previous* tick (``None`` before the first tick) and which
    player the combatant is playing as this match. Returning ``True`` means
    "submit a claim request this tick."
    """

    name = "combatant"

    def wants_cursor(
        self, tick: int, player: Player, previous_result: Optional[TickResult]
    ) -> bool:
        raise NotImplementedError


class NaiveGreedyCombatant(Combatant):
    """Requests the cursor on every tick, regardless of past outcomes."""

    name = "naive-greedy"

    def wants_cursor(
        self, tick: int, player: Player, previous_result: Optional[TickResult]
    ) -> bool:
        return True


class BackoffJitterCombatant(Combatant):
    """Backs off for a randomized number of ticks after losing a contest.

    Each time this combatant loses a contested tick, its backoff window
    grows (up to ``max_backoff``) and it picks a random cooldown length
    inside that window before requesting again. Winning resets the backoff
    window back to its minimum. The randomness is seeded, so the sequence of
    backoff lengths -- and therefore the whole match -- is reproducible.
    """

    name = "backoff-jitter"

    def __init__(self, seed: int = 0, max_backoff: int = 4):
        if max_backoff < 1:
            raise ValueError("max_backoff must be at least 1")
        self._rng = random.Random(seed)
        self._max_backoff = max_backoff
        self._consecutive_losses = 0
        self._cooldown_remaining = 0

    def wants_cursor(
        self, tick: int, player: Player, previous_result: Optional[TickResult]
    ) -> bool:
        if (
            previous_result is not None
            and previous_result.contested
            and player in previous_result.requested
        ):
            if previous_result.winner is player:
                self._consecutive_losses = 0
            else:
                self._consecutive_losses += 1
                ceiling = min(self._consecutive_losses, self._max_backoff)
                self._cooldown_remaining = self._rng.randint(1, ceiling)

        if self._cooldown_remaining > 0:
            self._cooldown_remaining -= 1
            return False
        return True


def run_match(
    combatants: Dict[Player, Combatant],
    rope_length: int = DEFAULT_ROPE_LENGTH,
    max_ticks: int = DEFAULT_MAX_TICKS,
) -> ArbitrationEngine:
    """Drive ``combatants`` against a fresh engine until a winner or timeout.

    ``combatants`` must map both :class:`Player` values to a
    :class:`Combatant`. Stops as soon as the engine declares a winner, or
    after ``max_ticks`` ticks if neither side has pulled the rope all the way
    -- which, since each combatant can only ever contribute at most one
    cursor-claim per tick, bounds the match length deterministically.
    Returns the engine so callers can inspect ``history`` and ``winner``.
    """
    if set(combatants) != {Player.A, Player.B}:
        raise ValueError("combatants must provide exactly one strategy per player")

    engine = ArbitrationEngine(rope_length=rope_length)
    previous_result: Optional[TickResult] = None
    for tick in range(max_ticks):
        if engine.winner is not None:
            break
        requests = {
            player
            for player, combatant in combatants.items()
            if combatant.wants_cursor(tick, player, previous_result)
        }
        previous_result = engine.submit_tick(requests)
    return engine


def main() -> None:
    """Run naive-greedy (A) against backoff-jitter (B) and print the result.

    Run with ``python3 -m cursorbrawl.combatants [--rope-length N]
    [--max-ticks N] [--seed N]``. This reads no external input and makes no
    network calls; it only drives the in-process arbitration engine.
    """
    import argparse

    parser = argparse.ArgumentParser(
        description="Demo contention between the naive-greedy and backoff-jitter sample combatants."
    )
    parser.add_argument("--rope-length", type=int, default=DEFAULT_ROPE_LENGTH)
    parser.add_argument("--max-ticks", type=int, default=DEFAULT_MAX_TICKS)
    parser.add_argument("--seed", type=int, default=0, help="seed for backoff-jitter's jitter")
    args = parser.parse_args()

    combatants = {
        Player.A: NaiveGreedyCombatant(),
        Player.B: BackoffJitterCombatant(seed=args.seed),
    }
    engine = run_match(combatants, rope_length=args.rope_length, max_ticks=args.max_ticks)

    contested = sum(1 for result in engine.history if result.contested)
    wins = {
        player: sum(1 for result in engine.history if result.winner is player)
        for player in (Player.A, Player.B)
    }
    print(f"naive-greedy (A) vs backoff-jitter (B), rope_length={args.rope_length}, seed={args.seed}")
    print(f"ticks played: {len(engine.history)} (contested: {contested})")
    print(f"ticks won: A={wins[Player.A]} B={wins[Player.B]}")
    if engine.winner is not None:
        print(f"match decided: {engine.winner.value} wins")
    else:
        print(f"no winner after {args.max_ticks} ticks")


if __name__ == "__main__":
    main()
