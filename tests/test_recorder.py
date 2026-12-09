import json
import tempfile
import unittest
from pathlib import Path

from cursorbrawl.arbiter import ArbitrationEngine, Player
from cursorbrawl.recorder import (
    MatchRecord,
    MatchRecorder,
    load_match,
    replay_match,
    save_match,
)

SEQUENCE = [
    {Player.A},
    {Player.A, Player.B},
    {Player.B},
    {Player.A, Player.B},
    set(),
    {Player.A, Player.B},
]


def _recorded_match(rope_length: int = 10) -> MatchRecord:
    recorder = MatchRecorder(rope_length=rope_length)
    for requests in SEQUENCE:
        if recorder.engine.winner is not None:
            break
        recorder.submit_tick(requests)
    return recorder.to_record()


class RoundTripTest(unittest.TestCase):
    def test_json_round_trip_preserves_history(self):
        record = _recorded_match()
        restored = MatchRecord.from_json(record.to_json())
        self.assertEqual(restored.history, record.history)
        self.assertEqual(restored.rope_length, record.rope_length)
        self.assertEqual(restored.winner, record.winner)

    def test_to_dict_captures_requests_and_outcomes(self):
        record = _recorded_match()
        data = record.to_dict()
        first_tick = data["ticks"][0]
        self.assertEqual(first_tick["requested"], ["A"])
        self.assertEqual(first_tick["winner"], "A")
        self.assertIn("contested", first_tick)
        self.assertIn("rope_position", first_tick)

    def test_rejects_unknown_schema_version(self):
        record = _recorded_match()
        data = record.to_dict()
        data["schema_version"] = 999
        with self.assertRaises(ValueError):
            MatchRecord.from_dict(data)


class FileRoundTripTest(unittest.TestCase):
    def test_save_and_load_from_file(self):
        record = _recorded_match()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "match.json"
            save_match(path, record)
            self.assertTrue(path.exists())
            loaded = load_match(path)
        self.assertEqual(loaded.history, record.history)

    def test_saved_file_is_valid_json(self):
        record = _recorded_match()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "match.json"
            save_match(path, record)
            with open(path) as handle:
                data = json.load(handle)
        self.assertEqual(data["rope_length"], record.rope_length)
        self.assertEqual(len(data["ticks"]), len(record.history))


class ReplayTest(unittest.TestCase):
    def test_replay_reproduces_identical_engine_state(self):
        record = _recorded_match()
        replayed_engine = replay_match(record)
        self.assertEqual(replayed_engine.history, record.history)
        self.assertEqual(replayed_engine.winner, record.winner)

    def test_replay_detects_tampered_outcome(self):
        record = _recorded_match()
        tampered_tick = record.history[0]
        forged_winner = Player.B if tampered_tick.winner is Player.A else Player.A
        forged_tick = tampered_tick.__class__(
            tick=tampered_tick.tick,
            requested=tampered_tick.requested,
            winner=forged_winner,
            contested=tampered_tick.contested,
            rope_position=tampered_tick.rope_position,
        )
        tampered_history = [forged_tick] + list(record.history[1:])
        tampered_record = MatchRecord(
            rope_length=record.rope_length,
            history=tampered_history,
            winner=record.winner,
        )
        with self.assertRaises(ValueError):
            replay_match(tampered_record)

    def test_replay_matches_a_live_engine_run_on_the_same_sequence(self):
        engine = ArbitrationEngine(rope_length=10)
        for requests in SEQUENCE:
            if engine.winner is not None:
                break
            engine.submit_tick(requests)

        record = _recorded_match()
        replayed_engine = replay_match(record)
        self.assertEqual(replayed_engine.history, engine.history)


if __name__ == "__main__":
    unittest.main()
