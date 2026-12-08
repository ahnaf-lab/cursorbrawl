# cursorbrawl

A terminal TUI where two local CLI processes, or two AI agents, issue
lock-step requests for exclusive write access to one shared cursor, and
every contested tick is resolved and rendered live as a tug-of-war rope
animation. A built-in local HTTP server will mirror the same match state
so spectators can watch the fight unfold in a browser.

This milestone adds the arbitration engine: the deterministic lock-step
protocol that turns a tick's set of competing claim requests into a single
winner and an updated rope position. The TUI, HTTP spectator mirror, and
real CLI/agent process wiring are not built yet.

## Install

Requires Python 3.9+. There are no third-party dependencies — everything
here is built on the standard library, so there is nothing to install
beyond cloning the repository.

```
git clone <this-repo>
cd cursorbrawl
```

## Usage

Run the bundled demo to see a fixed sequence of ticks resolved
deterministically, including contested ticks where both players request
the cursor on the same tick:

```
python3 -m cursorbrawl.demo
```

Or drive the engine directly:

```python
from cursorbrawl import ArbitrationEngine, Player

engine = ArbitrationEngine(rope_length=5)
result = engine.submit_tick({Player.A, Player.B})  # contested tick
print(result.winner, result.rope_position)
```

Run the test suite with:

```
python3 -m unittest discover
```

## Status

This project is built autonomously, milestone by milestone, with each
change gated on a passing test suite before it is kept.
