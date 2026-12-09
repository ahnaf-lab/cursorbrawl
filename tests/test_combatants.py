import unittest

from cursorbrawl.arbiter import Player
from cursorbrawl.combatants import BackoffJitterCombatant, NaiveGreedyCombatant, run_match


class NaiveGreedyCombatantTest(unittest.TestCase):
    def test_always_wants_the_cursor(self):
        combatant = NaiveGreedyCombatant()
        self.assertTrue(combatant.wants_cursor(0, Player.A, None))
        self.assertTrue(combatant.wants_cursor(1, Player.A, None))
        self.assertTrue(combatant.wants_cursor(2, Player.B, None))


class BackoffJitterCombatantTest(unittest.TestCase):
    def test_backs_off_immediately_after_losing_a_contested_tick(self):
        combatant = BackoffJitterCombatant(seed=1)
        lost_tick = _tick_result(contested=True, winner=Player.B, requested={Player.A, Player.B})
        self.assertFalse(combatant.wants_cursor(1, Player.A, lost_tick))

    def test_eventually_requests_again_after_backing_off(self):
        combatant = BackoffJitterCombatant(seed=1, max_backoff=3)
        lost_tick = _tick_result(contested=True, winner=Player.B, requested={Player.A, Player.B})
        decisions = [combatant.wants_cursor(1, Player.A, lost_tick)]
        for tick in range(2, 8):
            decisions.append(combatant.wants_cursor(tick, Player.A, None))
        self.assertIn(True, decisions)

    def test_winning_resets_backoff_so_next_tick_is_requested(self):
        combatant = BackoffJitterCombatant(seed=2)
        won_tick = _tick_result(contested=True, winner=Player.A, requested={Player.A, Player.B})
        self.assertTrue(combatant.wants_cursor(1, Player.A, won_tick))

    def test_rejects_non_positive_max_backoff(self):
        with self.assertRaises(ValueError):
            BackoffJitterCombatant(max_backoff=0)


class RunMatchTest(unittest.TestCase):
    def test_produces_a_decided_match_within_the_tick_budget(self):
        combatants = {
            Player.A: NaiveGreedyCombatant(),
            Player.B: BackoffJitterCombatant(seed=0),
        }
        engine = run_match(combatants, rope_length=5, max_ticks=500)
        self.assertIsNotNone(engine.winner)
        self.assertLessEqual(len(engine.history), 500)

    def test_identical_seeds_produce_identical_histories(self):
        def play():
            combatants = {
                Player.A: NaiveGreedyCombatant(),
                Player.B: BackoffJitterCombatant(seed=7),
            }
            return run_match(combatants, rope_length=5, max_ticks=200)

        first = play()
        second = play()
        self.assertEqual(first.history, second.history)
        self.assertEqual(first.winner, second.winner)

    def test_requires_a_strategy_for_each_player(self):
        with self.assertRaises(ValueError):
            run_match({Player.A: NaiveGreedyCombatant()})

    def test_naive_greedy_wins_against_backoff_jitter_at_equal_rope_length(self):
        # A always requests; B sometimes sits out contested ticks to back off,
        # so A should rack up at least as many wins as B over a full match.
        combatants = {
            Player.A: NaiveGreedyCombatant(),
            Player.B: BackoffJitterCombatant(seed=3),
        }
        engine = run_match(combatants, rope_length=8, max_ticks=500)
        a_wins = sum(1 for result in engine.history if result.winner is Player.A)
        b_wins = sum(1 for result in engine.history if result.winner is Player.B)
        self.assertGreaterEqual(a_wins, b_wins)


def _tick_result(*, contested, winner, requested):
    from cursorbrawl.arbiter import TickResult

    return TickResult(
        tick=0,
        requested=frozenset(requested),
        winner=winner,
        contested=contested,
        rope_position=0,
    )


if __name__ == "__main__":
    unittest.main()
