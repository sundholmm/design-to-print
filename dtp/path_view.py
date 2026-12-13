"""Write a self-contained, rotatable view of sampled Studio layers."""
import argparse
import json
from pathlib import Path
import re
import tempfile

import workflow
from .paths import ROOT

HTML = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Plate study · Commanded lines</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#e3efed;background:#0d2028;font:15px system-ui}
main{width:min(1200px,96%);margin:2vh auto}h1{font-size:clamp(22px,3vw,34px);margin:0}
header,section,footer{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin:15px 0}
header{justify-content:space-between}small,footer{color:#aac4c7}
canvas{display:block;width:100%;height:62vh;border:1px solid #33515b;border-radius:12px;touch-action:none;cursor:grab}
button{color:inherit;background:#203d46;border:none;border-radius:6px;padding:8px 14px;cursor:pointer}
input{accent-color:#5ce5be;vertical-align:middle}input[type=range]{width:min(280px,40vw)}
b{font-variant-numeric:tabular-nums}label{white-space:nowrap}code{overflow-wrap:anywhere}
</style><main><header><h1>Commanded paths</h1><small>Selected layers only · physical coverage unverified</small></header>
<section><b id="readout"></b><input id="level" aria-label="Sampled layer" type="range" min="0">
<label><input id="stack" type="checkbox" checked>Show earlier samples</label>
<button id="top">Top</button><button id="reset">Reset view</button></section>
<canvas aria-label="Drag to rotate and use the scroll wheel to zoom"></canvas>
<section id="legend"></section>
<footer>Drag to rotate · scroll to zoom · red shows reported spans where checked · gold marks outer starts
<code>Slice SHA-256 DIGEST</code></footer></main>
<script>
const data=DATA, colors={model:'#51d0b4',bridge:'#f2ad58',support:'#c599ff',roof:'#7daaff',
 ironing:'#edf7f0',auxiliary:'#849ba8',starts:'#ffde6e',spans:'#ff5272'};
const el=id=>document.getElementById(id), canvas=document.querySelector('canvas'), ctx=canvas.getContext('2d');
const enabled=new Set(Object.keys(colors)), level=el('level');
level.max=data.length-1; level.value=level.max;
let lo=[Infinity,Infinity,0],hi=[-Infinity,-Infinity,0], yaw,pitch,zoom;
for(const layer of data){
 hi[2]=Math.max(hi[2],layer.z);
 for(const [a,b] of layer.lines) for(const pt of [a,b]) for(let i=0;i<2;i++){
  lo[i]=Math.min(lo[i],pt[i]); hi[i]=Math.max(hi[i],pt[i]);
 }
}
const mid=hi.map((v,i)=>(v+lo[i])/2),diagonal=Math.hypot(...hi.map((v,i)=>v-lo[i]));
function draw(){
 const w=canvas.width=canvas.clientWidth*devicePixelRatio,h=canvas.height=canvas.clientHeight*devicePixelRatio;
 const scale=.9*Math.min(w,h)*zoom/diagonal, n=Number(level.value), active=data[n];
 el('readout').textContent='Layer '+active.id+' / Z '+active.z+' mm';
 ctx.lineCap='round';
 for(let i=el('stack').checked?0:n;i<=n;i++){
  const layer=data[i], z=layer.z-mid[2];
  ctx.globalAlpha=i===n?1:.32;
  function xy([u,v]){
   const x=u-mid[0],y=v-mid[1],a=x*Math.cos(yaw)-y*Math.sin(yaw),b=x*Math.sin(yaw)+y*Math.cos(yaw);
   return [w/2+scale*a,h/2-scale*(b*Math.sin(pitch)+z*Math.cos(pitch))];
  }
  for(const [a,b,width,k] of layer.lines){
   if(!enabled.has(k))continue;
   ctx.strokeStyle=colors[k];ctx.lineWidth=Math.max(1,width*scale);
   ctx.beginPath();ctx.moveTo(...xy(a));ctx.lineTo(...xy(b));ctx.stroke();
  }
  if(enabled.has('starts'))for(const p of layer.starts){
   ctx.fillStyle=colors.starts;ctx.beginPath();ctx.arc(...xy(p),3*devicePixelRatio,0,2*Math.PI);ctx.fill();
  }
 }
}
for(const [key,color] of Object.entries(colors)){
 const label=document.createElement('label'), box=document.createElement('input');
 box.type='checkbox';box.checked=true;box.onchange=()=>{box.checked?enabled.add(key):enabled.delete(key);draw()};
 label.style.color=color;label.append(box,' '+key);el('legend').append(label);
}
function reset(){yaw=-.45;pitch=.78;zoom=1;draw()}
canvas.onpointerdown=e=>canvas.setPointerCapture(e.pointerId);
canvas.onpointermove=e=>{if(canvas.hasPointerCapture(e.pointerId)){
 yaw+=e.movementX*.01;pitch=Math.max(.02,Math.min(Math.PI/2,pitch+e.movementY*.01));draw()}};
canvas.onwheel=e=>{e.preventDefault();zoom=Math.max(.3,Math.min(10,zoom*Math.exp(-e.deltaY*.001)));draw()};
level.oninput=el('stack').onchange=window.onresize=draw;
el('top').onclick=()=>{yaw=0;pitch=Math.PI/2;draw()};el('reset').onclick=reset;reset();
</script>"""


def render(report):
    digest = report['files'][report['job']+'.gcode.3mf']
    if not re.fullmatch('[a-f0-9]{64}',digest):
        raise ValueError('Missing slice digest')
    samples = []
    for row in report['layers']:
        lines = [[p['a'],p['b'],p['width_mm'],p['group']] for p in row['paths']]
        lines.extend([*span['ends_mm'],.6,'spans'] for span in row.get('with_support',[]))
        starts = [p['a'] for p in row['paths'] if p['start'] and p['role']=='Outer wall']
        samples.append(dict(id=row['layer'],z=row['z_mm'],lines=lines,starts=starts))
    payload = json.dumps(samples,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    return HTML.replace('DIGEST',digest).replace('DATA',payload)


def run(job,folder):
    if not re.fullmatch(r'[\w-]+',job) or not re.fullmatch(r'layers-[\w-]+',folder):
        raise ValueError('Expected job and layers directory names')
    root = ROOT/'jobs'/job
    path = root/folder/'layers.json'
    if any(p.is_symlink() for p in (root.parent,root,path.parent,path)):
        raise ValueError('Use regular job evidence')
    report = json.loads(path.read_text())
    if report['job']!=job or report['method']!='layers-v1':
        raise ValueError('Report mismatch')
    for key,digest in report['files'].items():
        if Path(key).name!=key or (root/key).is_symlink() or workflow.digest(root/key)!=digest:
            raise ValueError('Changed layer input')
    html = render(report)
    target = Path(tempfile.mkdtemp(dir=root,prefix='viewer-'))/'paths.html'
    target.write_text(html)
    return target


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('folder')
    print(run(**vars(parser.parse_args())))
