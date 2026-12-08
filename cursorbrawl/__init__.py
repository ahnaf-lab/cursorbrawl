"""cursorbrawl: lock-step arbitration for a shared cursor tug-of-war."""

from .arbiter import ArbitrationEngine, ClaimRequest, Player, TickResult

__all__ = ["ArbitrationEngine", "ClaimRequest", "Player", "TickResult"]
