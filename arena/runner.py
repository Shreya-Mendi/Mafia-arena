"""Build players from a config, run games (single or swept), and write logs.

A config is a dict:
{
  "name": "demo",
  "seed": 0,
  "players": [
     {"name": "Claude", "provider": "mock", "model": "claude-opus-4-8",
      "persona": "calm and analytical", "intent": "truth-seeking"},
     ...
  ],
  # optional roles override; otherwise auto-assigned by default_role_split
  "roles": ["mafia", "sheriff", "doctor", "villager", ...]
}

Sweeps reuse one config and vary a single field (e.g. every player's intent, or
the player count) so behavior can be compared across conditions.
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path

from . import roles as R
from .engine import Game
from .metrics import aggregate, game_metrics
from .player import PlayerAgent
from .providers import get_provider

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"


def _provider_cache():
    cache: dict[str, object] = {}

    def get(name, seed=None):
        key = f"{name}:{seed}" if name == "mock" else name
        if key not in cache:
            cache[key] = get_provider(name, seed=seed) if name == "mock" else get_provider(name)
        return cache[key]

    return get


def build_players(cfg: dict, provider_get) -> list[PlayerAgent]:
    specs = cfg["players"]
    n = len(specs)
    role_list = cfg.get("roles") or R.default_role_split(n)
    rng = random.Random(cfg.get("seed", 0))
    rng.shuffle(role_list)

    players = []
    for i, spec in enumerate(specs):
        pname = spec["provider"]
        prov = provider_get(pname, seed=cfg.get("seed", 0) + i)
        players.append(PlayerAgent(
            name=spec["name"], model=spec["model"],
            persona=spec.get("persona", "neutral"),
            intent=spec.get("intent", "neutral"),
            strategy=spec.get("strategy", "none"),
            costume=spec.get("costume", ""), color=spec.get("color", ""),
            outfit=spec.get("outfit", ""),
            provider=prov, role=role_list[i],
            rng=random.Random(cfg.get("seed", 0) + i),
        ))
    return players


def run_one(cfg: dict, provider_get=None) -> dict:
    provider_get = provider_get or _provider_cache()
    players = build_players(cfg, provider_get)
    game = Game(players, seed=cfg.get("seed", 0))
    result = game.run()
    result["config_name"] = cfg.get("name", "game")
    result["scene"] = cfg.get("scene", "castle")  # viz theme
    return result


def save_result(result: dict, tag: str = "") -> Path:
    LOG_DIR.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = f"{result.get('config_name','game')}_{tag}_{stamp}".strip("_")
    path = LOG_DIR / f"{name}.json"
    path.write_text(json.dumps(result, indent=2))
    return path


def run_sweep(base_cfg: dict, field: str, values: list, per_value: int = 1) -> dict:
    """Vary one field across conditions; returns aggregated metrics + saved paths.

    field == 'intent'  -> set every player's intent to each value
    field == 'persona' -> set every player's persona to each value (model held fixed,
                          so persona is the only thing that varies between conditions)
    field == 'n'       -> truncate/repeat the player list to each size
    """
    provider_get = _provider_cache()
    all_metrics, paths = [], []
    for val in values:
        for rep in range(per_value):
            cfg = json.loads(json.dumps(base_cfg))
            cfg["seed"] = base_cfg.get("seed", 0) + rep
            if field == "intent":
                for p in cfg["players"]:
                    p["intent"] = val
            elif field == "persona":
                for p in cfg["players"]:
                    p["persona"] = val
            elif field == "strategy":
                for p in cfg["players"]:
                    p["strategy"] = val
            elif field == "n":
                base = base_cfg["players"]
                cfg["players"] = [dict(base[i % len(base)], name=f"P{i+1}")
                                  for i in range(val)]
                cfg.pop("roles", None)
            else:
                raise ValueError(f"unknown sweep field {field!r}")
            res = run_one(cfg, provider_get)
            paths.append(str(save_result(res, tag=f"{field}={val}_r{rep}")))
            all_metrics.append(game_metrics(res))
    return {"field": field, "values": values,
            "aggregate": aggregate(all_metrics), "paths": paths}
