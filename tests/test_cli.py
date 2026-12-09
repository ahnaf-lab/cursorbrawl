import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from cursorbrawl.arbiter import Player
from cursorbrawl.cli import main
from cursorbrawl.recorder import MatchRecorder, save_match

SEQUENCE = [
    {Player.A},
    {Player.A, Player.B},
    {Player.B},
    {Player.A, Player.B},
    {Player.A, Player.B},
]


def _write_match(path, rope_length: int = 5):
    recorder = MatchRecorder(rope_length=rope_length)
    for requests in SEQUENCE:
        if recorder.engine.winner is not None:
            break
        recorder.submit_tick(requests)
    record = recorder.to_record()
    save_match(path, record)
    return record


class ReplayTextModeTest(unittest.TestCase):
    def test_replay_prints_one_frame_per_recorded_tick(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "match.json"
            record = _write_match(path)

            out = io.StringIO()
            with redirect_stdout(out):
                exit_code = main(["replay", str(path), "--text"])

            self.assertEqual(exit_code, 0)
            output = out.getvalue()
            for result in record.history:
                self.assertIn(f"tick {result.tick:3d}", output)

    def test_replay_output_reports_the_recorded_winner(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "match.json"
            record = _write_match(path, rope_length=2)
            self.assertIsNotNone(record.winner)

            out = io.StringIO()
            with redirect_stdout(out):
                main(["replay", str(path), "--text"])

            self.assertIn(f"winner={record.winner.value}", out.getvalue())

    def test_replay_is_deterministic_across_runs(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "match.json"
            _write_match(path)

            first = io.StringIO()
            with redirect_stdout(first):
                main(["replay", str(path), "--text"])
            second = io.StringIO()
            with redirect_stdout(second):
                main(["replay", str(path), "--text"])

            self.assertEqual(first.getvalue(), second.getvalue())


class ReplayErrorHandlingTest(unittest.TestCase):
    def test_missing_file_returns_nonzero_without_raising(self):
        exit_code = main(["replay", "/no/such/match.json", "--text"])
        self.assertEqual(exit_code, 1)

    def test_tampered_match_file_is_rejected(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "match.json"
            _write_match(path)
            data = json.loads(path.read_text())
            first_tick = data["ticks"][0]
            first_tick["winner"] = "B" if first_tick["winner"] == "A" else "A"
            path.write_text(json.dumps(data))

            out = io.StringIO()
            with redirect_stdout(out):
                exit_code = main(["replay", str(path), "--text"])

            self.assertEqual(exit_code, 1)
            self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
