"""Instrumented Mafia arena: multi-provider LLM players, controlled persona/intent
sweeps, full event logs, and visual replays."""
from .engine import Game
from .player import PlayerAgent, Decision
from .providers import get_provider

__all__ = ["Game", "PlayerAgent", "Decision", "get_provider"]
