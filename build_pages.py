"""Build a static GitHub Pages gallery of recorded games.

Renders a curated set of game logs into self-contained visual-novel replays under
docs/games/, and writes docs/index.html linking to them. Everything is static and
self-contained (portraits inlined, avatars inline SVG) — no server, no tokens — so
it hosts on GitHub Pages as a watchable gallery. Creating NEW games still needs the
local launcher (serve.py); Pages is view-only.

    python build_pages.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import run  # _load_dotenv (so cached portraits resolve)
from viz.vn import render as render_vn

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
DOCS = ROOT / "docs"
GAMES = DOCS / "games"

# Curated patterns, best first. Real-conversation games headline the gallery.
CURATED = ["castle_live_*", "castle_ghibli_*", "beach_preview_*", "personas10_*"]


def pick_logs() -> list[Path]:
    seen, out = set(), []
    for pat in CURATED:
        matches = sorted(LOGS.glob(pat + ".json"),
                         key=lambda p: p.stat().st_mtime, reverse=True)
        # keep the newest match per pattern (one representative each)
        for m in matches[:1]:
            if m.stem not in seen and "_vn" not in m.stem:
                seen.add(m.stem)
                out.append(m)
    return out


def meta(result: dict) -> dict:
    setup = result["setup"]
    return {
        "name": result.get("config_name", "game"),
        "scene": result.get("scene", "castle"),
        "winner": result.get("winner", "?"),
        "n": len(setup),
        "models": sorted({p.get("model", "?").split("/")[-1] for p in setup}),
        "live": any(p.get("provider") == "github" for p in setup),
    }


_CARD = """<a class="card" href="games/{stem}.html">
  <div class="t">{name} <span class="pill w-{wc}">{winner}</span>{livebadge}</div>
  <div class="m">🎬 {scene} · {n} players</div>
  <div class="m">{models}</div>
</a>"""

_INDEX = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mafia Arena — Gallery</title>
<style>
  body{{margin:0;background:#f1e7d6;color:#2f3b3a;padding:32px;
       font-family:"Chalkboard SE","Comic Sans MS",system-ui,sans-serif}}
  h1{{margin:0 0 2px}}.sub{{color:#7c6f60;margin-bottom:24px;max-width:640px}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}}
  .card{{background:#fffdf9;border:3px solid #33403f;border-radius:16px;padding:15px;
        box-shadow:4px 5px 0 rgba(30,50,50,.16);text-decoration:none;color:inherit;display:block}}
  .card:hover{{transform:translate(-1px,-1px);box-shadow:6px 7px 0 rgba(30,50,50,.16)}}
  .t{{font-weight:800}}.m{{font-size:12px;color:#7c6f60;margin-top:4px}}
  .pill{{display:inline-block;font-size:11px;font-weight:800;padding:1px 8px;border-radius:999px}}
  .w-mafia{{background:#ffe0e0;color:#c0392b}}.w-town{{background:#dff5e1;color:#2e8b57}}.w-draw{{background:#eee;color:#888}}
  .live{{background:#e7f0ff;color:#3a6ea5;margin-left:5px}}
  .foot{{margin-top:28px;color:#8a7c6a;font-size:13px}}
</style></head><body>
<h1>🕵️ Mafia Arena — Gallery</h1>
<div class="sub">Ten AIs play Mafia. Each character is a different language model, in a
persona-matched outfit; toggle <b>inner thoughts</b> in any replay to see what each
model was really thinking. These are recorded games — to run your own, clone the repo
and start the local launcher.</div>
<div class="grid">{cards}</div>
<div class="foot">Built with the Mafia Arena · characters via Open Peeps / Notionists /
Ghibli-style portraits · replays are self-contained.</div>
</body></html>"""


def main():
    run._load_dotenv()
    if DOCS.exists():
        shutil.rmtree(DOCS)
    GAMES.mkdir(parents=True)

    cards = []
    for log in pick_logs():
        result = json.loads(log.read_text())
        render_vn(result, GAMES / f"{log.stem}.html")
        m = meta(result)
        cards.append(_CARD.format(
            stem=log.stem, name=m["name"], winner=m["winner"],
            wc=m["winner"] if m["winner"] in ("mafia", "town") else "draw",
            livebadge=' <span class="pill live">live</span>' if m["live"] else "",
            scene=m["scene"], n=m["n"],
            models=", ".join(m["models"][:4]) + ("…" if len(m["models"]) > 4 else ""),
        ))
        print(f"  published {log.stem} ({m['winner']})")

    (DOCS / "index.html").write_text(_INDEX.format(cards="\n".join(cards)))
    (DOCS / ".nojekyll").write_text("")  # serve _-prefixed files untouched
    print(f"\ndocs/ built with {len(cards)} games → open docs/index.html")


if __name__ == "__main__":
    main()
