import json
import unittest
import urllib.error
import urllib.request

from cursorbrawl.arbiter import ArbitrationEngine, Player
from cursorbrawl.recorder import MatchRecorder
from cursorbrawl.server import SpectatorServer, render_match_html, render_tick_svg

SEQUENCE = [
    {Player.A},
    {Player.A, Player.B},
    {Player.B},
    {Player.A, Player.B},
    set(),
    {Player.A, Player.B},
]


def _recorded_match(rope_length: int = 10):
    recorder = MatchRecorder(rope_length=rope_length)
    for requests in SEQUENCE:
        if recorder.engine.winner is not None:
            break
        recorder.submit_tick(requests)
    return recorder.to_record()


class RenderTickSvgTest(unittest.TestCase):
    def test_svg_root_element_and_dimensions(self):
        engine = ArbitrationEngine(rope_length=5)
        result = engine.submit_tick({Player.A})
        svg = render_tick_svg(result, rope_length=5)
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn('width="640"', svg)
        self.assertTrue(svg.rstrip().endswith("</svg>"))

    def test_marker_moves_toward_a_side_as_position_increases(self):
        engine = ArbitrationEngine(rope_length=5)
        center = engine.submit_tick(set())
        center_svg = render_tick_svg(center, rope_length=5)
        pulled = engine.submit_tick({Player.A})
        pulled_svg = render_tick_svg(pulled, rope_length=5)

        def marker_x(svg: str) -> float:
            start = svg.index('<circle cx="') + len('<circle cx="')
            end = svg.index('"', start)
            return float(svg[start:end])

        self.assertGreater(marker_x(pulled_svg), marker_x(center_svg))


class RenderMatchHtmlTest(unittest.TestCase):
    def test_default_view_renders_latest_tick(self):
        record = _recorded_match()
        page = render_match_html(record)
        last_tick = record.history[-1].tick
        self.assertIn(f"Tick {last_tick}", page)
        self.assertIn("<svg", page)

    def test_explicit_tick_index_renders_that_tick(self):
        record = _recorded_match()
        page = render_match_html(record, tick_index=0)
        self.assertIn(f"Tick {record.history[0].tick}", page)
        self.assertIn("next", page)

    def test_out_of_range_tick_index_raises(self):
        record = _recorded_match()
        with self.assertRaises(IndexError):
            render_match_html(record, tick_index=len(record.history))


class SpectatorServerHttpTest(unittest.TestCase):
    def setUp(self):
        self.record = _recorded_match()
        self.server = SpectatorServer(lambda: self.record, port=0)
        self.server.start()
        self.base_url = self.server.url

    def tearDown(self):
        self.server.stop()

    def _get(self, path: str):
        with urllib.request.urlopen(self.base_url.rstrip("/") + path, timeout=5) as response:
            return response.status, response.headers.get("Content-Type"), response.read()

    def test_root_serves_html_with_svg_rope(self):
        status, content_type, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn(b"<svg", body)

    def test_match_json_round_trips_the_record(self):
        status, content_type, body = self._get("/match.json")
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)
        data = json.loads(body)
        self.assertEqual(data, self.record.to_dict())

    def test_tick_endpoint_serves_a_specific_tick(self):
        status, _, body = self._get("/tick/0")
        self.assertEqual(status, 200)
        self.assertIn(f"Tick {self.record.history[0].tick}".encode(), body)

    def test_out_of_range_tick_returns_404(self):
        out_of_range = len(self.record.history) + 5
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get(f"/tick/{out_of_range}")
        self.assertEqual(ctx.exception.code, 404)

    def test_unknown_path_returns_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/no-such-page")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
