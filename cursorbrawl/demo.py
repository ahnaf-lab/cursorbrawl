"""Command-line demo of the arbitration engine on a fixed request sequence.

Run with ``python3 -m cursorbrawl.demo``. This does not read any external
input or make any network calls; it replays a hardcoded sequence of ticks
so the deterministic resolution and rope movement can be inspected.
"""

from .arbiter import ArbitrationEngine, Player

# A hardcoded sequence of per-tick claim requests, mixing uncontested ticks
# (one player requests) with contested ticks (both request at once).
SAMPLE_SEQUENCE = [
    {Player.A},
    {Player.A, Player.B},
    {Player.B},
    {Player.A, Player.B},
    {Player.A, Player.B},
    set(),
    {Player.A},
    {Player.A, Player.B},
]


def render_rope(position: int, rope_length: int) -> str:
    span = rope_length * 2 + 1
    track = ["-"] * span
    track[rope_length + position] = "#"
    return "B[" + "".join(track) + "]A"


def main() -> None:
    engine = ArbitrationEngine(rope_length=5)
    for requests in SAMPLE_SEQUENCE:
        if engine.winner is not None:
            break
        result = engine.submit_tick(requests)
        names = ",".join(sorted(p.value for p in result.requested)) or "-"
        winner = result.winner.value if result.winner else "-"
        tag = "contested" if result.contested else "clear"
        print(
            f"tick {result.tick:2d} requested={names:3s} winner={winner} "
            f"({tag:9s}) {render_rope(result.rope_position, engine.rope_length)}"
        )
    if engine.winner is not None:
        print(f"match decided: {engine.winner.value} wins")
    else:
        print("sequence exhausted; no match winner yet")


if __name__ == "__main__":
    main()
