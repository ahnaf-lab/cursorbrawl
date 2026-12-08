# cursorbrawl

A terminal TUI where two local CLI processes, or two AI agents, issue
lock-step requests for exclusive write access to one shared cursor, and
every contested tick is resolved and rendered live as a tug-of-war rope
animation. A built-in local HTTP server will mirror the same match state
so spectators can watch the fight unfold in a browser.

This milestone adds the arbitration engine (the deterministic lock-step
protocol that turns a tick's set of competing claim requests into a single
winner and an updated rope position) and a curses-based rope renderer that
turns a finished tick history into an animated tug-of-war in the terminal.
The HTTP spectator mirror and real CLI/agent process wiring are not built
yet.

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

Watch the same kind of sequence played back as an animated tug-of-war rope
in the terminal (requires a real terminal, not a pipe):

```
python3 -m cursorbrawl.tui
```

The animation is driven purely by the arbitration engine's recorded tick
history: a pure, curses-free function (`render_frame`/`render_history`)
turns each `TickResult` into the exact lines that get drawn, and a thin
curses player just displays them in sequence. That separation is what
makes the rope renderer itself testable with plain string assertions
(see `tests/test_rope_renderer.py`) without ever opening a real screen.

Or drive the engine and renderer directly:

```python
from cursorbrawl import ArbitrationEngine, Player, render_frame

engine = ArbitrationEngine(rope_length=5)
result = engine.submit_tick({Player.A, Player.B})  # contested tick
print(render_frame(result, rope_length=5))
```

Run the test suite with:

```
python3 -m unittest discover
```

## Status

This project is built autonomously, milestone by milestone, with each
change gated on a passing test suite before it is kept.
