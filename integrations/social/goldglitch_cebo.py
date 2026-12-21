"""EL CEBO — the first 1.5 seconds of a reel are a totally unrelated, oddly satisfying 3D clip that cuts hard into our hook.

The thumb stops for the satisfying thing; the hard cut (glitch + record-scratch) is the pattern interrupt; our hook lands
while the viewer is still asking "¿qué?". Everything is generated here (three.js + synthesized sound): no stock footage,
no copyrighted clips, no money imagery (piggy banks, cash, coins) — the brand never promises money.

Clips (random per video, deterministic per name):
  domino   a spiral of glossy dominoes falling one after another, clack-clack-clack
  prensa   a hydraulic press squashes a glossy ball until it bursts into confetti
  corte    a block of kinetic sand sliced into falling slices, shhk-shhk
  torre    a steel ball smashes a tower of cubes that fly everywhere
Whether a reel gets a cebo is chosen and measured by the method's bandit (goldglitch_metodo.cebo_para).
    REDES_CEBO=0 turns it off · REDES_CEBO=1 forces it on every reel · default: the bandit decides
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "redes_salida", "cebo")
FPS, SECS, W, H = 30, 1.5, 1080, 1920
SR = 48000
VARIANTS = ("domino", "prensa", "corte", "torre")
ACTIVE = False            # set by the pipeline for the piece being built (goldglitch_social._build)


def activar(on: bool | None) -> None:
    global ACTIVE
    mode = os.environ.get("REDES_CEBO", "" if os.environ.get("REDES_ESTILO", "editorial") != "editorial" else "0")
    ACTIVE = False if mode == "0" else True if mode == "1" else bool(on)


def _ff() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg") or "ffmpeg"


# ------------------------------------------------------------------------------------------------ the 3D clips
SCENE = r"""<!doctype html><html><head><meta charset='utf-8'><style>html,body{margin:0;width:1080px;height:1920px;background:#0b0b10;overflow:hidden}
canvas{display:block}</style></head><body>__HEAD__
<script type="module">
import * as THREE from 'three';
import {RoomEnvironment} from 'egg/RoomEnvironment';
const V='__VARIANT__';let s=__SEED__;const rnd=()=>{s=(s*1664525+1013904223)>>>0;return s/4294967296};
const R=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});R.setSize(1080,1920,false);R.setPixelRatio(1);
R.toneMapping=THREE.ACESFilmicToneMapping;R.toneMappingExposure=0.82;R.outputColorSpace=THREE.SRGBColorSpace;R.shadowMap.enabled=true;
document.body.appendChild(R.domElement);
const S=new THREE.Scene();const pm=new THREE.PMREMGenerator(R);S.environment=pm.fromScene(new RoomEnvironment(),0.04).texture;
const bgs=['#f3d6e4','#d7ecf7','#e8f5d8','#fbe9c9','#e6dcf7'];S.background=new THREE.Color(bgs[Math.floor(rnd()*bgs.length)]);
const cam=new THREE.PerspectiveCamera(38,1080/1920,0.1,200);
const sun=new THREE.DirectionalLight(0xffffff,2.6);sun.position.set(4,10,6);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
Object.assign(sun.shadow.camera,{left:-8,right:8,top:8,bottom:-8});S.add(sun,new THREE.HemisphereLight(0xffffff,0x888888,0.8));
const floor=new THREE.Mesh(new THREE.PlaneGeometry(80,80),new THREE.MeshStandardMaterial({color:S.background.clone().multiplyScalar(0.92),roughness:.6}));
floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;S.add(floor);
const pal=[0xff1f5a,0x0d9bff,0xffb800,0x12c95b,0x7a3cff,0xff5a1a];
const glossy=c=>new THREE.MeshPhysicalMaterial({color:c,roughness:.18,metalness:0,clearcoat:1,clearcoatRoughness:.08});
const ease=x=>x<=0?0:x>=1?1:x*x*(3-2*x);
let draw=()=>{};
if(V==='domino'){
 const N=34,pieces=[];
 for(let i=0;i<N;i++){const a=i*0.21,r=2.2+i*0.075;const g=new THREE.BoxGeometry(.5,1.4,.16);g.translate(0,.7,0);
  const m=new THREE.Mesh(g,glossy(pal[i%pal.length]));m.position.set(Math.cos(a)*r,0,Math.sin(a)*r);m.rotation.y=-a;m.castShadow=true;S.add(m);pieces.push(m)}
 draw=t=>{pieces.forEach((m,i)=>{const k=ease((t-0.08-i*0.036)/0.13);m.rotation.z=k*1.32});
  const f=Math.min(N-1,Math.max(0,Math.floor((t-0.08)/0.036)));const p=pieces[f].position;
  cam.position.set(p.x*1.1+3.4,3.6,p.z*1.1+5.6);cam.lookAt(p.x*0.7,0.5,p.z*0.7)};
}else if(V==='prensa'){
 const ball=new THREE.Mesh(new THREE.SphereGeometry(1.1,96,64),glossy(pal[Math.floor(rnd()*pal.length)]));ball.position.y=1.1;ball.castShadow=true;S.add(ball);
 const steel=new THREE.MeshStandardMaterial({color:0xb8bcc4,metalness:1,roughness:.25});
 const plate=new THREE.Mesh(new THREE.CylinderGeometry(1.9,1.9,.45,64),steel);plate.castShadow=true;S.add(plate);
 const rod=new THREE.Mesh(new THREE.CylinderGeometry(.35,.35,12,32),steel);S.add(rod);
 const base=new THREE.Mesh(new THREE.CylinderGeometry(2.1,2.1,.2,64),steel);base.position.y=.1;S.add(base);
 const n=420,pos=new Float32Array(n*3),vel=[],cols=new Float32Array(n*3);
 for(let i=0;i<n;i++){const th=rnd()*6.283,ph=Math.acos(2*rnd()-1),sp=3+rnd()*5;vel.push([Math.sin(ph)*Math.cos(th)*sp,Math.abs(Math.cos(ph))*sp*1.2,Math.sin(ph)*Math.sin(th)*sp]);
  const c=new THREE.Color(pal[i%pal.length]);cols.set([c.r,c.g,c.b],i*3)}
 const pg=new THREE.BufferGeometry();pg.setAttribute('position',new THREE.BufferAttribute(pos,3));pg.setAttribute('color',new THREE.BufferAttribute(cols,3));
 const conf=new THREE.Points(pg,new THREE.PointsMaterial({size:.16,vertexColors:true}));conf.visible=false;S.add(conf);
 draw=t=>{const touch=0.5,burst=1.05;const yTop=t<touch?6-(6-2.2)*ease(t/touch):Math.max(0.42,2.2-(2.2-0.42)*((t-touch)/(burst-touch)));
  plate.position.y=yTop+.225;rod.position.y=yTop+6.4;
  if(t<burst){const sq=Math.min(1,yTop/2.2);ball.scale.set(1+(1-sq)*0.95,sq,1+(1-sq)*0.95);ball.position.y=1.1*sq+0.2;ball.visible=true;conf.visible=false}
  else{ball.visible=false;conf.visible=true;const d=t-burst;for(let i=0;i<n;i++){const v=vel[i];pos[i*3]=v[0]*d;pos[i*3+1]=Math.max(0.05,0.5+v[1]*d-4.9*d*d);pos[i*3+2]=v[2]*d}pg.attributes.position.needsUpdate=true}
  cam.position.set(Math.sin(t*0.4)*1.2,2.4+t*0.3,7.5-t*0.8);cam.lookAt(0,1.2,0)};
}else if(V==='corte'){
 // kinetic sand in rainbow layers, sliced from the camera side: each slice tips toward the lens showing its layers
 const tc=document.createElement('canvas');tc.width=256;tc.height=512;const g2=tc.getContext('2d');
 const lay=[...pal].sort(()=>rnd()-.5);for(let i=0;i<8;i++){g2.fillStyle='#'+new THREE.Color(lay[i%lay.length]).getHexString();g2.fillRect(0,i*64,256,64)}
 for(let i=0;i<9000;i++){g2.fillStyle=rnd()>.5?'rgba(255,255,255,.18)':'rgba(0,0,0,.14)';g2.fillRect(rnd()*256,rnd()*512,2,2)}
 const tex=new THREE.CanvasTexture(tc);tex.colorSpace=THREE.SRGBColorSpace;
 const sand=new THREE.MeshStandardMaterial({map:tex,roughness:.95});
 const n=11,sl=[],x0=-1.45,w=.27;
 for(let i=0;i<n;i++){const g=new THREE.BoxGeometry(w-.01,1.6,1.6);g.translate(-(w-.01)/2,.8,0);const m=new THREE.Mesh(g,sand);
  m.position.x=x0+(i+1)*w;m.castShadow=true;S.add(m);sl.push(m)}
 const knife=new THREE.Mesh(new THREE.BoxGeometry(.03,2.6,2.2),new THREE.MeshStandardMaterial({color:0xdfe3ea,metalness:1,roughness:.15}));S.add(knife);
 const step=0.12;
 draw=t=>{const k=Math.min(n-1,Math.floor(t/step)),ph=(t%step)/step;knife.position.set(x0+(n-1-k)*w,2.9-2.1*Math.min(1,ph*1.6),0);
  sl.forEach((m,i)=>{const order=n-1-i;const fall=ease((t-(order+1)*step+0.02)/0.16);m.rotation.z=-fall*1.52});
  cam.position.set(3.4,2.6,4.6);cam.lookAt(0.2,.6,0)};
}else{
 const cubes=[],data=[];
 for(let y=0;y<9;y++)for(let x=0;x<3;x++)for(let z=0;z<3;z++){const m=new THREE.Mesh(new THREE.BoxGeometry(.42,.42,.42),glossy(pal[(x+y+z)%pal.length]));
  const p=new THREE.Vector3((x-1)*.44,.21+y*.44,(z-1)*.44);m.position.copy(p);m.castShadow=true;S.add(m);cubes.push(m);
  const dir=new THREE.Vector3(p.x+0.6+rnd()*.4,p.y*0.25+rnd()*1.5,p.z*1.2+(rnd()-.5));data.push({p,v:dir.multiplyScalar(2.5+rnd()*2.5),r:[rnd()*8,rnd()*8,rnd()*8]})}
 const ball=new THREE.Mesh(new THREE.SphereGeometry(.55,64,48),new THREE.MeshStandardMaterial({color:0x9aa0aa,metalness:1,roughness:.12}));ball.castShadow=true;S.add(ball);
 const hit=0.45;
 draw=t=>{ball.position.set(-5+11*Math.min(t,2)/1.0*0.9,1.4,0);
  cubes.forEach((m,i)=>{const d=data[i],dt=Math.max(0,t-hit-(d.p.y<2?0.0:0.03));if(dt===0){m.position.copy(d.p);m.rotation.set(0,0,0);return}
   const y=d.p.y+d.v.y*dt-4.9*dt*dt;m.position.set(d.p.x+d.v.x*dt,Math.max(.21,y),d.p.z+d.v.z*dt);m.rotation.set(d.r[0]*dt,d.r[1]*dt,d.r[2]*dt)});
  cam.position.set(2.2,2.3,7.2);cam.lookAt(0.6,1.8,0)};
}
window.__cebo=t=>{draw(t);R.render(S,cam)};window.__ready=true;
</script></body></html>"""


def _frames(variant: str, seed: int, folder: str) -> int:
    import goldglitch_tres as T3
    html = SCENE.replace("__HEAD__", T3._head()).replace("__VARIANT__", variant).replace("__SEED__", str(seed))
    from playwright.sync_api import sync_playwright
    n = int(FPS * SECS)
    os.makedirs(folder, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", "--enable-webgl"])
        pg = b.new_page(viewport={"width": W, "height": H})
        pg.set_content(html, wait_until="load")
        pg.wait_for_function("window.__ready===true", timeout=30000)
        for i in range(n):
            t = i / FPS
            pg.evaluate(f"window.__cebo({t:.4f})")
            pg.screenshot(path=os.path.join(folder, f"{i:04d}.jpg"), type="jpeg", quality=92)
        b.close()
    return n


# ------------------------------------------------------------------------------------------------ the sound
def _noise(n, rng):
    return rng.standard_normal(n)


def _env(n, a=0.002, d=0.05):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def _click(rng, freq=2400, d=0.012, gain=0.6):
    n = int(SR * 0.05)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * freq * t) * 0.5 + _noise(n, rng) * 0.6) * _env(n, 0.0005, d)
    return x * gain


def _sound(variant: str, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(SR * SECS)
    x = np.zeros(n)

    def put(sig, at):
        i = int(at * SR)
        if i < n:
            k = min(len(sig), n - i)
            x[i:i + k] += sig[:k]

    if variant == "domino":
        for i in range(34):
            put(_click(rng, 1800 + i * 25, 0.01, 0.5), 0.08 + i * 0.036 + 0.12)
    elif variant == "prensa":
        t = np.arange(int(SR * 1.05)) / SR
        hum = np.sin(2 * np.pi * (55 + 30 * t) * t) * 0.25 + np.convolve(_noise(len(t), rng), np.ones(40) / 40, "same") * 0.3
        put(hum * np.minimum(1, t * 3), 0)
        boom = (np.sin(2 * np.pi * 70 * np.arange(int(SR * .4)) / SR) + _noise(int(SR * .4), rng) * 0.9) * _env(int(SR * .4), 0.001, 0.09)
        put(boom * 0.9, 1.05)
    elif variant == "corte":
        for i in range(11):
            m = int(SR * 0.09)
            sweep = np.convolve(_noise(m, rng), np.ones(6) / 6, "same") * np.hanning(m)
            put(sweep * 0.7, i * 0.12 + 0.05)
            put(_click(rng, 300, 0.03, 0.35), (i + 1) * 0.12 + 0.12)
    else:
        t = np.arange(int(SR * 0.45)) / SR
        put(np.convolve(_noise(len(t), rng), np.ones(80) / 80, "same") * np.minimum(1, t * 4) * 0.5, 0)
        crash = _noise(int(SR * .7), rng) * _env(int(SR * .7), 0.001, 0.18)
        put(crash * 0.8 + np.sin(2 * np.pi * 60 * np.arange(len(crash)) / SR) * _env(len(crash), 0.001, 0.12) * 0.6, 0.45)
        for _ in range(20):
            put(_click(rng, rng.uniform(900, 2600), 0.008, 0.25), 0.6 + rng.uniform(0, 0.8))
    # the cut: a record scratch in the last 0.14 s
    m = int(SR * 0.14)
    tt = np.arange(m) / SR
    scratch = np.sin(2 * np.pi * (900 - 5000 * tt) * tt) * 0.5 + np.sign(np.sin(2 * np.pi * 120 * tt)) * 0.25
    x[n - m:] = x[n - m:] * 0.3 + scratch * np.linspace(1, 0.4, m)
    x = np.tanh(x * 1.4) * 0.8
    return np.stack([x, x], 1)


def _wav(path: str, a: np.ndarray) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


# ------------------------------------------------------------------------------------------------ build + prepend
def _probe(path: str) -> tuple[int, int]:
    out = subprocess.run([_ff(), "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    import re
    m = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", out)
    return (int(m.group(1)), int(m.group(2))) if m else (W, H)


def clip(name: str, variant: str | None = None) -> str | None:
    """The cebo for a video name (cached): mp4 1080×1920 30 fps with its sound."""
    seed = int(hashlib.md5(name.encode()).hexdigest()[:8], 16)
    variant = variant if variant in VARIANTS else VARIANTS[seed % len(VARIANTS)]
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f"{variant}_{seed % 997}.mp4")
    if os.path.exists(out):
        return out
    folder = os.path.join(OUT, f"_f_{variant}_{seed % 997}")
    _frames(variant, seed, folder)
    wav = folder + ".wav"
    _wav(wav, _sound(variant, seed))
    n = int(FPS * SECS)
    # glitch on the last 4 frames: RGB split + shake + flash (the hard cut into our hook)
    g0 = n - 4
    vf = (f"rgbashift=rh=26:bh=-26:enable='gte(n,{g0})',"
          f"crop=iw-60:ih-60:'30+if(gte(n,{g0}),20*sin(n*9),0)':'30+if(gte(n,{g0}),16*cos(n*7),0)',scale={W}:{H},"
          f"eq=brightness='if(gte(n,{n - 1}),0.35,0)':eval=frame,format=yuv420p")
    subprocess.run([_ff(), "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(folder, "%04d.jpg"), "-i", wav,
                    "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-c:a", "aac", "-b:a", "192k",
                    "-ar", str(SR), "-shortest", out], check=True)
    shutil.rmtree(folder, ignore_errors=True)
    try:
        os.remove(wav)
    except OSError:
        pass
    return out


def prepend(video: str, name: str) -> str:
    """Our video with the cebo in front (same size, frame rate and audio); the original on any failure."""
    try:
        c = clip(name)
        if not c:
            return video
        w, h = _probe(video)
        out = video[:-4] + "_cebo.mp4"
        fc = (f"[0:v]scale={w}:{h}:flags=lanczos,fps=30,setsar=1,format=yuv420p[a];[1:v]fps=30,setsar=1,format=yuv420p[b];"
              f"[0:a]aresample={SR},aformat=channel_layouts=stereo[x];[1:a]aresample={SR},aformat=channel_layouts=stereo[y];"
              f"[a][x][b][y]concat=n=2:v=1:a=1[v][au]")
        subprocess.run([_ff(), "-y", "-loglevel", "error", "-i", c, "-i", video, "-filter_complex", fc, "-map", "[v]", "-map", "[au]",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", out], check=True)
        os.replace(out, video)
        print(f"  cebo: {os.path.basename(c)} antes del gancho")
        return video
    except Exception as e:
        print(f"  cebo no disponible ({e}); video sin cebo")
        return video


if __name__ == "__main__":
    import sys
    for v in (sys.argv[1:] or VARIANTS):
        print(clip(f"prueba_{v}", v))
