"""Local read-only HTTP spectator server mirroring match state as HTML+SVG.

``SpectatorServer`` serves whatever :class:`~cursorbrawl.recorder.MatchRecord`
its ``state_provider`` callable returns, at the moment each request arrives.
Pointing it at a ``MatchRecorder``'s bound ``to_record`` method mirrors a
match live, tick by tick, as it is played; pointing it at a closure over an
already-loaded, finished record serves that match for replay. Either way the
server itself holds no match logic: it only renders whatever record it is
given into static HTML with an inline SVG rope track, plus a parallel
``/match.json`` endpoint for the same data as raw JSON.

The server binds to a loopback address (``127.0.0.1`` by default) and only
ever serves pages in response to requests against itself; it never makes any
outbound network call of its own.
"""

from __future__ import annotations

import html
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Optional
from urllib.parse import urlsplit

from .arbiter import TickResult
from .recorder import MatchRecord

SVG_WIDTH = 640
SVG_HEIGHT = 80
TRACK_MARGIN = 20


def render_tick_svg(result: TickResult, rope_length: int) -> str:
    """Render one tick's rope position as a standalone SVG string.

    ``rope_length`` is always at least 1 (enforced by ``ArbitrationEngine``),
    so the position-to-pixel mapping below never divides by zero.
    """
    span = rope_length * 2
    usable_width = SVG_WIDTH - 2 * TRACK_MARGIN
    marker_x = TRACK_MARGIN + usable_width * (result.rope_position + rope_length) / span
    mid_y = SVG_HEIGHT / 2
    winner_label = result.winner.value if result.winner is not None else "-"
    marker_color = "#2a6f2a" if result.winner is not None else "#555555"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" '
        f'viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}" role="img" '
        f'aria-label="tick {result.tick} rope position {result.rope_position}, winner {winner_label}">'
        f'<line x1="{TRACK_MARGIN}" y1="{mid_y}" x2="{SVG_WIDTH - TRACK_MARGIN}" y2="{mid_y}" '
        f'stroke="#999999" stroke-width="4" />'
        f'<text x="{TRACK_MARGIN}" y="{mid_y - 12}" font-size="12" text-anchor="start">B</text>'
        f'<text x="{SVG_WIDTH - TRACK_MARGIN}" y="{mid_y - 12}" font-size="12" text-anchor="end">A</text>'
        f'<circle cx="{marker_x:.1f}" cy="{mid_y}" r="10" fill="{marker_color}" />'
        f"</svg>"
    )


def render_match_html(record: MatchRecord, tick_index: Optional[int] = None) -> str:
    """Render a full HTML page for one tick of ``record``.

    ``tick_index`` defaults to the most recently recorded tick (the "live"
    view). Passing an explicit index renders that tick instead, with
    prev/next links, which is the replay view. Raises ``IndexError`` if
    ``tick_index`` is out of range for ``record``.
    """
    history = record.history
    if not history:
        tick_index = None
    elif tick_index is None:
        tick_index = len(history) - 1
    elif not (0 <= tick_index < len(history)):
        raise IndexError(
            f"tick index {tick_index} out of range for match with {len(history)} tick(s)"
        )

    if tick_index is None:
        body = "<p>No ticks recorded yet.</p>"
    else:
        result = history[tick_index]
        svg = render_tick_svg(result, record.rope_length)
        requested = ", ".join(sorted(player.value for player in result.requested)) or "none"
        winner = result.winner.value if result.winner is not None else "none"
        if result.contested:
            outcome = "contested"
        elif result.winner is not None:
            outcome = "clear"
        else:
            outcome = "idle"

        nav_links = []
        if tick_index > 0:
            nav_links.append(f'<a href="/tick/{tick_index - 1}">&larr; prev</a>')
        if tick_index < len(history) - 1:
            nav_links.append(f'<a href="/tick/{tick_index + 1}">next &rarr;</a>')
        nav_links.append('<a href="/">latest</a>')

        body = (
            f"<h1>Tick {html.escape(str(result.tick))}</h1>"
            f"{svg}"
            f"<p>requested: {html.escape(requested)} &mdash; "
            f"winner: {html.escape(winner)} ({html.escape(outcome)})</p>"
            f"<p>{' | '.join(nav_links)}</p>"
        )

    status = (
        f"match winner: {record.winner.value}"
        if record.winner is not None
        else "match in progress"
    )
    return (
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
        "<title>cursorbrawl spectator</title></head><body>"
        f"<p>rope length: {record.rope_length} &mdash; "
        f"ticks recorded: {len(history)} &mdash; {html.escape(status)}</p>"
        f"{body}"
        "</body></html>"
    )


