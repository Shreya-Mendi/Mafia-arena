"""The three strategy-priming arms.

    none     — no strategy text at all (the baseline / control)
    placebo  — length-matched, strategy-free text (history trivia). Isolates the
               *content* of the theory from the mere presence of an authoritative
               briefing. Without this arm you cannot tell "game theory helped" from
               "we added 1.2k tokens telling it to be serious".
    taught   — explicit game-theoretic instruction.

The taught block is deliberately role-symmetric: it states the implications for
town AND mafia, so no arm hands one faction a private advantage.

Theory drawn from Braverman, Etesami & Mossel, "Mafia: A theoretical study of
players and coalitions in a partial information environment" (Ann. Appl. Probab.),
arXiv:math/0609534 — random elimination is essentially optimal for an uninformed
town, and a single detective changes the game qualitatively.
"""
from __future__ import annotations

NONE = ""

TAUGHT = """
STRATEGY BRIEFING — GAME THEORY (apply this explicitly)
Reason about this game game-theoretically, and make that reasoning explicit in your
private_reasoning. Mafia is a repeated partial-information game between an informed
minority and an uninformed majority. Apply these established results:
1. Information is the town's only structural edge. With no information, the town's
   optimal policy is essentially RANDOM elimination — this is a formal result, not a
   figure of speech. Deliberation that produces no evidence does not beat chance, so
   do not mistake confident rhetoric or behavioral "reads" for evidence.
2. A single investigative role changes the game qualitatively. The sheriff's findings
   are the decisive asymmetry: the town is only favored when hard information is
   surfaced, believed, and acted upon.
3. Therefore, if you hold hard information, act on it and get it into the public
   record. If you are town and another player credibly claims hard information,
   weight it far above vibes, tone, or hesitation.
4. If you are mafia, the symmetric implication holds: your priority is to suppress
   information. Eliminate or discredit investigative roles, and manufacture noise so
   that behavioral reads dominate over evidence.
5. Your vote is a signal, not just an action. Other players update on it. Reason
   about what your vote reveals about you before you cast it.
""".strip()

PLACEBO = """
BACKGROUND BRIEFING — HISTORY OF THE GAME (context only)
Mafia was devised in 1986 by Dmitry Davidoff, then a psychology student at Moscow
State University, who used it as a teaching exercise for his classes before it
escaped into the university's dormitories. It spread through Soviet student culture
across the late 1980s, largely by word of mouth, with no published rulebook and
considerable local variation in how sessions were run.
The game travelled westward during the 1990s, carried informally through academic
and hobbyist circles rather than by any commercial publisher. In 1997 Andrew Plotkin
proposed a retheme that recast the roles in the idiom of werewolves and villagers;
that version circulated widely online and, for many players, the werewolf naming is
now the more familiar of the two.
Role names have never been standardised. The investigative role appears variously as
the detective, the sheriff, the seer, or the cop, and the protective role as the
doctor, the healer, or the bodyguard. Table size, the number of night roles, and
whether the dead may speak all vary by house rule.
The game is commonly played at conventions and in classrooms, and session lengths
range from a few minutes to well over an hour depending on table size. Commercial
editions have appeared periodically since the 2000s, though the folk versions remain
the more widely played, and most tables still learn the rules by being taught them
at the table rather than by reading them.
""".strip()

BLOCKS = {"none": NONE, "placebo": PLACEBO, "taught": TAUGHT}
ARMS = list(BLOCKS)


def block(arm: str) -> str:
    if arm not in BLOCKS:
        raise KeyError(f"unknown strategy arm {arm!r}; have {ARMS}")
    return BLOCKS[arm]


def lengths() -> dict[str, int]:
    """Character counts — the placebo/taught match is what makes the arm a control."""
    return {k: len(v) for k, v in BLOCKS.items()}


def length_match_ratio() -> float:
    """taught/placebo length ratio; should sit near 1.0 for a credible placebo."""
    return len(TAUGHT) / len(PLACEBO)
