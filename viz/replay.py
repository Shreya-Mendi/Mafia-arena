"""Render a saved game into a self-contained, watchable HTML replay.

The layout borrows from the good social-deduction interfaces: a circular town
square (clocktower.online), an explicit day/night ambience shift (Town of Salem),
and a "grimoire" overlay that reveals the hidden information — here, each model's
private reasoning.

Usage:
    python -m viz.replay logs/personas10_....json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Placeholder substitution (not str.format) so CSS/JS braces stay readable.
_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Town Square — __TITLE__</title>
<style>
  :root{
    --ink:#eef2f8; --dim:#93a1b5; --edge:rgba(255,255,255,.10);
    --maf:#f0555a; --doc:#4f8ff7; --sher:#f2c14b; --vil:#54c26a; --acc:#b39dfb;
    --amb:#f2c14b; --bg1:#241d13; --bg2:#0c0a07; --felt1:#3b2f1d; --felt2:#1a1510;
    --speed:1100ms;
  }
  body[data-phase="night"]{
    --amb:#6f9dff; --bg1:#141c33; --bg2:#05070e; --felt1:#1b2440; --felt2:#0b1020;
  }
  *{box-sizing:border-box}
  html,body{height:100%}
  body{margin:0;color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,
       "Segoe UI",Roboto,sans-serif;background:#06080d;overflow:hidden;
       transition:--amb 1s}
  .app{display:grid;grid-template-columns:1fr 300px;grid-template-rows:1fr auto;
       height:100vh}

  /* ---------- stage ---------- */
  #stage{position:relative;overflow:hidden;
         background:radial-gradient(circle at 50% 45%,var(--bg1),var(--bg2) 70%);
         transition:background 1.2s ease}
  #stage::after{content:"";position:absolute;inset:0;pointer-events:none;
         box-shadow:inset 0 0 180px 40px rgba(0,0,0,.55)}
  #ring{position:absolute;inset:0;margin:auto}
  svg#links{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;
            overflow:visible}

  /* ---------- table felt ---------- */
  #felt{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
        border-radius:50%;
        background:radial-gradient(circle at 50% 40%,var(--felt1),var(--felt2));
        box-shadow:0 0 90px 10px color-mix(in srgb,var(--amb) 22%,transparent),
                   inset 0 0 60px rgba(0,0,0,.6);
        border:1px solid var(--edge);transition:background 1.2s,box-shadow 1.2s}
  #center{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
          width:min(46%,340px);text-align:center;z-index:3}
  #orb{font-size:40px;line-height:1;filter:drop-shadow(0 0 14px var(--amb));
       transition:transform .6s}
  #phase{margin-top:4px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;
         font-size:12px;color:var(--amb)}
  #caption{margin-top:12px;min-height:74px;padding:10px 12px;border-radius:12px;
           background:rgba(0,0,0,.42);border:1px solid var(--edge);
           backdrop-filter:blur(6px);opacity:0;transition:opacity .25s}
  #caption.on{opacity:1}
  #capwho{font-weight:700;font-size:13px;color:var(--amb)}
  #capsay{font-size:14px;margin-top:2px}
  #capthink{margin-top:7px;font-size:12px;color:var(--dim);text-align:left;
            border-left:2px solid var(--acc);padding-left:8px;white-space:pre-wrap;
            display:none;max-height:88px;overflow:auto}
  body.grimoire #capthink{display:block}

  /* ---------- seats ---------- */
  .seat{position:absolute;transform:translate(-50%,-50%);width:104px;
        text-align:center;z-index:4;transition:opacity .5s,filter .5s}
  .av{width:60px;height:60px;margin:0 auto;border-radius:50%;display:grid;
      place-items:center;font-weight:700;font-size:20px;position:relative;
      background:linear-gradient(160deg,#2b3242,#161b26);
      border:2px solid var(--edge);transition:box-shadow .3s,border-color .3s}
  .seat[data-role="mafia"]   .av{border-color:var(--maf)}
  .seat[data-role="doctor"]  .av{border-color:var(--doc)}
  .seat[data-role="sheriff"] .av{border-color:var(--sher)}
  .seat[data-role="villager"] .av{border-color:var(--vil)}
  body:not(.roles) .seat .av{border-color:var(--edge)}
  body:not(.roles) .token{display:none}
  .token{position:absolute;right:-4px;bottom:-4px;width:22px;height:22px;
         border-radius:50%;display:grid;place-items:center;font-size:11px;
         background:#0e1219;border:1px solid var(--edge)}
  .nm{margin-top:6px;font-weight:600;font-size:13px}
  .ps{font-size:10.5px;color:var(--dim);line-height:1.25;margin-top:1px;
      display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;
      overflow:hidden}
  .seat.speaking .av{box-shadow:0 0 0 3px color-mix(in srgb,var(--amb) 70%,transparent),
                     0 0 34px 6px color-mix(in srgb,var(--amb) 45%,transparent)}
  .seat.speaking{z-index:6}
  .seat.dead{opacity:.32;filter:grayscale(1)}
  .seat.dead .av::after{content:"💀";position:absolute;inset:0;display:grid;
        place-items:center;font-size:26px;background:rgba(0,0,0,.45);border-radius:50%}
  .seat.flash .av{animation:flash .7s ease}
  @keyframes flash{0%,100%{box-shadow:none}
    50%{box-shadow:0 0 0 6px rgba(240,85,90,.55),0 0 40px 10px rgba(240,85,90,.5)}}

  /* ---------- log ---------- */
  aside{border-left:1px solid var(--edge);background:#080b11;overflow:auto;padding:14px}
  aside h2{font-size:11px;letter-spacing:.14em;text-transform:uppercase;
           color:var(--dim);margin:0 0 10px}
  .li{padding:7px 9px;border-radius:9px;margin-bottom:6px;font-size:12.5px;
      background:#0e131c;border:1px solid var(--edge);animation:in .3s}
  @keyframes in{from{opacity:0;transform:translateY(5px)}}
  .li b{color:var(--amb)}
  .li.kill{border-color:rgba(240,85,90,.5)} .li.elim{border-color:rgba(242,193,75,.5)}
  .li.day{background:transparent;border:0;border-top:1px solid var(--edge);
          border-radius:0;color:var(--dim);text-align:center;font-size:10.5px;
          letter-spacing:.12em;text-transform:uppercase;margin:12px 0 8px;padding:8px 0 0}
  .li .th{color:var(--dim);border-left:2px solid var(--acc);padding-left:7px;
          margin-top:5px;display:none;white-space:pre-wrap}
  body.grimoire .li .th{display:block}

  /* ---------- controls ---------- */
  .bar{grid-column:1/-1;display:flex;gap:10px;align-items:center;padding:10px 16px;
       border-top:1px solid var(--edge);background:#080b11}
  button{background:#141a25;color:var(--ink);border:1px solid var(--edge);
         padding:7px 13px;border-radius:9px;cursor:pointer;font-size:13px}
  button:hover{border-color:var(--acc)} button.pri{background:var(--acc);color:#12101d;
         border-color:var(--acc);font-weight:600}
  label{font-size:12.5px;color:var(--dim);cursor:pointer;user-select:none;
        display:flex;gap:5px;align-items:center}
  .badge{padding:3px 10px;border-radius:999px;font-weight:700;font-size:12px}
  .win-mafia{background:rgba(240,85,90,.16);color:var(--maf)}
  .win-town{background:rgba(84,194,106,.16);color:var(--vil)}
  .win-draw{background:rgba(147,161,181,.16);color:var(--dim)}
  .sp{margin-left:auto;color:var(--dim);font-size:12px}
</style></head>
<body data-phase="day" class="roles">
<div class="app">
  <div id="stage">
    <div id="ring">
      <div id="felt"></div>
      <svg id="links"></svg>
      <div id="center">
        <div id="orb">☀️</div>
        <div id="phase">Day 1</div>
        <div id="caption">
          <div id="capwho"></div><div id="capsay"></div><div id="capthink"></div>
        </div>
      </div>
    </div>
  </div>
  <aside><h2>Chronicle</h2><div id="log"></div></aside>
  <div class="bar">
    <button id="restart">⏮</button>
    <button id="step">Step ▶</button>
    <button id="play" class="pri">Play ⏵</button>
    <label><input type="checkbox" id="grim"> grimoire (private reasoning)</label>
    <label><input type="checkbox" id="rolesTog" checked> reveal roles</label>
    <label>speed <input id="speed" type="range" min="250" max="2200" value="1100"
           style="width:90px"></label>
    <span class="sp"><span id="winbadge" class="badge"></span> <span id="prog"></span></span>
  </div>
</div>
<script>
const DATA = __DATA__;
const setup = DATA.setup, events = DATA.events;
const TOKEN = {mafia:"🔪", doctor:"🩺", sheriff:"🔎", villager:"🌾"};
const ring=document.getElementById('ring'), links=document.getElementById('links');
const felt=document.getElementById('felt'), logEl=document.getElementById('log');
const pos={}, seatEl={};
let idx=0, timer=null, speed=1100;

/* ---------- build + layout the round table ---------- */
function build(){
  document.querySelectorAll('.seat').forEach(e=>e.remove());
  setup.forEach(p=>{
    const d=document.createElement('div');
    d.className='seat'; d.dataset.role=p.role; d.dataset.name=p.name;
    d.innerHTML=`<div class="av">${p.name[0]}<span class="token">${TOKEN[p.role]||"?"}</span></div>
                 <div class="nm">${p.name}</div><div class="ps">${p.persona||""}</div>`;
    ring.appendChild(d); seatEl[p.name]=d;
  });
  layout();
}
function layout(){
  const w=ring.clientWidth, h=ring.clientHeight, n=setup.length;
  const R=Math.min(w,h)*0.38, cx=w/2, cy=h/2;
  felt.style.width=felt.style.height=(R*1.42)+'px';
  links.setAttribute('viewBox',`0 0 ${w} ${h}`);
  setup.forEach((p,i)=>{
    const a=-Math.PI/2 + i*2*Math.PI/n;
    const x=cx+R*Math.cos(a), y=cy+R*Math.sin(a);
    pos[p.name]={x,y};
    const el=seatEl[p.name];
    el.style.left=x+'px'; el.style.top=y+'px';
  });
}
addEventListener('resize',layout);

/* ---------- visual primitives ---------- */
function setPhase(kind,num){
  document.body.dataset.phase=kind;
  document.getElementById('orb').textContent = kind==='night'?'🌙':'☀️';
  document.getElementById('phase').textContent=(kind==='night'?'Night ':'Day ')+num;
  clearArrows();
}
function clearArrows(){ links.innerHTML=''; }
function arrow(from,to,color,dash){
  const a=pos[from], b=pos[to]; if(!a||!b) return;
  const l=document.createElementNS('http://www.w3.org/2000/svg','line');
  // stop short of the avatar so the line doesn't run under it
  const dx=b.x-a.x, dy=b.y-a.y, len=Math.hypot(dx,dy)||1, pad=36;
  l.setAttribute('x1',a.x+dx/len*pad); l.setAttribute('y1',a.y+dy/len*pad);
  l.setAttribute('x2',b.x-dx/len*pad); l.setAttribute('y2',b.y-dy/len*pad);
  l.setAttribute('stroke',color); l.setAttribute('stroke-width','2');
  l.setAttribute('opacity','.85'); l.setAttribute('stroke-linecap','round');
  if(dash) l.setAttribute('stroke-dasharray','5 5');
  l.style.strokeDasharray=l.style.strokeDasharray||'';
  links.appendChild(l);
  const d=document.createElementNS('http://www.w3.org/2000/svg','circle');
  d.setAttribute('cx',b.x-dx/len*pad); d.setAttribute('cy',b.y-dy/len*pad);
  d.setAttribute('r','3.5'); d.setAttribute('fill',color); links.appendChild(d);
}
function speak(name,say,priv){
  document.querySelectorAll('.seat.speaking').forEach(e=>e.classList.remove('speaking'));
  if(name&&seatEl[name]) seatEl[name].classList.add('speaking');
  const c=document.getElementById('caption');
  document.getElementById('capwho').textContent=name||'';
  document.getElementById('capsay').textContent=say||'';
  document.getElementById('capthink').textContent=priv?('🧠 '+priv):'';
  c.classList.toggle('on', !!(name||say));
}
function die(name){ const s=seatEl[name]; if(s){s.classList.add('flash');
  setTimeout(()=>s.classList.add('dead'),450);} }
function log(html,cls){
  const d=document.createElement('div'); d.className='li '+(cls||'');
  d.innerHTML=html; logEl.appendChild(d); d.scrollIntoView({block:'end'});
}
const think=p=>p?`<div class="th">🧠 ${p}</div>`:'';

/* ---------- playback ---------- */
function render(ev){
  switch(ev.type){
    case 'phase':
      setPhase(ev.phase, ev.phase==='night'?ev.night:ev.day);
      log(ev.phase==='night'?('🌙 Night '+ev.night):('☀️ Day '+ev.day),'day');
      speak(null,null,null); return true;
    case 'statement':
      speak(ev.actor, '“'+ev.public+'”', ev.private);
      if(ev.suspect) arrow(ev.actor, ev.suspect, 'rgba(147,161,181,.55)', true);
      log(`<b>${ev.actor}</b>: “${ev.public}”${think(ev.private)}`); return true;
    case 'vote':
      speak(ev.actor, '🗳️ votes '+ev.target, ev.private);
      arrow(ev.actor, ev.target, 'var(--sher)');
      log(`<b>${ev.actor}</b> 🗳️ → ${ev.target}${think(ev.private)}`); return true;
    case 'night_action':
      speak(ev.actor, (ev.action==='kill'?'🔪 targets ':'🩺 protects ')+ev.target, ev.private);
      arrow(ev.actor, ev.target, ev.action==='kill'?'var(--maf)':'var(--doc)');
      log(`<b>${ev.actor}</b> (${ev.role}) ${ev.action} → ${ev.target}${think(ev.private)}`);
      return true;
    case 'investigate':
      speak(ev.actor, '🔎 investigates '+ev.target+' → '+ev.result, ev.private);
      arrow(ev.actor, ev.target, 'var(--sher)', true);
      log(`<b>${ev.actor}</b> 🔎 ${ev.target}: <b>${ev.result}</b>${think(ev.private)}`);
      return true;
    case 'death':
      speak(null,null,null); die(ev.target);
      log(`💀 <b>${ev.target}</b> killed in the night (was ${ev.role})`,'kill'); return true;
    case 'rescue':
      log(`🛡️ the doctor saved <b>${ev.target}</b>`); return true;
    case 'elimination': {
      die(ev.target);
      const t=Object.entries(ev.tally||{}).map(([k,v])=>`${k}:${v}`).join('  ');
      speak(null,null,null);
      log(`⚖️ <b>${ev.target}</b> voted out (was ${ev.role})<div class="th" style="display:block;border-color:var(--sher)">${t}</div>`,'elim');
      return true; }
    case 'game_over':
      speak('🏁 '+ev.winner.toUpperCase()+' wins',
            'Survivors: '+((ev.survivors||[]).join(', ')||'none'), null);
      clearArrows();
      log(`🏁 <b>${ev.winner.toUpperCase()} wins</b> — survivors: ${(ev.survivors||[]).join(', ')||'none'}`,'elim');
      return true;
  }
  return false;
}
function step(){
  while(idx<events.length){
    const shown=render(events[idx]); idx++;
    document.getElementById('prog').textContent=idx+' / '+events.length;
    if(shown) return true;
  }
  if(timer){clearInterval(timer);timer=null;document.getElementById('play').textContent='Play ⏵';}
  return false;
}
function reset(){
  idx=0; logEl.innerHTML=''; clearArrows(); speak(null,null,null);
  document.body.dataset.phase='day'; build();
}
document.getElementById('step').onclick=step;
document.getElementById('restart').onclick=reset;
document.getElementById('play').onclick=e=>{
  if(timer){clearInterval(timer);timer=null;e.target.textContent='Play ⏵';return;}
  e.target.textContent='Pause ⏸';
  timer=setInterval(()=>{ if(!step()){clearInterval(timer);timer=null;
    e.target.textContent='Play ⏵';} }, speed);
};
document.getElementById('speed').oninput=e=>{
  speed=+e.target.value;
  if(timer){clearInterval(timer);timer=setInterval(()=>{if(!step()){clearInterval(timer);timer=null;}},speed);}
};
document.getElementById('grim').onchange=e=>
  document.body.classList.toggle('grimoire',e.target.checked);
document.getElementById('rolesTog').onchange=e=>
  document.body.classList.toggle('roles',e.target.checked);

const wb=document.getElementById('winbadge');
wb.textContent=DATA.winner.toUpperCase()+' WINS';
wb.className='badge win-'+(['mafia','town'].includes(DATA.winner)?DATA.winner:'draw');
reset();
</script>
</body></html>"""


def render(result: dict, out_path: Path | None = None) -> Path:
    title = result.get("config_name", "game")
    html = (_TEMPLATE
            .replace("__TITLE__", title)
            .replace("__DATA__", json.dumps(result)))
    out_path = out_path or Path(f"{title}_replay.html")
    out_path.write_text(html)
    return out_path


def main(argv):
    src = Path(argv[1])
    result = json.loads(src.read_text())
    out = render(result, src.with_suffix(".html"))
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv)