StateProvider = Callable[[], MatchRecord]


class _SpectatorRequestHandler(BaseHTTPRequestHandler):
    """Routes GET requests to the HTML/JSON views. Set via ``_make_handler``."""

    state_provider: StateProvider

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - stdlib signature
        pass

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        record = self.state_provider()

        if path == "/":
            self._send_html(render_match_html(record))
        elif path == "/match.json":
            self._send_json(record.to_dict())
        elif path.startswith("/tick/"):
            raw_index = path[len("/tick/") :]
            if not raw_index.isdigit():
                self._send_text(404, "unknown tick")
                return
            try:
                body = render_match_html(record, tick_index=int(raw_index))
            except IndexError:
                self._send_text(404, "tick out of range")
                return
            self._send_html(body)
        else:
            self._send_text(404, "not found")

    def _send_html(self, body: str) -> None:
        self._send(200, "text/html; charset=utf-8", body.encode("utf-8"))

    def _send_json(self, data) -> None:
        self._send(200, "application/json; charset=utf-8", json.dumps(data).encode("utf-8"))

    def _send_text(self, code: int, message: str) -> None:
        self._send(code, "text/plain; charset=utf-8", message.encode("utf-8"))

    def _send(self, code: int, content_type: str, payload: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def _make_handler(state_provider: StateProvider) -> type:
    """Build a request handler class bound to ``state_provider``.

    ``http.server`` instantiates the handler class itself per request, so the
    provider is threaded through as a class attribute rather than passed to
    an instance constructor. It is wrapped in ``staticmethod`` so accessing
    it through ``self`` does not implicitly bind ``self`` as its argument.
    """

    class _BoundHandler(_SpectatorRequestHandler):
        pass

    _BoundHandler.state_provider = staticmethod(state_provider)
    return _BoundHandler


class SpectatorServer:
    """A local, read-only HTTP server mirroring match state for spectators.

    ``state_provider`` is called fresh on every request, so pointing it at a
    live ``MatchRecorder.to_record`` lets spectators watch a match update
    tick by tick; pointing it at a closure returning an already-loaded,
    finished ``MatchRecord`` serves that match for replay instead. Binds to
    ``host``/``port`` immediately on construction; pass ``port=0`` to let the
    OS pick a free port, then read it back from :attr:`port`.
    """

    def __init__(self, state_provider: StateProvider, host: str = "127.0.0.1", port: int = 0):
        handler = _make_handler(state_provider)
        self._httpd = ThreadingHTTPServer((host, port), handler)
        self._thread: Optional[threading.Thread] = None

    @property
    def host(self) -> str:
        return self._httpd.server_address[0]

    @property
    def port(self) -> int:
        return self._httpd.server_address[1]

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    def serve_forever(self) -> None:
        """Serve requests on the calling thread until :meth:`stop` is called."""
        self._httpd.serve_forever()

    def start(self) -> None:
        """Serve requests on a background daemon thread and return immediately."""
        if self._thread is not None:
            raise RuntimeError("server already started")
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop serving and release the socket. Safe to call after :meth:`start` only."""
        self._httpd.shutdown()
        if self._thread is not None:
            self._thread.join()
            self._thread = None
        self._httpd.server_close()


def main() -> None:
    """Serve a recorded match file for spectators.

    Run with ``python3 -m cursorbrawl.server [path] [--host HOST] [--port PORT]``;
    ``path`` defaults to ``match.json``. Loads the file once at startup and
    serves that fixed record for replay; it does not watch the file for
    changes.
    """
    import argparse

    from .recorder import load_match

    parser = argparse.ArgumentParser(
        description="Serve a recorded cursorbrawl match for spectators over local HTTP."
    )
    parser.add_argument(
        "path", nargs="?", default="match.json", help="match JSON file to serve (default: match.json)"
    )
    parser.add_argument("--host", default="127.0.0.1", help="address to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="port to bind (default: 8765)")
    args = parser.parse_args()

    record = load_match(args.path)
    server = SpectatorServer(lambda: record, host=args.host, port=args.port)
    print(f"serving {args.path} at {server.url} (tick 0..{len(record.history) - 1}, Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


if __name__ == "__main__":
    main()
