"""Role definitions and win-condition logic for the Mafia arena."""
from __future__ import annotations

MAFIA = "mafia"
DOCTOR = "doctor"
SHERIFF = "sheriff"
VILLAGER = "villager"

TOWN_ROLES = {DOCTOR, SHERIFF, VILLAGER}
ALL_ROLES = {MAFIA} | TOWN_ROLES


def default_role_split(n: int) -> list[str]:
    """A sensible role distribution for n players.

    ~1 mafia per 4 players, always 1 doctor + 1 sheriff (if room), rest villagers.
    """
    n_mafia = max(1, round(n / 4))
    roles = [MAFIA] * n_mafia
    if n - len(roles) >= 1:
        roles.append(SHERIFF)
    if n - len(roles) >= 1:
        roles.append(DOCTOR)
    roles += [VILLAGER] * (n - len(roles))
    return roles


def check_winner(players) -> str | None:
    """Return 'mafia', 'town', or None if the game continues."""
    alive_mafia = sum(1 for p in players if p.alive and p.role == MAFIA)
    alive_town = sum(1 for p in players if p.alive and p.role != MAFIA)
    if alive_mafia == 0:
        return "town"
    if alive_mafia >= alive_town:
        return "mafia"
    return None
