"""cursorbrawl: lock-step arbitration for a shared cursor tug-of-war."""

from .arbiter import ArbitrationEngine, ClaimRequest, Player, TickResult
from .cli import main
from .combatants import BackoffJitterCombatant, Combatant, NaiveGreedyCombatant, run_match
from .recorder import MatchRecord, MatchRecorder, load_match, replay_match, save_match
from .rope_renderer import render_frame, render_history, render_rope_track
from .server import SpectatorServer, render_match_html, render_tick_svg

__all__ = [
    "main",
    "ArbitrationEngine",
    "ClaimRequest",
    "Player",
    "TickResult",
    "Combatant",
    "NaiveGreedyCombatant",
    "BackoffJitterCombatant",
    "run_match",
    "MatchRecord",
    "MatchRecorder",
    "load_match",
    "replay_match",
    "save_match",
    "render_frame",
    "render_history",
    "render_rope_track",
    "SpectatorServer",
    "render_match_html",
    "render_tick_svg",
]
