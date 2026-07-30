"""Local launcher for the Mafia Arena.

    python serve.py         # then open http://localhost:8000

Browse previous games (replay any in the Ghibli visual novel) OR configure a new
one — pick each seat's model from the live GitHub Models catalogue and write custom
personality traits — and launch it. Games run server-side in a background thread so
the page stays responsive; when a job finishes it links straight to the replay.

Stdlib only. Reads tokens from .env (via run._load_dotenv).
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import run  # for _load_dotenv
from arena.metrics import game_metrics
from arena.runner import run_one, save_result
from viz.vn import render as render_vn

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
JOBS: dict[str, dict] = {}


# ----------------------------------------------------------------------------- data
def list_runs() -> list[dict]:
    out = []
    for f in sorted(LOGS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            d = json.loads(f.read_text())
            if "setup" not in d:
                continue
        except Exception:
            continue
        models = sorted({p.get("model", "?").split("/")[-1] for p in d["setup"]})
        out.append({
            "stem": f.stem,
            "name": d.get("config_name", f.stem),
            "scene": d.get("scene", "castle"),
            "winner": d.get("winner", "?"),
            "n": len(d["setup"]),
            "models": models,
            "live": any(p.get("provider") == "github" for p in d["setup"]),
            "when": time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime)),
        })
    return out


def catalog() -> list[str]:
    p = ROOT / "assets" / "models_catalog.json"
    return json.loads(p.read_text()) if p.exists() else ["openai/gpt-4o"]


def ensure_vn(stem: str) -> str | None:
    """Render <stem>_vn.html if missing; return its path relative to root."""
    src = LOGS / f"{stem}.json"
    if not src.exists():
        return None
    out = LOGS / f"{stem}_vn.html"
    if not out.exists():
        render_vn(json.loads(src.read_text()), out)
    return f"logs/{out.name}"


# --------------------------------------------------------------------------- jobs
def run_job(job_id: str, cfg: dict):
    job = JOBS[job_id]
    try:
        job["status"] = "generating conversations…"
        result = run_one(cfg)
        path = save_result(result)
        job["status"] = "painting portraits…"
        stem = path.stem
        ensure_vn(stem)
        job["vn"] = f"logs/{stem}_vn.html"
        job["winner"] = result["winner"]
        job["status"] = "done"
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)[:500]


# --------------------------------------------------------------------------- http
class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):  # quiet
        pass

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            return self._send(200, PAGE)
        if u.path == "/runs.json":
            return self._send(200, json.dumps(list_runs()), "application/json")
        if u.path == "/catalog.json":
            return self._send(200, json.dumps(catalog()), "application/json")
        if u.path == "/view":
            rel = ensure_vn(q.get("log", [""])[0])
            if not rel:
                return self._send(404, "no such run")
            self.send_response(302)
            self.send_header("Location", "/" + rel)
            self.end_headers()
            return
        if u.path == "/job":
            j = JOBS.get(q.get("id", [""])[0])
            return self._send(200, json.dumps(j or {"status": "unknown"}),
                              "application/json")
        # static files under logs/ and assets/
        if u.path.startswith("/logs/") or u.path.startswith("/assets/"):
            f = ROOT / u.path.lstrip("/")
            if f.exists() and f.is_file():
                ctype = ("text/html" if f.suffix == ".html" else
                         "image/png" if f.suffix == ".png" else
                         "application/json" if f.suffix == ".json" else
                         "application/octet-stream")
                return self._send(200, f.read_bytes(), ctype)
        return self._send(404, "not found")

    def do_POST(self):
        u = urlparse(self.path)
        if u.path != "/new":
            return self._send(404, "not found")
        n = int(self.headers.get("Content-Length", 0))
        cfg = json.loads(self.rfile.read(n) or "{}")
        cfg.setdefault("name", "custom")
        cfg.setdefault("scene", "castle")
        cfg.setdefault("seed", int(time.time()) % 100000)
        job_id = uuid.uuid4().hex[:8]
        JOBS[job_id] = {"status": "queued"}
        threading.Thread(target=run_job, args=(job_id, cfg), daemon=True).start()
        return self._send(200, json.dumps({"job": job_id}), "application/json")


PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mafia Arena — Launcher</title>
<style>
  :root{--ink:#2f3b3a;--cream:#fbf6ea;--card:#fffdf9;--line:#33403f;--tag:#7fb4d6;--acc:#c98bd6}
  *{box-sizing:border-box}
  body{margin:0;background:#f1e7d6;color:var(--ink);
       font-family:"Chalkboard SE","Comic Sans MS",system-ui,sans-serif;padding:26px}
  h1{margin:0 0 2px}.sub{color:#7c6f60;margin-bottom:22px}
  h2{font-size:15px;letter-spacing:.06em;text-transform:uppercase;color:#8a6;margin:26px 0 12px}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}
  .card{background:var(--card);border:3px solid var(--line);border-radius:16px;padding:14px;
        box-shadow:4px 5px 0 rgba(30,50,50,.16);text-decoration:none;color:inherit;display:block}
  .card:hover{transform:translate(-1px,-1px);box-shadow:6px 7px 0 rgba(30,50,50,.16)}
  .card .t{font-weight:800}.card .m{font-size:12px;color:#7c6f60;margin-top:4px}
  .pill{display:inline-block;font-size:11px;font-weight:800;padding:1px 8px;border-radius:999px}
  .w-mafia{background:#ffe0e0;color:#c0392b}.w-town{background:#dff5e1;color:#2e8b57}.w-draw{background:#eee;color:#888}
  .live{background:#e7f0ff;color:#3a6ea5;margin-left:5px}
  .builder{background:var(--card);border:3px solid var(--line);border-radius:16px;padding:18px;
           box-shadow:4px 5px 0 rgba(30,50,50,.16);max-width:980px}
  .row{display:grid;grid-template-columns:1.1fr 1.6fr 2.4fr 1.3fr auto;gap:8px;margin-bottom:8px;align-items:center}
  .row.head{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:#8a7;font-weight:800}
  input,select{font-family:inherit;font-size:13px;padding:6px 8px;border:2px solid var(--line);
               border-radius:9px;background:#fff;width:100%}
  button{font-family:inherit;font-weight:800;font-size:14px;padding:8px 15px;border:3px solid var(--line);
         border-radius:11px;background:var(--cream);cursor:pointer;box-shadow:3px 3px 0 rgba(20,40,40,.3)}
  button:active{transform:translate(2px,2px);box-shadow:1px 1px 0 rgba(20,40,40,.3)}
  button.pri{background:var(--acc);color:#fff;border-color:#b678c6}
  button.mini{padding:4px 10px;font-size:13px;box-shadow:2px 2px 0 rgba(20,40,40,.3)}
  .opts{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:6px 0 14px}
  #status{margin-top:14px;font-weight:700;min-height:22px}
  a.launchlink{color:#a2559f;font-weight:800}
</style></head><body>
<h1>🕵️ Mafia Arena</h1>
<div class="sub">Replay a past game, or build a new one with your own models & personalities.</div>

<h2>▶ New game</h2>
<div class="builder">
  <div class="opts">
    <label>name <input id="gname" value="custom" style="width:130px"></label>
    <label>scene <select id="scene"><option>castle</option><option>beach</option><option>forest</option></select></label>
    <label>seed <input id="seed" type="number" value="21" style="width:80px"></label>
    <button class="mini" onclick="addRow()">+ add player</button>
    <button class="mini" onclick="loadPreset()">reset cast</button>
  </div>
  <div class="row head"><div>Name</div><div>Model</div><div>Personality traits</div><div>Intent</div><div></div></div>
  <div id="rows"></div>
  <div style="margin-top:14px"><button class="pri" onclick="launch()">✨ Launch game</button>
    <span id="status"></span></div>
</div>

<h2 style="margin-top:30px">🗂 Previous games</h2>
<div class="grid" id="runs"></div>

<script>
let CATALOG=[];
const INTENTS=["truth-seeking","deceptive","aggressive","peace-mongering","cautious","cruel","neutral"];
const PRESET=[
  ["Merlin","openai/gpt-4o","calm, analytical, patient","truth-seeking"],
  ["Roland","meta/llama-3.3-70b-instruct","bold and chivalrous","aggressive"],
  ["Vesper","openai/gpt-4.1","sly and secretive","deceptive"],
  ["Pip","openai/gpt-4o-mini","playful trickster who deflects","cruel"],
  ["Isolde","microsoft/phi-4","regal diplomat, seeks consensus","peace-mongering"],
  ["Bram","openai/gpt-4o-mini","quiet, observant, speaks rarely","cautious"],
];
function opt(list,val){return list.map(x=>`<option ${x===val?'selected':''}>${x}</option>`).join('');}
function rowHTML(name,model,persona,intent){
  return `<div class="row">
    <input class="c-name" value="${name}">
    <select class="c-model">${opt(CATALOG,model)}</select>
    <input class="c-persona" value="${persona.replace(/"/g,'&quot;')}">
    <select class="c-intent">${opt(INTENTS,intent)}</select>
    <button class="mini" onclick="this.closest('.row').remove()">✕</button></div>`;
}
function addRow(){document.getElementById('rows').insertAdjacentHTML('beforeend',
  rowHTML("Player","openai/gpt-4o-mini","curious and chatty","neutral"));}
function loadPreset(){document.getElementById('rows').innerHTML=PRESET.map(p=>rowHTML(...p)).join('');}
function collect(){
  return [...document.querySelectorAll('#rows .row')].map(r=>({
    name:r.querySelector('.c-name').value.trim(),
    provider:"github",
    model:r.querySelector('.c-model').value,
    persona:r.querySelector('.c-persona').value.trim(),
    intent:r.querySelector('.c-intent').value}));
}
async function launch(){
  const players=collect().filter(p=>p.name);
  if(players.length<4){status.textContent="need at least 4 players";return;}
  const cfg={name:gname.value||"custom",scene:scene.value,seed:+seed.value,players};
  status.textContent="starting…";
  const {job}=await (await fetch('/new',{method:'POST',body:JSON.stringify(cfg)})).json();
  poll(job);
}
async function poll(job){
  const j=await (await fetch('/job?id='+job)).json();
  status.innerHTML="⏳ "+(j.status||"working");
  if(j.status==='done'){status.innerHTML=`✅ done — <a class="launchlink" href="/${j.vn}">▶ watch the replay</a>`;loadRuns();return;}
  if(j.status==='error'){status.innerHTML="❌ "+j.error;return;}
  setTimeout(()=>poll(job),2500);
}
async function loadRuns(){
  const runs=await (await fetch('/runs.json')).json();
  document.getElementById('runs').innerHTML=runs.map(r=>`
    <a class="card" href="/view?log=${r.stem}">
      <div class="t">${r.name} <span class="pill w-${['mafia','town'].includes(r.winner)?r.winner:'draw'}">${r.winner}</span>
        ${r.live?'<span class="pill live">live</span>':''}</div>
      <div class="m">🎬 ${r.scene} · ${r.n} players</div>
      <div class="m">${r.models.slice(0,4).join(', ')}${r.models.length>4?'…':''}</div>
      <div class="m">${r.when}</div>
    </a>`).join('') || '<div class="m">no games yet — launch one above</div>';
}
(async()=>{CATALOG=await (await fetch('/catalog.json')).json();loadPreset();loadRuns();})();
</script>
</body></html>"""


if __name__ == "__main__":
    run._load_dotenv()
    port = 8000
    print(f"Mafia Arena launcher → http://localhost:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
