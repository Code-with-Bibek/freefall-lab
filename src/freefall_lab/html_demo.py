"""Generate a self-contained HTML demo from real simulation data.

No CDN, no external assets: the simulated time series are embedded as JSON
and drawn with plain canvas. Light theme.
"""
from __future__ import annotations

import json

from .physics import Result

_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Freefall Lab - skydiving physics simulation</title>
<style>
 body{font-family:system-ui,sans-serif;background:#f4f7fb;color:#17233b;margin:0;padding:24px}
 main{max-width:980px;margin:auto} h1{margin:.2em 0} .sub{color:#4a5a75}
 .card{background:#fff;border:1px solid #d7e0ee;border-radius:14px;padding:16px;margin:16px 0;
       box-shadow:0 2px 10px rgba(30,60,110,.06)}
 canvas{width:100%;height:auto;display:block}
 button,select{font:inherit;padding:6px 14px;border-radius:8px;border:1px solid #b9c8de;
       background:#eef3fa;cursor:pointer} button:hover{background:#dde8f7}
 input[type=range]{width:100%} table{border-collapse:collapse;width:100%}
 td,th{padding:6px 10px;border-bottom:1px solid #e3eaf4;text-align:right}
 td:first-child,th:first-child{text-align:left} .row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
 #readout{font-variant-numeric:tabular-nums;font-weight:600}
</style></head><body><main>
<h1>Freefall Lab</h1>
<p class="sub">Skydiving physics simulated in Python (quadratic drag, ISA air density,
parachute deployment). This page is generated from real simulation output - no
external assets. Educational model, not for jump planning.</p>
<div class="card"><div class="row">
<label>Scenario <select id="sel"></select></label>
<button id="play">Play</button><button id="reset">Reset</button>
<span id="readout"></span></div>
<input type="range" id="scrub" min="0" max="1000" value="0">
<canvas id="scene" width="920" height="420"></canvas></div>
<div class="card"><h2>Speed and altitude vs time</h2>
<canvas id="chart" width="920" height="300"></canvas></div>
<div class="card"><h2>Scenario summary (simulated)</h2><div id="table"></div></div>
<script>
const DATA = __DATA__;
const sel=document.getElementById('sel'), scrub=document.getElementById('scrub');
const scene=document.getElementById('scene').getContext('2d');
const chart=document.getElementById('chart').getContext('2d');
let cur=0, frac=0, playing=false, last=null;
DATA.forEach((d,i)=>{const o=document.createElement('option');o.value=i;o.textContent=d.summary.name;sel.appendChild(o);});
function sampleAt(d,f){const s=d.samples;const t=f*s[s.length-1].t_s;
 let lo=0,hi=s.length-1;while(lo<hi){const m=(lo+hi)>>1;if(s[m].t_s<t)lo=m+1;else hi=m;}
 const b=s[lo],a=s[Math.max(0,lo-1)];const span=(b.t_s-a.t_s)||1;const k=Math.min(1,Math.max(0,(t-a.t_s)/span));
 const mix=(p,q)=>p+(q-p)*k;return{t_s:t,altitude_m:mix(a.altitude_m,b.altitude_m),
  speed_mps:mix(a.speed_mps,b.speed_mps),g_force:mix(a.g_force,b.g_force),
  drift_m:mix(a.drift_m,b.drift_m),phase:b.phase};}
function draw(){const d=DATA[cur],s=sampleAt(d,frac),H=d.scenario.exit_altitude_m;
 const W=920,Hh=420;scene.clearRect(0,0,W,Hh);
 const grad=scene.createLinearGradient(0,0,0,Hh);grad.addColorStop(0,'#bcd8f5');grad.addColorStop(1,'#eef6ff');
 scene.fillStyle=grad;scene.fillRect(0,0,W,Hh);
 scene.fillStyle='#7fae5a';scene.fillRect(0,Hh-26,W,26);
 scene.fillStyle='#4a5a75';scene.font='13px system-ui';
 for(let a=0;a<=H;a+=1000){const y=20+(Hh-66)*(1-a/H);scene.fillText(a+' m',10,y+4);
  scene.strokeStyle='rgba(90,120,160,.25)';scene.beginPath();scene.moveTo(60,y);scene.lineTo(W-10,y);scene.stroke();}
 const y=20+(Hh-66)*(1-s.altitude_m/H), x=140+Math.min(640,s.drift_m*0.9);
 if(s.phase!=='freefall'){scene.strokeStyle='#c0392b';scene.lineWidth=3;
  scene.beginPath();scene.arc(x,y-26,34,Math.PI,0);scene.stroke();
  scene.lineWidth=1;scene.beginPath();scene.moveTo(x-34,y-26);scene.lineTo(x,y);
  scene.moveTo(x+34,y-26);scene.lineTo(x,y);scene.stroke();}
 scene.fillStyle='#17233b';scene.beginPath();scene.arc(x,y,7,0,7);scene.fill();
 scene.fillRect(x-3,y+6,6,16);
 document.getElementById('readout').textContent=
  't '+s.t_s.toFixed(1)+' s | altitude '+s.altitude_m.toFixed(0)+' m | speed '+
  s.speed_mps.toFixed(1)+' m/s ('+(s.speed_mps*3.6).toFixed(0)+' km/h) | '+
  s.g_force.toFixed(2)+' g | '+s.phase;
 drawChart(d,s);}
function drawChart(d,now){const W=920,Hh=300;chart.clearRect(0,0,W,Hh);
 const s=d.samples,tMax=s[s.length-1].t_s,vMax=Math.max(...s.map(p=>p.speed_mps))*1.1;
 const hMax=d.scenario.exit_altitude_m;
 const line=(get,max,color)=>{chart.strokeStyle=color;chart.lineWidth=2;chart.beginPath();
  s.forEach((p,i)=>{const px=50+(W-70)*p.t_s/tMax,py=16+(Hh-50)*(1-get(p)/max);
   i?chart.lineTo(px,py):chart.moveTo(px,py);});chart.stroke();};
 line(p=>p.speed_mps,vMax,'#c0392b');line(p=>p.altitude_m,hMax,'#2471a3');
 const px=50+(W-70)*now.t_s/tMax;chart.strokeStyle='#888';chart.lineWidth=1;
 chart.beginPath();chart.moveTo(px,10);chart.lineTo(px,Hh-34);chart.stroke();
 chart.fillStyle='#c0392b';chart.font='13px system-ui';chart.fillText('speed (max '+vMax.toFixed(0)+' m/s)',56,24);
 chart.fillStyle='#2471a3';chart.fillText('altitude (max '+hMax+' m)',56,42);
 chart.fillStyle='#4a5a75';chart.fillText('time 0 - '+tMax.toFixed(0)+' s',56,Hh-10);}
function table(){const cols=['name','freefall_time_s','total_time_s','max_speed_kmh',
 'terminal_velocity_sea_level_mps','opening_shock_g','landing_speed_mps','wind_drift_m'];
 let h='<table><tr>'+cols.map(c=>'<th>'+c.replaceAll('_',' ')+'</th>').join('')+'</tr>';
 DATA.forEach(d=>{h+='<tr>'+cols.map(c=>'<td>'+d.summary[c]+'</td>').join('')+'</tr>';});
 document.getElementById('table').innerHTML=h+'</table>';}
sel.onchange=()=>{cur=+sel.value;frac=0;scrub.value=0;draw();};
scrub.oninput=()=>{frac=scrub.value/1000;draw();};
document.getElementById('reset').onclick=()=>{frac=0;scrub.value=0;playing=false;
 document.getElementById('play').textContent='Play';draw();};
document.getElementById('play').onclick=e=>{playing=!playing;last=null;
 e.target.textContent=playing?'Pause':'Play';if(playing)requestAnimationFrame(tick);};
function tick(ts){if(!playing)return;const d=DATA[cur],T=d.samples[d.samples.length-1].t_s;
 if(last!==null){frac+=(ts-last)/1000*4/T;}last=ts; /* 4x playback */
 if(frac>=1){frac=1;playing=false;document.getElementById('play').textContent='Play';}
 scrub.value=frac*1000;draw();if(playing)requestAnimationFrame(tick);}
table();draw();
</script></main></body></html>
"""


def render_html(results: list[Result]) -> str:
    if not results:
        raise ValueError("at least one simulation result is required")
    payload = []
    for r in results:
        d = r.to_dict()
        # Thin samples for a compact page while keeping the real curve.
        d["samples"] = d["samples"][::2] if len(d["samples"]) > 400 else d["samples"]
        payload.append(d)
    data = json.dumps(payload).replace("</", "<\\/")
    return _TEMPLATE.replace("__DATA__", data)


def write_html(results: list[Result], path: str) -> str:
    page = render_html(results)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)
    return path
