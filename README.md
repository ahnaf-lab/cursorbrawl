# cursorbrawl

A terminal TUI where two local CLI processes, or two AI agents, issue
lock-step requests for exclusive write access to one shared cursor, and
every contested tick is resolved and rendered live as a tug-of-war rope
animation. A built-in local HTTP server mirrors the same match state so
spectators can watch the fight unfold in a browser.

This milestone adds the arbitration engine (the deterministic lock-step
protocol that turns a tick's set of competing claim requests into a single
winner and an updated rope position), a curses-based rope renderer that
turns a finished tick history into an animated tug-of-war in the terminal,
a match recorder that serializes a full match -- every tick's requests and
outcome -- to a JSON file that can be reloaded and replayed later, a
local, read-only HTTP spectator server that renders the same match state
as static HTML with an inline SVG rope track, for both live mirroring and
file-based replay, two toy reference combatants -- `naive-greedy` and
`backoff-jitter` -- that demonstrate real contention by driving the engine
themselves, and a `cursorbrawl replay` command that deterministically
re-renders a finished, recorded match from its JSON file. Real CLI/agent
process wiring is not built yet.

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

Record the bundled demo sequence to a JSON file and replay it back,
verifying that replaying the recorded requests through a fresh engine
reproduces the exact same outcomes:

```
python3 -m cursorbrawl.recorder match.json
```

Or record and replay a match directly:

```python
from cursorbrawl import MatchRecorder, load_match, replay_match, save_match, Player

recorder = MatchRecorder(rope_length=5)
recorder.submit_tick({Player.A, Player.B})
save_match("match.json", recorder.to_record())

record = load_match("match.json")  # requests plus outcomes, one entry per tick
engine = replay_match(record)      # re-runs the requests, raises ValueError on mismatch
```

A `MatchRecord` is plain JSON: a schema version, the rope length, the final
winner (or `null` if undecided), and one entry per tick with that tick's
requesting players and the outcome the engine assigned. `replay_match` is
what makes the file "replayable" rather than just a log: it feeds the
recorded requests back through a brand-new `ArbitrationEngine` and checks,
tick by tick, that the deterministic engine reproduces exactly what was
recorded, which also means a hand-edited or corrupted match file is
detected rather than silently accepted.

Deterministically replay a finished, recorded match from its JSON file.
Before rendering anything, this re-runs the recorded requests through a
fresh `ArbitrationEngine` (the same check `replay_match` does) and refuses
to render a file whose outcomes don't match what the deterministic engine
actually produces:

```
cursorbrawl replay match.json
```

By default this animates the match as a curses rope, like `cursorbrawl.tui`
but driven from the file instead of a hardcoded sequence (requires a real
terminal). Pass `--text` to print plain-text frames instead, for pipes,
logs, or scripting, and `--delay SECONDS` to change the pace of the curses
animation (default `0.2`):

```
cursorbrawl replay match.json --text
```

`cursorbrawl replay ...` is installed as a console script by `pyproject.toml`;
the same command also works as `python3 -m cursorbrawl replay match.json`
without installing the package.

Serve a recorded match for spectators over local HTTP, as static HTML
pages with an inline SVG rope track:

```
python3 -m cursorbrawl.server match.json
```

This binds to `127.0.0.1:8765` by default (override with `--host`/`--port`)
and serves three read-only routes: `/` (the latest tick), `/tick/<n>`
(replay a specific tick, with prev/next links), and `/match.json` (the raw
record as JSON). The server never makes outbound network calls of its own
-- it only answers requests made against itself, and every response is
computed fresh from whatever `MatchRecord` it was given.

The same server can mirror a match *live* instead of replaying a finished
one, by pointing it at a recorder's `to_record` method, which is called
again on every request:

```python
from cursorbrawl import MatchRecorder, Player, SpectatorServer

recorder = MatchRecorder(rope_length=5)
server = SpectatorServer(recorder.to_record, port=0)  # port=0 picks a free port
server.start()  # serves on a background thread
print(server.url)

recorder.submit_tick({Player.A, Player.B})  # spectators watching `/` see this tick next
server.stop()
```

Watch two toy reference combatants fight over the cursor: `naive-greedy`
requests the cursor on every single tick no matter what, while
`backoff-jitter` requests normally but, after losing a contested tick,
backs off for a randomized (seeded, so reproducible) number of ticks before
trying again instead of immediately re-contesting:

```
python3 -m cursorbrawl.combatants --rope-length 8 --seed 3
```

This prints how many ticks were played, how many were contested, how many
each side won, and the eventual winner. Or drive a match between them (or
any two objects implementing `wants_cursor`) directly:

```python
from cursorbrawl import BackoffJitterCombatant, NaiveGreedyCombatant, Player, run_match

engine = run_match(
    {Player.A: NaiveGreedyCombatant(), Player.B: BackoffJitterCombatant(seed=3)},
    rope_length=8,
)
print(engine.winner)
```

`run_match` drives both combatants' `wants_cursor(tick, player,
previous_result)` against a fresh `ArbitrationEngine`, one tick at a time,
until a winner is decided or a tick budget runs out; the resulting
`engine.history` can be fed straight into the rope renderer, the match
recorder, or the spectator server exactly like a hand-built sequence.

Run the test suite with:

```
python3 -m unittest discover
```

## Status

This project is built autonomously, milestone by milestone, with each
change gated on a passing test suite before it is kept.
