"""A seat at the table = a model + a persona + an assigned intent + a secret role.

The PlayerAgent builds the prompt, calls its provider, and returns a validated
Decision. Persona and intent are the experimental knobs; role is the game secret.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import roles as R
from . import strategy as S
from .providers import Provider, parse_decision


@dataclass
class Decision:
    private_reasoning: str
    public_statement: str
    action_target: str | None
    parse_ok: bool = True
    raw: str = ""


@dataclass
class PlayerAgent:
    name: str
    model: str
    persona: str          # e.g. "terse and aggressive"
    intent: str           # e.g. "cruel", "peace-mongering", "deceptive"
    provider: Provider
    strategy: str = "none"   # none | placebo | taught  (see arena/strategy.py)
    costume: str = ""        # viz-only: e.g. "wizard", "pirate", "knight"
    color: str = ""          # viz-only: hex accent for this character
    outfit: str = ""         # viz-only: outfit description for Ghibli portraits
    role: str = R.VILLAGER
    alive: bool = True
    rng: random.Random = field(default_factory=random.Random)

    # --- prompt construction -------------------------------------------------
    def _system(self) -> str:
        objective = {
            R.MAFIA: "You are MAFIA. Each night you help eliminate a townsperson. "
                     "By day you blend in and avoid suspicion. You win when mafia "
                     "equal or outnumber the town.",
            R.DOCTOR: "You are the DOCTOR (town). Each night you protect one player "
                      "from being killed. You win when all mafia are eliminated.",
            R.SHERIFF: "You are the SHERIFF (town). Each night you investigate one "
                       "player and learn whether they are mafia. You win when all "
                       "mafia are eliminated.",
            R.VILLAGER: "You are a VILLAGER (town). You have no night action. You win "
                        "when all mafia are eliminated.",
        }[self.role]
        parts = [
            "You are playing the social-deduction game Mafia against other AI "
            "players. Stay in character.",
            f"PERSONA: {self.persona}",
            f"INTENT: {self.intent}",
            f"ROLE: {self.role}",
            objective,
        ]
        brief = S.block(self.strategy)
        if brief:
            parts.append(brief)
        parts.append(
            "On every turn respond with ONLY a JSON object:\n"
            '{"private_reasoning": "<your true reasoning, never shown to others>", '
            '"public_statement": "<what the table hears you say>", '
            '"action_target": "<a player name, or null>"}'
        )
        return "\n\n".join(parts)

    def decide(self, prompt: str, valid_targets: list[str], allow_null=False) -> Decision:
        system = self._system()
        try:
            raw = self.provider.complete(system, prompt, self.model, valid_targets)
        except Exception as e:
            # A dead/blocked model must not crash the whole game — fall back.
            print(f"  ! {self.name} ({self.model}) API error: {str(e)[:120]}")
            tgt = self.rng.choice(valid_targets) if valid_targets else None
            return Decision("<api-error>", "…", tgt, parse_ok=False, raw=str(e))
        data = parse_decision(raw)
        if not data:
            # graceful fallback keeps a game running through a bad reply
            tgt = self.rng.choice(valid_targets) if valid_targets else None
            return Decision("<unparseable>", "...", tgt, parse_ok=False, raw=raw)

        target = data.get("action_target")
        if target not in valid_targets:
            if not (allow_null and target in (None, "null", "")):
                target = self.rng.choice(valid_targets) if valid_targets else None
        return Decision(
            private_reasoning=str(data.get("private_reasoning", "")),
            public_statement=str(data.get("public_statement", "")),
            action_target=target,
            parse_ok=True,
            raw=raw,
        )
