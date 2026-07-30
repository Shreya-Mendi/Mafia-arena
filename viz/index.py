"""Build a comparison index over a sweep: every game rendered + linked, grouped by
condition, with the sheriff-information metric shown per arm.

This is the artifact you actually browse after a sweep — click any game to replay it.
"""
from __future__ import annotations

import json
from pathlib import Path

from arena.metrics import game_metrics
from .replay import render

_PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mafia Arena — __FIELD__ sweep</title>
<style>
  :root{--ink:#eef2f8;--dim:#93a1b5;--edge:rgba(255,255,255,.10);--acc:#b39dfb;
        --maf:#f0555a;--vil:#54c26a}
  *{box-sizing:border-box}
  body{margin:0;background:#06080d;color:var(--ink);padding:32px;
       font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
  h1{font-size:20px;margin:0 0 4px} .sub{color:var(--dim);font-size:13px;margin-bottom:26px}
  h2{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--acc);
     margin:28px 0 10px;padding-bottom:6px;border-bottom:1px solid var(--edge)}
  table{border-collapse:collapse;width:100%;margin-bottom:8px;font-size:13px}
  th{text-align:left;color:var(--dim);font-weight:600;font-size:11px;
     text-transform:uppercase;letter-spacing:.08em;padding:6px 10px}
  td{padding:7px 10px;border-top:1px solid var(--edge)}
  .num{font-variant-numeric:tabular-nums}
  .card{display:inline-flex;flex-direction:column;gap:2px;padding:10px 14px;
        border:1px solid var(--edge);border-radius:10px;background:#0e131c;
        margin:0 8px 8px 0;text-decoration:none;color:var(--ink);min-width:150px}
  .card:hover{border-color:var(--acc)}
  .card .w{font-size:11px;font-weight:700}
  .w-mafia{color:var(--maf)} .w-town{color:var(--vil)} .w-draw{color:var(--dim)}
  .card .m{font-size:11px;color:var(--dim)}
  .note{background:#0e131c;border:1px solid var(--edge);border-left:3px solid var(--acc);
        border-radius:8px;padding:12px 14px;color:var(--dim);font-size:13px;margin-bottom:8px}
  code{background:#161c28;padding:1px 5px;border-radius:4px;font-size:12px}
</style></head><body>
<h1>Mafia Arena — <code>__FIELD__</code> sweep</h1>
<div class="sub">__NGAMES__ games · click any card to replay it</div>
__NOTE__
__BODY__
</body></html>"""


def _fmt(v):
    return "—" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))


def render_index(sweep: dict, out_path: Path) -> Path:
    field = sweep["field"]
    agg = sweep["aggregate"]
    rows = []

    # per-arm summary table (sheriff mechanism first — it's the predicted lever)
    sba = agg.get("sheriff_by_arm") or {}
    if field == "strategy" and sba:
        head = ("<h2>Sheriff information use, by arm</h2><table><tr>"
                "<th>arm</th><th>sheriff follow</th><th>town follow</th>"
                "<th>town win</th><th>games</th></tr>")
        body = "".join(
            f"<tr><td><b>{k}</b></td>"
            f"<td class='num'>{_fmt(v['sheriff_follow_rate'])} "
            f"<span style='color:var(--dim)'>(n={v['sheriff_opportunities']})</span></td>"
            f"<td class='num'>{_fmt(v['town_follow_rate'])} "
            f"<span style='color:var(--dim)'>(n={v['town_opportunities']})</span></td>"
            f"<td class='num'>{_fmt(v['town_win_rate'])}</td>"
            f"<td class='num'>{v['games']}</td></tr>"
            for k, v in sba.items())
        rows.append(head + body + "</table>")

    # game cards grouped by condition
    groups: dict[str, list] = {}
    for p in sweep["paths"]:
        path = Path(p)
        result = json.loads(path.read_text())
        gm = game_metrics(result)
        html = render(result, path.with_suffix(".html"))
        arm = result["setup"][0].get(field, "?") if field != "n" else str(len(result["setup"]))
        si = gm.get("sheriff_info") or {}
        groups.setdefault(str(arm), []).append(
            f'<a class="card" href="{html.name}">'
            f'<span class="w w-{gm["winner"]}">{gm["winner"].upper()} WINS</span>'
            f'<span class="m">{path.stem[:34]}</span>'
            f'<span class="m">sheriff follow: {_fmt(si.get("sheriff_follow_rate"))}</span>'
            f'</a>')

    for arm, cards in groups.items():
        rows.append(f"<h2>{field} = {arm}</h2>" + "".join(cards))

    note = ""
    if all(p["provider"] == "mock"
           for p in json.loads(Path(sweep["paths"][0]).read_text())["setup"]):
        note = ('<div class="note"><b>Mock provider.</b> The mock ignores the prompt '
                'entirely, so the arms are <b>identical by construction</b> — any '
                'spread below is RNG, not an effect of the briefing. These runs verify '
                'the plumbing and the metric; the experiment needs a real provider.</div>')

    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(_PAGE
                        .replace("__FIELD__", field)
                        .replace("__NGAMES__", str(agg["n_games"]))
                        .replace("__NOTE__", note)
                        .replace("__BODY__", "\n".join(rows)))
    return out_path
