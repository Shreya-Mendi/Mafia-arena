"""Cute, illustrated spectator view of a game.

Soft flat-illustration style (à la messenger.abeto.co): pastel scenery, rounded
blob characters in costumes seated around a table, messenger-style speech bubbles
that pop as each model speaks. Themed locations (castle, beach, forest) are chosen
by ``result["scene"]``. Same game-log data model as the other views, so any
generated game renders here.

    python -m viz.scene logs/castle_night_....json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ — Mafia Arena</title>
<style>
  :root{--ink:#43354f;--cream:#fff7ee;--card:#fffdf9;--edge:#eadfce;
        --accent:#c98bd6;--shadow:rgba(80,50,80,.18);--speed:1100ms}
  *{box-sizing:border-box}
  html,body{height:100%}
  body{margin:0;background:#f3e7d7;color:var(--ink);overflow:hidden;
       font:15px/1.5 "Baloo 2",-apple-system,"Segoe UI",Roboto,system-ui,sans-serif}
  .wrap{display:flex;flex-direction:column;height:100vh}
  #stage{position:relative;flex:1;overflow:hidden}
  #scene{position:absolute;inset:0;width:100%;height:100%}
  #world{position:absolute;inset:0}
  /* the table */
  #table{position:absolute;left:50%;top:70%;transform:translate(-50%,-50%);
         width:44%;height:24%;border-radius:50%;
         background:radial-gradient(circle at 50% 35%,#a9743f,#7c5228 70%);
         box-shadow:0 22px 40px -8px var(--shadow),inset 0 -8px 18px rgba(0,0,0,.25),
                    inset 0 8px 14px rgba(255,255,255,.18)}
  #table::after{content:"";position:absolute;left:6%;top:8%;width:88%;height:70%;
         border-radius:50%;background:radial-gradient(circle at 50% 30%,
         rgba(255,240,210,.22),transparent 65%)}

  .char{position:absolute;transform-origin:bottom center;transition:filter .5s,opacity .6s;
        cursor:default;will-change:transform}
  .char svg{display:block;overflow:visible}
  .char .nm{text-align:center;font-weight:700;font-size:13px;margin-top:-6px;
        color:#4a3a55;text-shadow:0 1px 0 #fff}
  .char.speaking{animation:bob .8s ease-in-out infinite}
  @keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}
  .char.dead{filter:grayscale(1) opacity(.55)}
  .halo{position:absolute;left:50%;top:38%;width:120%;height:60%;
        transform:transl(-50%,-50%);border-radius:50%;opacity:0;
        background:radial-gradient(circle,rgba(255,240,180,.75),transparent 68%);
        transition:opacity .3s;pointer-events:none}
  .char.speaking .halo{opacity:1}

  /* messenger bubble */
  .bubble{position:absolute;left:50%;bottom:104%;transform:translateX(-50%) scale(.6);
        min-width:120px;max-width:230px;background:var(--card);color:var(--ink);
        border:2px solid var(--edge);border-radius:18px;padding:9px 13px;font-size:13.5px;
        line-height:1.4;box-shadow:0 10px 22px -6px var(--shadow);opacity:0;
        transition:opacity .22s,transform .22s cubic-bezier(.2,1.4,.4,1);
        pointer-events:none;z-index:50;text-align:left}
  .bubble.on{opacity:1;transform:translateX(-50%) scale(1)}
  .bubble::after{content:"";position:absolute;left:50%;top:100%;
        transform:translateX(-50%);border:9px solid transparent;
        border-top-color:var(--card);filter:drop-shadow(0 2px 0 var(--edge))}
  .bubble .who{font-weight:800;font-size:11px;letter-spacing:.02em;margin-bottom:2px}
  .bubble.think{background:#efe7fb;border-color:#dcd0f2;font-style:italic;color:#5a4a72}
  .bubble.think::after{border-top-color:#efe7fb}
  .bubble.act{background:#fff0d9;border-color:#f2dcae}
  .bubble.act::after{border-top-color:#fff0d9}
  .bubble .th{display:none;margin-top:6px;padding-top:6px;border-top:1px dashed #cbb;
        font-style:italic;color:#7a6a8c;font-size:12px}
  body.grimoire .bubble .th{display:block}

  /* floating action arrow (kill/save/vote) */
  #fx{position:absolute;inset:0;pointer-events:none;overflow:visible}

  /* banner */
  #banner{position:absolute;left:50%;top:16px;transform:translateX(-50%);
        background:var(--card);border:2px solid var(--edge);border-radius:999px;
        padding:6px 18px;font-weight:800;font-size:14px;box-shadow:0 8px 18px -6px var(--shadow);
        display:flex;gap:10px;align-items:center;z-index:60}
  #phasePill{font-size:20px}
  #winPill{padding:2px 10px;border-radius:999px;font-size:12px}
  .win-mafia{background:#ffe0e0;color:#c0392b}.win-town{background:#dff5e1;color:#2e8b57}
  .win-draw{background:#ececec;color:#777}

  /* controls */
  .bar{display:flex;gap:10px;align-items:center;padding:11px 18px;background:var(--cream);
       border-top:2px solid var(--edge);z-index:70}
  button{background:#fff;border:2px solid var(--edge);color:var(--ink);font-weight:700;
       padding:7px 15px;border-radius:12px;cursor:pointer;font-size:14px;
       box-shadow:0 3px 0 var(--edge);transition:transform .06s}
  button:active{transform:translateY(2px);box-shadow:0 1px 0 var(--edge)}
  button.pri{background:var(--accent);color:#fff;border-color:#b678c6;box-shadow:0 3px 0 #a866b8}
  label{font-size:13px;color:#6b5a78;display:flex;gap:5px;align-items:center;cursor:pointer;
        font-weight:600}
  .sp{margin-left:auto;color:#8a7a96;font-size:12px;font-weight:600}
  /* chronicle */
  #log{position:absolute;right:14px;top:60px;bottom:14px;width:250px;overflow:auto;
       background:rgba(255,253,249,.92);border:2px solid var(--edge);border-radius:16px;
       padding:12px;backdrop-filter:blur(4px);z-index:40;
       transform:translateX(115%);transition:transform .3s;opacity:0}
  #log.show{transform:none;opacity:1}
  #log h3{margin:0 0 8px;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#a08}
  .li{font-size:12px;padding:5px 7px;border-radius:9px;background:#fff;margin-bottom:5px;
      border:1px solid var(--edge)}
  .li.day{background:transparent;border:0;text-align:center;color:#a99;font-weight:700;
          font-size:10px;letter-spacing:.1em;text-transform:uppercase;margin:9px 0 5px}
  .li b{color:#a2559f}
</style></head>
<body data-scene="castle" data-phase="day">
<div class="wrap">
  <div id="stage">
    <svg id="scene" viewBox="0 0 1000 620" preserveAspectRatio="xMidYMid slice"></svg>
    <div id="world">
      <div id="table"></div>
      <svg id="fx" viewBox="0 0 1000 620" preserveAspectRatio="none"></svg>
    </div>
    <div id="banner"><span id="phasePill">☀️</span><span id="phaseTxt">Day 1</span>
      <span id="winPill" class="win-draw"></span></div>
    <div id="log"><h3>✦ Chronicle ✦</h3><div id="logbody"></div></div>
  </div>
  <div class="bar">
    <button id="restart">⏮</button>
    <button id="step">Step ▶</button>
    <button id="play" class="pri">Play ⏵</button>
    <label><input type="checkbox" id="grim"> peek at thoughts 💭</label>
    <label>speed <input id="speed" type="range" min="300" max="2200" value="1100" style="width:80px"></label>
    <button id="logtog">📜 Log</button>
    <span class="sp" id="prog"></span>
  </div>
</div>
<script>
const DATA = __DATA__;
const setup = DATA.setup, events = DATA.events;
const scene = DATA.scene || 'castle';
document.body.dataset.scene = scene;

/* ---------------- scenery ---------------- */
function stars(n){let s='';for(let i=0;i<n;i++){const x=Math.random()*1000,
  y=Math.random()*230,r=Math.random()*1.6+.6;
  s+=`<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${r.toFixed(1)}" fill="#fff" opacity="${(Math.random()*.6+.3).toFixed(2)}"/>`;}
  return s;}
const SCENES = {
  castle: night => `
    <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${night?'#2a2350':'#8fc7e8'}"/>
      <stop offset="1" stop-color="${night?'#5b4a7d':'#cde8f2'}"/></linearGradient>
      <linearGradient id="grd" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${night?'#4a6b48':'#8fd07a'}"/>
      <stop offset="1" stop-color="${night?'#38503a':'#6fb85f'}"/></linearGradient></defs>
    <rect width="1000" height="620" fill="url(#sky)"/>
    ${night?stars(70):''}
    ${night
      ? '<circle cx="820" cy="110" r="46" fill="#fdf6d8"/><circle cx="800" cy="98" r="40" fill="url(#sky)" opacity=".0"/>'
      : '<circle cx="830" cy="105" r="52" fill="#fff3b0"/><circle cx="830" cy="105" r="70" fill="#fff3b0" opacity=".3"/>'}
    <g fill="${night?'#3b3560':'#b6a0cf'}" opacity=".9">
      <path d="M120 430 h120 v-180 h-120 z"/><path d="M760 440 h120 v-210 h-120 z"/>
      <rect x="150" y="200" width="60" height="60"/><rect x="790" y="180" width="60" height="60"/>
      <g fill="${night?'#2e2950':'#a690c2'}"><rect x="120" y="240" width="18" height="30"/>
        <rect x="152" y="240" width="18" height="30"/><rect x="184" y="240" width="18" height="30"/>
        <rect x="222" y="240" width="18" height="30"/>
        <rect x="760" y="220" width="18" height="30"/><rect x="792" y="220" width="18" height="30"/>
        <rect x="824" y="220" width="18" height="30"/><rect x="862" y="220" width="18" height="30"/></g>
      <polygon points="180,200 210,150 150,150" fill="${night?'#6b4b8a':'#7a5aa0'}"/>
      <polygon points="820,180 850,128 790,128" fill="${night?'#6b4b8a':'#7a5aa0'}"/>
      <g fill="${night?'#ffd66b':'#6b5a86'}"><rect x="168" y="300" width="16" height="24" rx="3"/>
        <rect x="808" y="290" width="16" height="24" rx="3"/></g>
    </g>
    <rect y="430" width="1000" height="190" fill="url(#grd)"/>
    <ellipse cx="500" cy="452" rx="520" ry="46" fill="${night?'#3f5a40':'#7cc267'}" opacity=".6"/>`,
  beach: night => `
    <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${night?'#20305a':'#ffd9a0'}"/>
      <stop offset="1" stop-color="${night?'#3f5a80':'#ffe8c4'}"/></linearGradient></defs>
    <rect width="1000" height="620" fill="url(#sky)"/>
    ${night?stars(60):'<circle cx="500" cy="150" r="60" fill="#fff1c0"/>'}
    <rect y="300" width="1000" height="130" fill="${night?'#2f6d86':'#5cc0d4'}"/>
    <g fill="#fff" opacity=".5"><path d="M0 330 q60 -14 120 0 t120 0 t120 0 t120 0 t120 0 t120 0 t120 0 v20 H0 z"/></g>
    <rect y="420" width="1000" height="200" fill="${night?'#c9b083':'#f4dfa8'}"/>
    <ellipse cx="500" cy="440" rx="520" ry="40" fill="${night?'#bda274':'#efd394'}"/>
    <g transform="translate(120,300)"><rect x="-8" y="0" width="16" height="150" rx="6" fill="#9a6b3f"/>
      <g fill="${night?'#2f7d54':'#3fae6a'}"><ellipse cx="-40" cy="-6" rx="52" ry="16" transform="rotate(-18 -40 -6)"/>
      <ellipse cx="40" cy="-6" rx="52" ry="16" transform="rotate(18 40 -6)"/>
      <ellipse cx="0" cy="-24" rx="16" ry="46"/></g></g>`,
  forest: night => `
    <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${night?'#1f2b3a':'#bfe3d0'}"/>
      <stop offset="1" stop-color="${night?'#37485c':'#e6f2df'}"/></linearGradient></defs>
    <rect width="1000" height="620" fill="url(#sky)"/>
    ${night?stars(60):''}
    <g fill="${night?'#28402f':'#5a9e6a'}"><ellipse cx="120" cy="430" rx="120" ry="200"/>
      <ellipse cx="880" cy="430" rx="120" ry="200"/><ellipse cx="330" cy="470" rx="90" ry="150"/>
      <ellipse cx="680" cy="470" rx="90" ry="150"/></g>
    <rect y="440" width="1000" height="180" fill="${night?'#3a4b32':'#7bb267'}"/>`
};
function paintScene(night){
  document.getElementById('scene').innerHTML=(SCENES[scene]||SCENES.castle)(night);
}

/* ---------------- characters ---------------- */
const COSTUMES = {
  wizard: c=>`<polygon points="70,-2 42,58 98,58" fill="#6b4bc9"/>
     <polygon points="70,-2 70,58 98,58" fill="#5a3db0"/>
     <ellipse cx="70" cy="58" rx="34" ry="9" fill="#4a2f96"/>
     <path d="M70 12 l4 9 10 1 -8 7 3 10 -9 -6 -9 6 3 -10 -8 -7 10 -1z" fill="#ffe27a"/>`,
  knight: c=>`<path d="M44 40 q26 -30 52 0 v14 h-52z" fill="#c7ced8"/>
     <rect x="44" y="40" width="52" height="8" fill="#9aa5b3"/>
     <rect x="60" y="22" width="20" height="6" rx="3" fill="#e05c5c"/>
     <path d="M70 4 q10 8 4 20 q-4 -10 -4 -20z" fill="#e05c5c"/>`,
  vampire: c=>`<path d="M40 46 q30 -34 60 0 q-16 -8 -30 6 q-14 -14 -30 -6z" fill="#20141f"/>
     <path d="M70 30 v10" stroke="#20141f" stroke-width="5"/>
     <path d="M34 60 q36 22 72 0 l-6 -16 q-30 16 -60 0z" fill="#7a1f3d" opacity=".9"/>`,
  jester: c=>`<g><path d="M46 44 q-8 -34 -18 -30 q-4 8 6 16 q-14 -2 -12 8 q10 8 18 4z" fill="#e0556f"/>
     <path d="M94 44 q8 -34 18 -30 q4 8 -6 16 q14 -2 12 8 q-10 8 -18 4z" fill="#3d9bf2"/>
     <path d="M56 44 q14 -40 28 0z" fill="#f2c14b"/>
     <circle cx="28" cy="16" r="4" fill="#f2c14b"/><circle cx="112" cy="16" r="4" fill="#f2c14b"/>
     <circle cx="70" cy="6" r="4" fill="#e0556f"/></g>`,
  queen: c=>`<path d="M46 44 l0 -22 12 12 12 -18 12 18 12 -12 0 22z" fill="#f2c94c"/>
     <rect x="46" y="42" width="48" height="8" rx="3" fill="#e0b53a"/>
     <circle cx="58" cy="30" r="3" fill="#e05c8a"/><circle cx="70" cy="24" r="3" fill="#5cc2e0"/>
     <circle cx="82" cy="30" r="3" fill="#7ad67a"/>`,
  monk: c=>`<path d="M34 60 q0 -46 36 -46 q36 0 36 46 q-36 -20 -72 0z" fill="#8a5a34"/>
     <path d="M40 54 q30 -14 60 0" fill="none" stroke="#6e4526" stroke-width="4"/>`,
  ranger: c=>`<path d="M40 48 q30 -22 60 0 q-30 -8 -60 0z" fill="#3f7d4a"/>
     <path d="M40 48 q30 -12 60 0 l0 6 q-30 -8 -60 0z" fill="#2f6238"/>
     <path d="M98 40 q22 -12 26 2 q-16 -2 -26 4z" fill="#c0563d"/>`,
  bard: c=>`<path d="M38 50 q32 -26 64 0 q-6 -12 -32 -12 q-26 0 -32 12z" fill="#c96fae"/>
     <path d="M100 42 q24 -18 28 0 q-16 -4 -28 6z" fill="#f2e05c"/>`,
  default: c=>`<path d="M46 48 q24 -20 48 0z" fill="${c||'#c98bd6'}" opacity=".8"/>`
};
function charSVG(p, expr){
  const c = p.color || '#c98bd6';
  const dark = shade(c,-28), light = shade(c,26);
  const face = expr==='dead'
    ? `<path d="M56 92 l10 10 M66 92 l-10 10" stroke="#5a4a55" stroke-width="3" stroke-linecap="round"/>
       <path d="M84 92 l10 10 M94 92 l-10 10" stroke="#5a4a55" stroke-width="3" stroke-linecap="round"/>
       <path d="M60 118 q10 -6 20 0" fill="none" stroke="#5a4a55" stroke-width="3" stroke-linecap="round"/>`
    : `<ellipse cx="58" cy="96" rx="8" ry="9" fill="#fff"/><ellipse cx="86" cy="96" rx="8" ry="9" fill="#fff"/>
       <circle cx="${expr==='speak'?60:58}" cy="98" r="4" fill="#3a2f42"/>
       <circle cx="${expr==='speak'?88:86}" cy="98" r="4" fill="#3a2f42"/>
       <circle cx="44" cy="110" r="7" fill="#ff9bb0" opacity=".55"/>
       <circle cx="100" cy="110" r="7" fill="#ff9bb0" opacity=".55"/>
       ${expr==='speak'
         ? '<ellipse cx="72" cy="118" rx="9" ry="7" fill="#7a3b52"/>'
         : '<path d="M60 116 q12 10 24 0" fill="none" stroke="#7a3b52" stroke-width="3.5" stroke-linecap="round"/>'}`;
  return `<svg width="140" height="180" viewBox="0 0 140 180">
    <defs><linearGradient id="b${p.name}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${light}"/><stop offset="1" stop-color="${c}"/></linearGradient></defs>
    <ellipse cx="70" cy="172" rx="40" ry="8" fill="rgba(60,40,60,.22)"/>
    <path d="M70 44 q52 0 52 78 q0 44 -52 44 q-52 0 -52 -44 q0 -78 52 -78z" fill="url(#b${p.name})"/>
    <path d="M70 44 q52 0 52 78 q0 20 -14 32 q10 -18 6 -48 q-8 -52 -44 -62z" fill="${dark}" opacity=".25"/>
    <ellipse cx="70" cy="150" rx="30" ry="16" fill="${light}" opacity=".35"/>
    ${face}
    ${(COSTUMES[p.costume]||COSTUMES.default)(c)}
  </svg>`;
}
function shade(hex,amt){
  const n=parseInt(hex.slice(1),16);
  let r=(n>>16)+amt,g=((n>>8)&255)+amt,b=(n&255)+amt;
  r=Math.max(0,Math.min(255,r));g=Math.max(0,Math.min(255,g));b=Math.max(0,Math.min(255,b));
  return '#'+((r<<16)|(g<<8)|b).toString(16).padStart(6,'0');
}

/* ---------------- layout around the table ---------------- */
const world=document.getElementById('world'), fx=document.getElementById('fx');
const seat={}, pt={};
function build(){
  document.querySelectorAll('.char').forEach(e=>e.remove());
  const n=setup.length;
  setup.forEach((p,i)=>{
    const a=Math.PI/2 + i*2*Math.PI/n;           // start at front-center, go around
    const ex=50 + 28*Math.cos(a);                 // % across (ellipse)
    const ey=57 + 20*Math.sin(a);                 // % down — feet sit at the table edge
    const depth=(Math.sin(a)+1)/2;                // 0 back .. 1 front
    const s=0.48+0.4*depth;                       // smaller, so no top clipping
    const d=document.createElement('div');
    d.className='char'; d.dataset.name=p.name;
    d.style.left=ex+'%'; d.style.top=ey+'%';
    d.style.transform=`translate(-50%,-86%) scale(${s.toFixed(3)})`;
    d.style.zIndex=100+Math.round(depth*100);
    d.innerHTML=`<div class="halo"></div>${charSVG(p,'idle')}
       <div class="nm">${p.name}</div>
       <div class="bubble"><div class="who"></div><div class="say"></div><div class="th"></div></div>`;
    world.appendChild(d); seat[p.name]=d;
    pt[p.name]={x:ex*10, y:ey*6.2 - 34};         // fx svg coords (viewBox 1000x620), body height
  });
}
function setExpr(name,expr){
  const el=seat[name]; if(!el) return;
  const p=setup.find(x=>x.name===name);
  el.querySelector('svg').outerHTML=charSVG(p,expr);
}

/* ---------------- speech + fx ---------------- */
let bubbleTimer=null;
function clearBubbles(){document.querySelectorAll('.bubble.on').forEach(b=>b.classList.remove('on'));
  document.querySelectorAll('.char.speaking').forEach(c=>{c.classList.remove('speaking');
    const p=setup.find(x=>x.name===c.dataset.name); if(p&&!c.classList.contains('dead'))
    c.querySelector('svg').outerHTML=charSVG(p,'idle');});}
function say(name,text,priv,kind){
  clearBubbles();
  const el=seat[name]; if(!el) return;
  if(!el.classList.contains('dead')){el.classList.add('speaking'); setExpr(name,'speak');}
  const b=el.querySelector('.bubble');
  b.className='bubble '+(kind||'');
  b.querySelector('.who').textContent=name;
  b.querySelector('.say').textContent=text;
  b.querySelector('.th').textContent=priv?('💭 '+priv):'';
  void b.offsetWidth;            // force reflow so the pop transition fires
  b.classList.add('on');         // synchronous — no rAF race that stacks bubbles
}
function arrow(from,to,color,dash){
  const a=pt[from],b=pt[to]; if(!a||!b) return;
  const dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy)||1,pad=34;
  const x1=a.x+dx/len*pad,y1=a.y+dy/len*pad-30,x2=b.x-dx/len*pad,y2=b.y-dy/len*pad-30;
  const l=document.createElementNS('http://www.w3.org/2000/svg','path');
  const mx=(x1+x2)/2, my=Math.min(y1,y2)-60;
  l.setAttribute('d',`M${x1} ${y1} Q${mx} ${my} ${x2} ${y2}`);
  l.setAttribute('fill','none');l.setAttribute('stroke',color);l.setAttribute('stroke-width','4');
  l.setAttribute('stroke-linecap','round');l.setAttribute('opacity','.9');
  if(dash)l.setAttribute('stroke-dasharray','8 8');
  const len2=l.getTotalLength?200:0;
  l.style.strokeDasharray=dash?'8 8':len2; l.style.strokeDashoffset=dash?0:len2;
  fx.appendChild(l);
  if(!dash)l.animate([{strokeDashoffset:len2},{strokeDashoffset:0}],{duration:500,fill:'forwards'});
  const head=document.createElementNS('http://www.w3.org/2000/svg','circle');
  head.setAttribute('cx',x2);head.setAttribute('cy',y2);head.setAttribute('r','6');
  head.setAttribute('fill',color);fx.appendChild(head);
}
function clearFx(){fx.innerHTML='';}
function die(name){const el=seat[name]; if(!el)return; el.classList.add('dead');
  setExpr(name,'dead');
  const g=document.createElement('div'); g.textContent='👻';
  g.style.cssText='position:absolute;left:50%;top:-10%;transform:translateX(-50%);font-size:26px;opacity:0;transition:1s';
  el.appendChild(g); requestAnimationFrame(()=>{g.style.opacity='.9';g.style.top='-40%';});}

function logLine(html,cls){const d=document.createElement('div');d.className='li '+(cls||'');
  d.innerHTML=html;document.getElementById('logbody').appendChild(d);d.scrollIntoView({block:'end'});}

/* ---------------- playback ---------------- */
let idx=0, timer=null, speed=1100;
function setPhase(kind,num){
  document.body.dataset.phase=kind; paintScene(kind==='night');
  document.getElementById('phasePill').textContent = kind==='night'?'🌙':'☀️';
  document.getElementById('phaseTxt').textContent=(kind==='night'?'Night ':'Day ')+num;
  clearFx();
}
function render(ev){
  switch(ev.type){
    case 'phase': setPhase(ev.phase, ev.phase==='night'?ev.night:ev.day); clearBubbles();
      logLine((ev.phase==='night'?'🌙 Night ':'☀️ Day ')+(ev.phase==='night'?ev.night:ev.day),'day');
      return true;
    case 'statement': say(ev.actor,ev.public,ev.private,'');
      if(ev.suspect)arrow(ev.actor,ev.suspect,'#b9a0d6',true);
      logLine(`<b>${ev.actor}</b>: ${ev.public}`); return true;
    case 'vote': say(ev.actor,'🗳️ I vote '+ev.target,ev.private,'act');
      arrow(ev.actor,ev.target,'#e0a93d');
      logLine(`<b>${ev.actor}</b> 🗳️→ ${ev.target}`); return true;
    case 'night_action': say(ev.actor,(ev.action==='kill'?'🔪 ':'🩺 ')+ev.target,ev.private,'act');
      arrow(ev.actor,ev.target,ev.action==='kill'?'#e05c5c':'#4f8ff7');
      logLine(`<b>${ev.actor}</b> ${ev.action}→ ${ev.target}`); return true;
    case 'investigate': say(ev.actor,'🔎 '+ev.target+'?',ev.private,'act');
      arrow(ev.actor,ev.target,'#e0a93d',true);
      logLine(`<b>${ev.actor}</b> 🔎 ${ev.target}: <b>${ev.result}</b>`); return true;
    case 'death': clearBubbles(); die(ev.target);
      logLine(`💀 <b>${ev.target}</b> found gone (was ${ev.role})`,''); return true;
    case 'rescue': logLine(`🛡️ the healer saved <b>${ev.target}</b>`); return true;
    case 'elimination': {clearBubbles(); die(ev.target);
      logLine(`⚖️ <b>${ev.target}</b> banished (was ${ev.role})`,''); return true;}
    case 'game_over': clearBubbles(); clearFx();
      const wp=document.getElementById('winPill');
      wp.textContent=ev.winner.toUpperCase()+' WIN'; wp.className='win-'+(['mafia','town'].includes(ev.winner)?ev.winner:'draw');
      logLine(`🏁 <b>${ev.winner.toUpperCase()} win</b>`); return true;
  }
  return false;
}
function step(){while(idx<events.length){const ok=render(events[idx]); idx++;
  document.getElementById('prog').textContent=idx+' / '+events.length;
  if(ok)return true;}
  if(timer){clearInterval(timer);timer=null;document.getElementById('play').textContent='Play ⏵';}return false;}
function reset(){idx=0;document.getElementById('logbody').innerHTML='';clearFx();
  document.getElementById('winPill').textContent='';setPhase('day',1);build();}

document.getElementById('step').onclick=step;
document.getElementById('restart').onclick=reset;
document.getElementById('play').onclick=e=>{if(timer){clearInterval(timer);timer=null;e.target.textContent='Play ⏵';return;}
  e.target.textContent='Pause ⏸';timer=setInterval(()=>{if(!step()){clearInterval(timer);timer=null;e.target.textContent='Play ⏵';}},speed);};
document.getElementById('speed').oninput=e=>{speed=+e.target.value;
  if(timer){clearInterval(timer);timer=setInterval(()=>{if(!step()){clearInterval(timer);timer=null;}},speed);}};
document.getElementById('grim').onchange=e=>document.body.classList.toggle('grimoire',e.target.checked);
document.getElementById('logtog').onclick=()=>document.getElementById('log').classList.toggle('show');
addEventListener('resize',()=>{const keep=idx;build();});
reset();
</script>
</body></html>"""


def render(result: dict, out_path: Path | None = None) -> Path:
    title = result.get("config_name", "game")
    html = (_TEMPLATE
            .replace("__TITLE__", title)
            .replace("__DATA__", json.dumps(result)))
    out_path = out_path or Path(f"{title}_scene.html")
    out_path.write_text(html)
    return out_path


def main(argv):
    src = Path(argv[1])
    result = json.loads(src.read_text())
    out = render(result, src.with_name(src.stem + "_scene.html"))
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv)
