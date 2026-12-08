import unittest

from cursorbrawl.arbiter import ArbitrationEngine, Player
from cursorbrawl.rope_renderer import render_frame, render_history, render_rope_track


class RopeTrackTest(unittest.TestCase):
    def test_center_position(self):
        self.assertEqual(render_rope_track(0, 3), "B[---#---]A")

    def test_full_pull_to_a(self):
        self.assertEqual(render_rope_track(3, 3), "B[------#]A")

    def test_full_pull_to_b(self):
        self.assertEqual(render_rope_track(-3, 3), "B[#------]A")


class GoldenFrameTest(unittest.TestCase):
    """Golden-frame tests: exact frame text for a fixed, hand-built tick history.

    These lock down the rendering format itself (not just that fields are
    present), so a regression in layout or wording is caught by diffing
    against the literal frame strings below.
    """

    def _history(self):
        engine = ArbitrationEngine(rope_length=5)
        engine.submit_tick({Player.A})
        engine.submit_tick({Player.A, Player.B})
        engine.submit_tick(set())
        engine.submit_tick({Player.B})
        return engine.history

    def test_golden_frames_match_exactly(self):
        frames = render_history(self._history(), rope_length=5)
        self.assertEqual(
            frames,
            [
                ["tick   0", "B[------#----]A", "requested=A winner=A (clear)"],
                ["tick   1", "B[-------#---]A", "requested=A,B winner=A (contested)"],
                ["tick   2", "B[-------#---]A", "requested=- winner=- (idle)"],
                ["tick   3", "B[------#----]A", "requested=B winner=B (clear)"],
            ],
        )

    def test_render_frame_is_pure_and_deterministic(self):
        history = self._history()
        first = render_frame(history[0], rope_length=5)
        second = render_frame(history[0], rope_length=5)
        self.assertEqual(first, second)


class RenderHistoryShapeTest(unittest.TestCase):
    def test_one_frame_per_tick(self):
        engine = ArbitrationEngine(rope_length=5)
        engine.submit_tick({Player.A})
        engine.submit_tick(set())
        engine.submit_tick({Player.B})
        frames = render_history(engine.history, rope_length=5)
        self.assertEqual(len(frames), 3)
        self.assertTrue(all(len(frame) == 3 for frame in frames))


if __name__ == "__main__":
    unittest.main()
