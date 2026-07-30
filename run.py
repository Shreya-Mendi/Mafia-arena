"""CLI entry point for the Mafia arena.

Examples:
    # single game from a config, then open the replay
    python run.py play configs/demo.json --viz

    # sweep every player's intent across conditions and print aggregate metrics
    python run.py sweep configs/demo.json --field intent \\
        --values cruel peace-mongering deceptive truth-seeking --reps 3

    # sweep group size
    python run.py sweep configs/demo.json --field n --values 5 7 10 --reps 3
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def _load_dotenv(name: str = ".env") -> None:
    """Load KEY=VALUE lines from a local .env into the environment (no dependency).

    Real environment variables always win, so `export` still overrides the file.
    """
    p = Path(__file__).resolve().parent / name
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v

from arena.metrics import game_metrics
from arena.runner import run_one, run_sweep, save_result
from viz.index import render_index
from viz.replay import render
from viz.scene import render as render_scene
from viz.vn import render as render_vn


def _load(path):
    return json.loads(Path(path).read_text())


def cmd_play(args):
    cfg = _load(args.config)
    result = run_one(cfg)
    path = save_result(result)
    print(f"winner: {result['winner']}  ·  log: {path}")
    print(json.dumps(game_metrics(result), indent=2))
    if args.viz:
        html = render(result, path.with_suffix(".html"))
        print(f"replay: {html}")
    if args.scene:
        html = render_scene(result, path.with_name(path.stem + "_scene.html"))
        print(f"scene:  {html}")
    if args.vn:
        html = render_vn(result, path.with_name(path.stem + "_vn.html"))
        print(f"vn:     {html}")


def cmd_sweep(args):
    cfg = _load(args.config)
    vals = [int(v) if args.field == "n" else v for v in args.values]
    if args.field == "strategy":
        from arena.strategy import length_match_ratio, lengths
        print(f"strategy-block lengths: {lengths()}  "
              f"(taught/placebo = {length_match_ratio():.3f})\n")
    out = run_sweep(cfg, args.field, vals, per_value=args.reps)
    print(json.dumps(out["aggregate"], indent=2))
    if args.viz:
        idx = render_index(out, Path("logs") / f"index_{args.field}.html")
        print(f"\nreplays: {len(out['paths'])} games · index: {idx}")


def main():
    _load_dotenv()  # pick up .env (tokens, REPLICATE_MODEL) before anything runs
    ap = argparse.ArgumentParser(description="LLM Mafia arena")
    sub = ap.add_subparsers(required=True)

    p = sub.add_parser("play", help="run one game")
    p.add_argument("config")
    p.add_argument("--viz", action="store_true", help="also write the analyst HTML replay")
    p.add_argument("--scene", action="store_true",
                   help="also write the cute illustrated table scene")
    p.add_argument("--vn", action="store_true",
                   help="also write the abeto-style visual-novel view")
    p.set_defaults(func=cmd_play)

    s = sub.add_parser("sweep", help="vary one factor across conditions")
    s.add_argument("config")
    s.add_argument("--field", choices=["intent", "persona", "strategy", "n"],
                   required=True)
    s.add_argument("--values", nargs="+", required=True)
    s.add_argument("--reps", type=int, default=1)
    s.add_argument("--viz", action="store_true",
                   help="render an HTML replay per game plus a comparison index")
    s.set_defaults(func=cmd_sweep)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
