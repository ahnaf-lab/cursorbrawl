import unittest

from cursorbrawl.arbiter import ArbitrationEngine, Player


class UncontestedTicksTest(unittest.TestCase):
    def test_single_requester_wins_without_contest(self):
        engine = ArbitrationEngine(rope_length=10)
        result = engine.submit_tick({Player.A})
        self.assertEqual(result.winner, Player.A)
        self.assertFalse(result.contested)
        self.assertEqual(result.rope_position, 1)

    def test_empty_tick_has_no_winner_and_does_not_move_rope(self):
        engine = ArbitrationEngine(rope_length=10)
        result = engine.submit_tick(set())
        self.assertIsNone(result.winner)
        self.assertEqual(result.rope_position, 0)

    def test_b_pulls_rope_negative(self):
        engine = ArbitrationEngine(rope_length=10)
        result = engine.submit_tick({Player.B})
        self.assertEqual(result.winner, Player.B)
        self.assertEqual(result.rope_position, -1)


class ContestedTickTest(unittest.TestCase):
    def test_contested_tick_marks_contested_flag(self):
        engine = ArbitrationEngine(rope_length=10)
        result = engine.submit_tick({Player.A, Player.B})
        self.assertTrue(result.contested)
        self.assertIn(result.winner, (Player.A, Player.B))

    def test_contested_ticks_alternate_deterministically(self):
        engine = ArbitrationEngine(rope_length=10)
        winners = [engine.submit_tick({Player.A, Player.B}).winner for _ in range(4)]
        self.assertEqual(winners, [Player.A, Player.B, Player.A, Player.B])


class DeterminismTest(unittest.TestCase):
    SEQUENCE = [
        {Player.A},
        {Player.A, Player.B},
        {Player.B},
        {Player.A, Player.B},
        set(),
        {Player.A, Player.B},
    ]

    def _run(self):
        engine = ArbitrationEngine(rope_length=10)
        for requests in self.SEQUENCE:
            engine.submit_tick(requests)
        return engine

    def test_identical_sequences_produce_identical_history(self):
        first = self._run()
        second = self._run()
        self.assertEqual(first.history, second.history)
        self.assertEqual(first.rope_position, second.rope_position)


class MatchCompletionTest(unittest.TestCase):
    def test_match_ends_when_rope_reaches_length_and_blocks_further_ticks(self):
        engine = ArbitrationEngine(rope_length=2)
        engine.submit_tick({Player.A})
        engine.submit_tick({Player.A})
        self.assertEqual(engine.winner, Player.A)
        with self.assertRaises(RuntimeError):
            engine.submit_tick({Player.B})

    def test_invalid_rope_length_rejected(self):
        with self.assertRaises(ValueError):
            ArbitrationEngine(rope_length=0)


if __name__ == "__main__":
    unittest.main()
