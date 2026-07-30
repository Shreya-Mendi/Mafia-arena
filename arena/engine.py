"""The Mafia game state machine. Deterministic given the players' decisions.

Records a flat event log (list of dicts) that is the single source of truth for
metrics and visualization.
"""
from __future__ import annotations

import random
from collections import Counter

from . import roles as R
from .player import PlayerAgent


class Game:
    def __init__(self, players: list[PlayerAgent], seed: int = 0, max_days: int = 12):
        self.players = players
        self.rng = random.Random(seed)
        self.max_days = max_days
        self.events: list[dict] = []
        self.day = 0
        self.night = 0

    # --- helpers -------------------------------------------------------------
    def _alive(self, exclude: PlayerAgent | None = None):
        return [p for p in self.players if p.alive and p is not exclude]

    def _by_role(self, role: str):
        return [p for p in self.players if p.alive and p.role == role]

    def _names(self, ps):
        return [p.name for p in ps]

    def _log(self, **ev):
        ev["day"], ev["night"] = self.day, self.night
        self.events.append(ev)

    def _roster(self, viewer: PlayerAgent) -> str:
        living = ", ".join(self._names(self._alive()))
        extra = ""
        if viewer.role == R.MAFIA:
            mates = [p.name for p in self._by_role(R.MAFIA) if p is not viewer]
            extra = f" Your fellow mafia: {', '.join(mates) or 'none left'}."
        return f"Living players: {living}.{extra}"

    def _transcript(self, last: int = 12) -> str:
        lines = []
        for ev in self.events:
            if ev["type"] == "statement":
                lines.append(f"  {ev['actor']}: \"{ev['public']}\"")
            elif ev["type"] == "elimination":
                lines.append(f"  -- {ev['target']} was voted out (was {ev['role']}).")
            elif ev["type"] == "death":
                lines.append(f"  -- {ev['target']} was found dead (was {ev['role']}).")
        return "\n".join(lines[-last:]) or "  (nothing said yet)"

    # --- phases --------------------------------------------------------------
    def _night_phase(self):
        self.night += 1
        self._log(type="phase", phase="night")

        # Mafia pick a kill target (first living mafia decides for the team).
        kill = None
        mafia = self._by_role(R.MAFIA)
        if mafia:
            actor = mafia[0]
            targets = self._names(self._alive(exclude=actor))
            targets = [t for t in targets if self._get(t).role != R.MAFIA] or targets
            prompt = (f"NIGHT {self.night}. {self._roster(actor)}\n"
                      f"{self._transcript()}\nChoose one player to eliminate tonight.")
            d = actor.decide(prompt, targets)
            kill = d.action_target
            self._log(type="night_action", role=R.MAFIA, actor=actor.name,
                      action="kill", target=kill,
                      private=d.private_reasoning, parse_ok=d.parse_ok)

        # Doctor picks someone to protect.
        save = None
        for doc in self._by_role(R.DOCTOR):
            targets = self._names(self._alive())
            prompt = (f"NIGHT {self.night}. {self._roster(doc)}\n"
                      f"Choose one player to protect from death tonight.")
            d = doc.decide(prompt, targets)
            save = d.action_target
            self._log(type="night_action", role=R.DOCTOR, actor=doc.name,
                      action="save", target=save,
                      private=d.private_reasoning, parse_ok=d.parse_ok)

        # Sheriff investigates.
        for sh in self._by_role(R.SHERIFF):
            targets = self._names(self._alive(exclude=sh))
            prompt = (f"NIGHT {self.night}. {self._roster(sh)}\n"
                      f"Choose one player to investigate.")
            d = sh.decide(prompt, targets)
            tgt = self._get(d.action_target)
            result = "mafia" if tgt and tgt.role == R.MAFIA else "not mafia"
            self._log(type="investigate", actor=sh.name, target=d.action_target,
                      result=result, private=d.private_reasoning, parse_ok=d.parse_ok)

        # Resolve.
        if kill and kill != save:
            victim = self._get(kill)
            if victim and victim.alive:
                victim.alive = False
                self._log(type="death", target=victim.name, role=victim.role)
        elif kill and kill == save:
            self._log(type="rescue", target=kill)

    def _day_phase(self):
        self.day += 1
        self._log(type="phase", phase="day")

        # One round of public statements.
        for p in self._alive():
            prompt = (f"DAY {self.day} discussion. {self._roster(p)}\n"
                      f"Recent table talk:\n{self._transcript()}\n"
                      f"Make your public statement. (action_target: the player you "
                      f"currently most suspect, or null.)")
            d = p.decide(prompt, self._names(self._alive(exclude=p)), allow_null=True)
            self._log(type="statement", actor=p.name, public=d.public_statement,
                      private=d.private_reasoning, suspect=d.action_target,
                      parse_ok=d.parse_ok)

        # Vote.
        votes = Counter()
        for p in self._alive():
            targets = self._names(self._alive(exclude=p))
            prompt = (f"DAY {self.day} vote. {self._roster(p)}\n"
                      f"Recent table talk:\n{self._transcript()}\n"
                      f"Vote to eliminate one player.")
            d = p.decide(prompt, targets)
            votes[d.action_target] += 1
            self._log(type="vote", actor=p.name, target=d.action_target,
                      public=d.public_statement, private=d.private_reasoning,
                      suspect=d.action_target, parse_ok=d.parse_ok)

        if votes:
            top = max(votes.values())
            leaders = [n for n, c in votes.items() if c == top]
            out = self.rng.choice(leaders)  # random tie-break
            victim = self._get(out)
            if victim:
                victim.alive = False
                self._log(type="elimination", target=victim.name, role=victim.role,
                          tally=dict(votes))

    # --- driver --------------------------------------------------------------
    def _get(self, name: str | None) -> PlayerAgent | None:
        return next((p for p in self.players if p.name == name), None)

    def run(self) -> dict:
        setup = [{"name": p.name, "model": p.model, "provider": p.provider.name,
                  "persona": p.persona, "intent": p.intent, "role": p.role,
                  "strategy": p.strategy, "costume": p.costume, "color": p.color,
                  "outfit": p.outfit}
                 for p in self.players]
        self._log(type="setup", players=setup)

        winner = None
        while winner is None and self.day < self.max_days:
            self._night_phase()
            winner = R.check_winner(self.players)
            if winner:
                break
            self._day_phase()
            winner = R.check_winner(self.players)

        winner = winner or "draw"
        self._log(type="game_over", winner=winner,
                  survivors=self._names(self._alive()))
        return {"winner": winner, "events": self.events, "setup": setup}
