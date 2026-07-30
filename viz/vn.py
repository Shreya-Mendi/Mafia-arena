"""Visual-novel spectator view, styled after messenger.abeto.co.

The abeto look is an inked 2D visual novel: one speaker on screen, an inked
painterly background, a colour-graded/paper-grain overlay, and — the signature —
a blue blocky name-tag above a white hand-lettered dialogue box with an advance
corner. This renders a game log in that format: current speaker shown large, all
players as a roster strip, each line delivered through the abeto dialogue box.

Honest limitation: the real site uses hand-drawn anime character art. These
characters are procedural inked/cel-shaded approximations. Drop a `"portrait"`
image path into a player's config to use real art instead.

    python -m viz.vn logs/castle_night_....json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .avatars import avatar_map
from .portraits import portrait_map

_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ — Messenger: Mafia</title>
<style>
  /* abeto-ish palette: muted teal + cream + ink */
  :root{--ink:#2f3b3a;--line:#33403f;--cream:#fbf6ea;--tag:#7fb4d6;--tagline:#2f6d92;
        --paper:#eae0cc;--speed:1200ms}
  *{box-sizing:border-box}
  html,body{height:100%;margin:0}
  body{background:#0c1413;overflow:hidden;color:var(--ink);
       font-family:"Chalkboard SE","Comic Sans MS",system-ui,sans-serif}
  .stage{position:relative;height:100vh;display:flex;flex-direction:column}
  #view{position:relative;flex:1;overflow:hidden}
  #bg{position:absolute;inset:0;width:100%;height:100%}
  /* overlays that sell the print/illustration feel */
  #grain{position:absolute;inset:0;pointer-events:none;opacity:.5;mix-blend-mode:multiply}
  #grade{position:absolute;inset:0;pointer-events:none;
    background:radial-gradient(120% 90% at 50% 42%,transparent 55%,rgba(20,40,45,.34)),
               linear-gradient(180deg,rgba(255,240,200,.10),rgba(30,60,70,.16));
    mix-blend-mode:multiply}

  /* roster strip */
  #roster{position:absolute;top:14px;left:0;right:0;display:flex;gap:8px;justify-content:center;
          flex-wrap:wrap;z-index:6;padding:0 14px}
  .ro{width:52px;text-align:center;filter:drop-shadow(0 2px 0 rgba(0,0,0,.15))}
  .ro svg{display:block}
  .ro .rn{font-size:10px;font-weight:700;color:#20302f;background:rgba(251,246,234,.82);
          border:2px solid var(--line);border-radius:8px;padding:0 4px;margin-top:-4px;
          display:inline-block;line-height:1.4}
  .ro.dead{opacity:.4;filter:grayscale(1)}
  .ro.active{transform:translateY(2px) scale(1.12)}
  .ro.active .rn{background:var(--tag);color:#fff;border-color:var(--tagline)}

  /* big speaker */
  #speaker{position:absolute;left:50%;bottom:120px;transform:translateX(-50%);
           z-index:5;transition:opacity .3s}
  #speaker svg{display:block;filter:drop-shadow(0 12px 0 rgba(20,40,40,.12))}
  /* Open Peeps wrappers */
  .peep{display:inline-block}
  .peep svg{width:100%;height:auto;display:block}
  .peep.port img{width:100%;height:auto;display:block;border-radius:18px;
    border:3px solid var(--line);box-shadow:4px 5px 0 rgba(20,40,40,.22)}
  .ro .peep.port img{border-radius:50%;border-width:2px;box-shadow:none}
  #speaker .peep{width:360px;filter:drop-shadow(0 10px 0 rgba(20,40,40,.14))}
  #speaker .peep.port{width:300px}
  .ro .peep{width:56px}
  .ro.dead .peep,.ro.dead svg{filter:grayscale(1)}
  #speaker.gone{filter:grayscale(1) opacity(.6)}
  #speaker.enter{animation:pop .35s cubic-bezier(.2,1.5,.4,1)}
  @keyframes pop{from{opacity:0;transform:translateX(-50%) translateY(16px)}}

  /* phase pill */
  #phase{position:absolute;top:52px;right:16px;z-index:7;background:var(--cream);
    border:3px solid var(--line);border-radius:14px;padding:5px 14px;font-weight:800;
    box-shadow:4px 4px 0 rgba(30,50,50,.18);font-size:14px}

  /* THE abeto dialogue box */
  #dlg{position:absolute;left:24px;right:24px;bottom:22px;z-index:9;max-width:1000px;
       margin:0 auto}
  #nametag{display:inline-block;background:var(--tag);color:#fff;border:3px solid var(--tagline);
    border-radius:11px;padding:3px 16px 4px;font-weight:800;letter-spacing:.06em;
    font-family:"Courier New",monospace;text-transform:none;font-size:15px;
    box-shadow:3px 3px 0 rgba(30,60,80,.25);position:relative;left:26px;bottom:-8px;z-index:2}
  #box{background:#fdfaf3;border:3px solid var(--line);border-radius:16px;
    box-shadow:5px 6px 0 rgba(30,50,50,.20);padding:20px 26px 22px;position:relative;min-height:92px}
  #say{font-size:20px;line-height:1.5;letter-spacing:.02em;color:#26302f;
    text-transform:uppercase;font-family:"Bradley Hand","Chalkboard SE","Comic Sans MS",cursive;
    font-weight:700}
  #think{margin-top:10px;font-size:15px;color:#7a6a55;font-style:italic;display:none;
    border-top:2px dashed #d9cdb4;padding-top:8px;text-transform:none;
    font-family:"Chalkboard SE","Comic Sans MS",cursive}
  body.grimoire #think{display:block}
  #adv{position:absolute;right:12px;bottom:10px;width:26px;height:26px;background:#fff;
    border:3px solid var(--line);border-radius:6px;display:grid;place-items:center;
    animation:nudge 1s ease-in-out infinite}
  #adv::after{content:"";border:6px solid transparent;border-left-color:var(--tagline);
    margin-left:3px}
  @keyframes nudge{50%{transform:translateY(-3px)}}
  #caret{display:inline-block;width:9px;height:22px;background:#26302f;margin-left:2px;
    vertical-align:-3px;animation:blink .7s steps(1) infinite}
  @keyframes blink{50%{opacity:0}}

  /* controls */
  .bar{display:flex;gap:10px;align-items:center;padding:11px 18px;background:#141d1c;
       border-top:3px solid #0a1211;z-index:12}
  button{background:var(--cream);border:3px solid var(--line);color:var(--ink);font-weight:800;
    padding:7px 15px;border-radius:11px;cursor:pointer;font-size:14px;
    box-shadow:3px 3px 0 rgba(20,40,40,.35);font-family:inherit}
  button:active{transform:translate(2px,2px);box-shadow:1px 1px 0 rgba(20,40,40,.35)}
  button.pri{background:var(--tag);color:#fff;border-color:var(--tagline)}
  label{font-size:13px;color:#cfe0dd;display:flex;gap:5px;align-items:center;font-weight:700}
  .sp{margin-left:auto;color:#8fa6a3;font-size:12px;font-weight:700}
</style></head>
<body data-scene="castle" data-phase="day">
<div class="stage">
  <div id="view">
    <svg id="bg" viewBox="0 0 1000 620" preserveAspectRatio="xMidYMid slice"></svg>
    <svg id="grain" viewBox="0 0 200 200" preserveAspectRatio="none">
      <filter id="gr"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch"/>
        <feColorMatrix type="saturate" values="0"/></filter>
      <rect width="200" height="200" filter="url(#gr)" opacity="0.5"/></svg>
    <div id="grade"></div>
    <div id="roster"></div>
    <div id="phase">☀️ Day 1</div>
    <div id="speaker"></div>
    <div id="dlg">
      <div id="nametag">messenger</div>
      <div id="box"><div id="say"></div><div id="think"></div><div id="adv"></div></div>
    </div>
  </div>
  <div class="bar">
    <button id="restart">⏮</button>
    <button id="step">Next ▶</button>
    <button id="play" class="pri">Play ⏵</button>
    <label><input type="checkbox" id="grim"> inner thoughts 💭</label>
    <label>speed <input id="speed" type="range" min="400" max="2600" value="1200" style="width:80px"></label>
    <span class="sp" id="prog"></span>
  </div>
</div>
<script>
const DATA=__DATA__, setup=DATA.setup, events=DATA.events;
const scene=DATA.scene||'castle';
const AV=DATA.avatars||{};               // name -> inline DiceBear SVG
const PORT=DATA.portraits||{};           // name -> Ghibli portrait data URI
document.body.dataset.scene=scene;
const byName=Object.fromEntries(setup.map(p=>[p.name,p]));

// Prefer Ghibli portrait > DiceBear avatar > procedural inked character.
function peep(p,big,expr){
  if(PORT[p.name]) return `<div class="peep port"><img src="${PORT[p.name]}" alt="${p.name}"></div>`;
  if(AV[p.name]) return `<div class="peep">${AV[p.name]}</div>`;
  return charSVG(p,big,expr);
}

/* ---------- inked, cel-shaded character (approximation) ---------- */
function shade(hex,a){const n=parseInt(hex.slice(1),16);let r=(n>>16)+a,g=((n>>8)&255)+a,b=(n&255)+a;
  const c=v=>Math.max(0,Math.min(255,v));return '#'+((c(r)<<16)|(c(g)<<8)|c(b)).toString(16).padStart(6,'0');}
const HATS={
  wizard:c=>`<path d="M70 6 L44 62 L96 62 Z" fill="#6b4bc9" stroke="#26203f" stroke-width="4" stroke-linejoin="round"/>
     <path d="M70 22 l4 8 9 1 -7 6 3 9 -9 -5 -9 5 3 -9 -7 -6 9 -1z" fill="#ffe27a" stroke="#26203f" stroke-width="2"/>`,
  knight:c=>`<path d="M46 40 q24 -26 48 0 v16 h-48z" fill="#cdd6df" stroke="#33414d" stroke-width="4" stroke-linejoin="round"/>
     <rect x="62" y="20" width="16" height="8" rx="3" fill="#e05c5c" stroke="#33414d" stroke-width="3"/>`,
  vampire:c=>`<path d="M40 48 q30 -32 60 0 q-15 -10 -30 4 q-15 -14 -30 -4z" fill="#241826" stroke="#120a14" stroke-width="4" stroke-linejoin="round"/>`,
  jester:c=>`<path d="M50 46 q-10 -34 -20 -28 q4 8 8 14 q-12 0 -8 10z" fill="#e0556f" stroke="#2b2331" stroke-width="3.5"/>
     <path d="M90 46 q10 -34 20 -28 q-4 8 -8 14 q12 0 8 10z" fill="#3d9bf2" stroke="#2b2331" stroke-width="3.5"/>
     <path d="M58 46 q12 -34 24 0z" fill="#f2c14b" stroke="#2b2331" stroke-width="3.5"/>`,
  queen:c=>`<path d="M48 46 l0 -20 11 11 11 -16 11 16 11 -11 0 20z" fill="#f2c94c" stroke="#7a5a12" stroke-width="4" stroke-linejoin="round"/>
     <circle cx="70" cy="26" r="3" fill="#e0568a" stroke="#7a5a12" stroke-width="2"/>`,
  monk:c=>`<path d="M36 58 q0 -44 34 -44 q34 0 34 44 q-34 -18 -68 0z" fill="#8a5a34" stroke="#4a2f1c" stroke-width="4" stroke-linejoin="round"/>`,
  ranger:c=>`<path d="M42 48 q28 -22 56 0 q-28 -8 -56 0z" fill="#3f7d4a" stroke="#213f28" stroke-width="4" stroke-linejoin="round"/>
     <path d="M96 40 q22 -12 26 2 q-16 -2 -26 4z" fill="#c0563d" stroke="#213f28" stroke-width="3"/>`,
  bard:c=>`<path d="M40 50 q30 -26 60 0 q-8 -12 -30 -12 q-22 0 -30 12z" fill="#c96fae" stroke="#4a2540" stroke-width="4" stroke-linejoin="round"/>
     <path d="M98 44 q22 -16 26 0 q-15 -3 -26 6z" fill="#f2e05c" stroke="#4a2540" stroke-width="3"/>`,
  default:c=>``
};
function charSVG(p,big,expr){
  const s=big?1:0.55, W=150*s, H=190*s;
  const c=p.color||'#c98bd6', dk=shade(c,-40), sh=shade(c,-22);
  const dead=expr==='dead';
  const eyes=dead
    ? `<path d="M56 96 l9 9 M65 96 l-9 9 M84 96 l9 9 M93 96 l-9 9" stroke="#2b3433" stroke-width="3.4" stroke-linecap="round"/>`
    : `<circle cx="60" cy="98" r="8.5" fill="#fff" stroke="#2b3433" stroke-width="3"/>
       <circle cx="86" cy="98" r="8.5" fill="#fff" stroke="#2b3433" stroke-width="3"/>
       <circle cx="${expr==='speak'?62:60}" cy="100" r="3.6" fill="#2b3433"/>
       <circle cx="${expr==='speak'?88:86}" cy="100" r="3.6" fill="#2b3433"/>
       <path d="M44 112 q6 4 12 0 M84 112 q6 4 12 0" fill="#ff9bb0" opacity=".5" stroke="none"/>`;
  const mouth=dead?'' : (expr==='speak'
     ? '<path d="M62 116 q10 12 20 0 q-10 4 -20 0z" fill="#7a2f45" stroke="#2b3433" stroke-width="2.5" stroke-linejoin="round"/>'
     : '<path d="M62 116 q10 8 20 0" fill="none" stroke="#2b3433" stroke-width="3.2" stroke-linecap="round"/>');
  return `<svg width="${W}" height="${H}" viewBox="0 0 150 190">
    <ellipse cx="75" cy="182" rx="40" ry="7" fill="rgba(20,40,40,.18)" stroke="none"/>
    <path d="M75 46 q54 0 54 80 q0 46 -54 46 q-54 0 -54 -46 q0 -80 54 -80z"
          fill="${c}" stroke="#2b3433" stroke-width="4.5" stroke-linejoin="round"/>
    <path d="M110 92 q10 34 -8 58 q22 -20 16 -58z" fill="${sh}" stroke="none" opacity=".8"/>
    ${eyes}${mouth}
    ${(HATS[p.costume]||HATS.default)(c)}
  </svg>`;
}

/* ---------- inked scenery ---------- */
function stars(n){let s='';for(let i=0;i<n;i++)s+=`<circle cx="${(Math.random()*1000)|0}" cy="${(Math.random()*250)|0}" r="${(Math.random()*1.6+.5).toFixed(1)}" fill="#fdf3d8" opacity="${(Math.random()*.6+.3).toFixed(2)}"/>`;return s;}
const SC={
 castle:n=>`<defs><linearGradient id="sk" x1="0" y1="0" x2="0" y2="1">
     <stop offset="0" stop-color="${n?'#26314a':'#8fd0d6'}"/><stop offset="1" stop-color="${n?'#4a5a74':'#c7ece6'}"/></linearGradient></defs>
   <rect width="1000" height="620" fill="url(#sk)"/>${n?stars(70):'<circle cx="835" cy="120" r="46" fill="#fef3cf" stroke="#e7d59a" stroke-width="3"/>'}
   <g stroke="#2f3b3a" stroke-width="4" stroke-linejoin="round" fill="${n?'#495a6b':'#b9c3c0'}">
     <path d="M110 440 v-190 h130 v190z"/><path d="M760 450 v-220 h130 v220z"/>
     <path d="M110 250 h130 v-18 h-18 v-12 h-18 v12 h-22 v-12 h-18 v12 h-18 v-12 h-18z"/>
     <path d="M760 230 h130 v-18 h-18 v-12 h-18 v12 h-22 v-12 h-18 v12 h-18 v-12 h-18z"/></g>
   <g fill="${n?'#ffd66b':'#7a8a86'}" stroke="#2f3b3a" stroke-width="3"><rect x="160" y="300" width="18" height="26" rx="4"/><rect x="805" y="288" width="18" height="26" rx="4"/></g>
   <path d="M0 452 q250 -34 500 0 t500 0 v168 H0z" fill="${n?'#3c5a3f':'#79b56a'}" stroke="#2f3b3a" stroke-width="4"/>`,
 beach:n=>`<defs><linearGradient id="sk" x1="0" y1="0" x2="0" y2="1">
     <stop offset="0" stop-color="${n?'#243a5c':'#ffd8a0'}"/><stop offset="1" stop-color="${n?'#3f5f80':'#ffe9c6'}"/></linearGradient></defs>
   <rect width="1000" height="620" fill="url(#sk)"/>${n?stars(60):'<circle cx="500" cy="150" r="58" fill="#fff1c0" stroke="#f2dca0" stroke-width="3"/>'}
   <path d="M0 300 h1000 v130 H0z" fill="${n?'#2f6d86':'#5cc0d4'}"/>
   <path d="M0 330 q125 -16 250 0 t250 0 t250 0 t250 0 v22 H0z" fill="#ffffff" opacity=".45" stroke="none"/>
   <path d="M0 420 q500 -30 1000 0 v200 H0z" fill="${n?'#c9b083':'#f2ddaa'}" stroke="#2f3b3a" stroke-width="4"/>
   <g transform="translate(130,300)"><path d="M-7 0 h14 v150 h-14z" fill="#9a6b3f" stroke="#3a2618" stroke-width="4"/>
     <g fill="${n?'#2f7d54':'#3fae6a'}" stroke="#213f28" stroke-width="4" stroke-linejoin="round">
     <path d="M0 -6 q-52 -12 -70 8 q40 -6 70 4z"/><path d="M0 -6 q52 -12 70 8 q-40 -6 -70 4z"/><path d="M0 -26 q-14 40 0 60 q14 -20 0 -60z"/></g></g>`,
 forest:n=>`<defs><linearGradient id="sk" x1="0" y1="0" x2="0" y2="1">
     <stop offset="0" stop-color="${n?'#1f2b3a':'#bfe3d0'}"/><stop offset="1" stop-color="${n?'#37485c':'#e6f2df'}"/></linearGradient></defs>
   <rect width="1000" height="620" fill="url(#sk)"/>${n?stars(60):''}
   <g fill="${n?'#274031':'#5a9e6a'}" stroke="#213325" stroke-width="4"><path d="M120 470 q-80 -230 0 -300 q80 70 0 300z"/><path d="M880 470 q-80 -230 0 -300 q80 70 0 300z"/>
     <path d="M330 490 q-60 -180 0 -240 q60 60 0 240z"/><path d="M680 490 q-60 -180 0 -240 q60 60 0 240z"/></g>
   <path d="M0 452 q500 -24 1000 0 v168 H0z" fill="${n?'#33452e':'#7bb267'}" stroke="#2f3b3a" stroke-width="4"/>`
};
function paintBG(night){document.getElementById('bg').innerHTML=(SC[scene]||SC.castle)(night);}

/* ---------- roster ---------- */
const roEl={};
function buildRoster(){const r=document.getElementById('roster');r.innerHTML='';
  setup.forEach(p=>{const d=document.createElement('div');d.className='ro';d.dataset.name=p.name;
    d.innerHTML=peep(p,false,'idle')+`<div class="rn">${p.name}</div>`;
    r.appendChild(d);roEl[p.name]=d;});}
function setActive(name){Object.values(roEl).forEach(e=>e.classList.remove('active'));
  if(roEl[name])roEl[name].classList.add('active');}
function kill(name){if(roEl[name]) roEl[name].classList.add('dead');}

/* ---------- dialogue typewriter ---------- */
let typeTimer=null;
function speak(name,text,priv,tone){
  const sp=document.getElementById('speaker');
  const tag=document.getElementById('nametag');
  const say=document.getElementById('say'), th=document.getElementById('think');
  if(name&&byName[name]){
    tag.style.display='inline-block'; tag.textContent=name;
    const isDead = name in roEl && roEl[name].classList.contains('dead');
    sp.innerHTML=peep(byName[name],true,isDead?'dead':'speak');
    sp.classList.toggle('gone',isDead);
    sp.classList.remove('enter'); void sp.offsetWidth; sp.classList.add('enter');
    setActive(name);
  } else { tag.style.display='none'; sp.innerHTML=''; setActive(null); }
  th.textContent=priv?('💭 '+priv):'';
  // typewriter
  clearInterval(typeTimer); say.innerHTML='';
  const full=text||''; let i=0;
  const caret='<span id="caret"></span>';
  typeTimer=setInterval(()=>{ i+=2; say.innerHTML=full.slice(0,i)+(i<full.length?caret:'');
    if(i>=full.length)clearInterval(typeTimer);},18);
}

/* ---------- playback ---------- */
let idx=0,timer=null,speed=1200;
function setPhase(kind,num){document.body.dataset.phase=kind;paintBG(kind==='night');
  document.getElementById('phase').textContent=(kind==='night'?'🌙 Night ':'☀️ Day ')+num;}
function render(ev){switch(ev.type){
  case 'phase':setPhase(ev.phase,ev.phase==='night'?ev.night:ev.day);
    speak(null,(ev.phase==='night'?'Night falls over the table…':'A new day begins…'),null);return true;
  case 'statement':speak(ev.actor,ev.public,ev.private);return true;
  case 'vote':speak(ev.actor,'I vote for '+ev.target+'.',ev.private);return true;
  case 'night_action':speak(ev.actor,(ev.action==='kill'?'…'+ev.target+' won’t see morning.':'I’ll watch over '+ev.target+' tonight.'),ev.private);return true;
  case 'investigate':speak(ev.actor,'Let me look into '+ev.target+'… ('+ev.result+')',ev.private);return true;
  case 'death':kill(ev.target);speak(null,'💀 '+ev.target+' was found gone. They were '+ev.role+'.',null);return true;
  case 'rescue':speak(null,'🛡️ Someone was saved in the night.',null);return true;
  case 'elimination':kill(ev.target);speak(null,'⚖️ The table banishes '+ev.target+'. They were '+ev.role+'.',null);return true;
  case 'game_over':speak(null,'🏁 '+ev.winner.toUpperCase()+' win. Survivors: '+((ev.survivors||[]).join(', ')||'none')+'.',null);return true;
}return false;}
function step(){while(idx<events.length){const ok=render(events[idx]);idx++;
  document.getElementById('prog').textContent=idx+' / '+events.length;if(ok)return true;}
  if(timer){clearInterval(timer);timer=null;document.getElementById('play').textContent='Play ⏵';}return false;}
function reset(){idx=0;setPhase('day',1);buildRoster();speak(null,'Press Play to watch the game unfold…',null);}
document.getElementById('step').onclick=step;
document.getElementById('restart').onclick=reset;
document.getElementById('play').onclick=e=>{if(timer){clearInterval(timer);timer=null;e.target.textContent='Play ⏵';return;}
  e.target.textContent='Pause ⏸';timer=setInterval(()=>{if(!step()){clearInterval(timer);timer=null;e.target.textContent='Play ⏵';}},speed);};
document.getElementById('view').onclick=e=>{if(e.target.closest('.bar'))return;step();};
document.getElementById('speed').oninput=e=>{speed=+e.target.value;
  if(timer){clearInterval(timer);timer=setInterval(()=>{if(!step()){clearInterval(timer);timer=null;}},speed);}};
document.getElementById('grim').onchange=e=>document.body.classList.toggle('grimoire',e.target.checked);
reset();
</script>
</body></html>"""


def render(result: dict, out_path: Path | None = None) -> Path:
    title = result.get("config_name", "game")
    data = dict(result)
    data["portraits"] = portrait_map(result["setup"])   # Ghibli via Replicate (if token)
    # only fetch DiceBear for seats without a portrait — saves calls
    need = [p for p in result["setup"] if p["name"] not in data["portraits"]]
    data["avatars"] = avatar_map(need)
    html = _TEMPLATE.replace("__TITLE__", title).replace("__DATA__", json.dumps(data))
    out_path = out_path or Path(f"{title}_vn.html")
    out_path.write_text(html)
    return out_path


def main(argv):
    src = Path(argv[1])
    result = json.loads(src.read_text())
    out = render(result, src.with_name(src.stem + "_vn.html"))
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv)
