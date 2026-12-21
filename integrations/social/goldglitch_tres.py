"""EGG 3D — every video scene gets a real 3D world (three.js / WebGL), rendered frame by frame in the same browser.

What it adds under the scene's text (the text stays sharp on top, tilted in 3D with the camera):
  estadio    a night stadium: striped pitch with its lines, a seating bowl full of tiny lights, four floodlight towers
             with light cones, fog, gold dust in the air
  héroe      one star object per scene, so no two scenes look alike:
               número  the scene's key stat in 3D gold (extruded, bevelled, reflections) rising out of the pitch
               balón   a match ball that drops, bounces and spins
               escudos the teams' crests as gold coins that flip in (taken from the scene's own images)
  cámara     a real camera move per scene (dolly, orbit, crane, low push) with ease-out, a touch of handheld shake and a
             whip on the way out so every cut lands on motion
Deterministic: window.__tres(t, d) draws the frame for time t, so frames are sharp and the length matches the voice.
Three.js r170 (MIT) is vendored in vendor/three/ — no internet needed at render time.
    REDES_3D_WEB=0  turns the layer off (back to the flat scenes)
"""
from __future__ import annotations

import base64
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(HERE, "vendor", "three")
_CACHE: dict = {}


def enabled() -> bool:
    return os.environ.get("REDES_3D_WEB", "1") != "0" and os.path.exists(os.path.join(VENDOR, "three.module.min.js"))


def _durl(name: str) -> str:
    with open(os.path.join(VENDOR, name), "rb") as f:
        return "data:text/javascript;base64," + base64.b64encode(f.read()).decode()


def _head() -> str:
    """Import map (three + the three add-ons as data: URLs) and the font, built once per process."""
    if "head" not in _CACHE:
        imports = {"three": _durl("three.module.min.js"),
                   "egg/FontLoader": _durl("FontLoader.js"),
                   "egg/TextGeometry": _durl("TextGeometry.js"),
                   "egg/RoomEnvironment": _durl("RoomEnvironment.js")}
        with open(os.path.join(VENDOR, "helvetiker_bold.typeface.json"), encoding="utf-8") as f:
            font = f.read()
        _CACHE["head"] = (f"<script type='importmap'>{json.dumps({'imports': imports})}</script>"
                          f"<script>window.__tresReady=false;window.__tresFont={font};</script>")
    return _CACHE["head"]


JS = r"""
<style>
canvas.tres{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none}
.m-grid{display:none!important}
</style>
<script type="module">
import * as THREE from 'three';
import {FontLoader} from 'egg/FontLoader';
import {TextGeometry} from 'egg/TextGeometry';
import {RoomEnvironment} from 'egg/RoomEnvironment';
const W=document.body.clientWidth||1080, H=document.body.clientHeight||1920;
const meta=window.__meta||{}, sc=window.__scene||[0,1], look=window.__look||'';
// ---------- deterministic randomness (same scene = same frames)
let seed=0;const key=(meta.say||'')+'|'+sc[0]+'|'+look;for(let i=0;i<key.length;i++)seed=(seed*31+key.charCodeAt(i))>>>0;
const rnd=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296};
const E=x=>x>=1?1:x<=0?0:1-Math.pow(2,-10*x);                 // ease-out expo
const S=x=>x<=0?0:x>=1?1:x*x*(3-2*x);
const spring=x=>x<=0?0:x>=1.6?1:1-Math.exp(-6*x)*Math.cos(9*x); // overshoot then settle
// ---------- where the canvas goes: above the full-bleed background layers, under the content
const cv=document.createElement('canvas');cv.className='tres';cv.width=W;cv.height=H;
const full=e=>{const r=e.getBoundingClientRect(),cs=getComputedStyle(e);return (cs.position==='absolute'||cs.position==='fixed')&&r.width>=W*.9&&r.height>=H*.85};
// engines that draw their own full-screen root on top of everything (pop, alerta, real): the 3D goes inside it
const host=[...document.body.children].filter(e=>e.tagName==='DIV'&&getComputedStyle(e).position==='fixed'&&full(e)&&+getComputedStyle(e).zIndex>=10).pop()||document.body;
let after=null;
for(const k of [...host.children]){if(k.tagName==='SCRIPT'||k.tagName==='STYLE')continue;
 if(k.tagName!=='CANVAS'&&full(k)&&!(k.textContent||'').trim())after=k;else break}
if(after)after.after(cv);else host.prepend(cv);
// a real photo or a Blender clip behind: keep it, the 3D brings only the hero and the dust
const photo=!!(meta.bg||meta.foto||document.querySelector('.rl-ph[style*=url],.pp-ph,[data-m=art]'));
document.documentElement.style.background='transparent';
// ---------- palette from the page
const pick=s=>{const e=document.querySelector(s);return e?getComputedStyle(e).color:null};
let accent=new THREE.Color('#d4af37');
const gold=new THREE.Color('#e7c25a');
// ---------- renderer / scene
const R=new THREE.WebGLRenderer({canvas:cv,antialias:true,alpha:true,preserveDrawingBuffer:true,powerPreference:'high-performance'});
R.setPixelRatio(1);R.setSize(W,H,false);R.toneMapping=THREE.ACESFilmicToneMapping;R.toneMappingExposure=1.35;
R.outputColorSpace=THREE.SRGBColorSpace;R.setClearColor(0x000000,0);
const scene=new THREE.Scene();scene.fog=new THREE.FogExp2(0x070a12,0.009);
const pm=new THREE.PMREMGenerator(R);scene.environment=pm.fromScene(new RoomEnvironment(),0.04).texture;
const cam=new THREE.PerspectiveCamera(36,W/H,0.1,600);
scene.add(new THREE.HemisphereLight(0xbfd4ff,0x0a0806,0.55));
const key1=new THREE.DirectionalLight(0xfff1d0,2.4);key1.position.set(6,14,8);scene.add(key1);
const rim=new THREE.DirectionalLight(0x9fb8ff,1.4);rim.position.set(-8,6,-10);scene.add(rim);
const spot=new THREE.SpotLight(0xfff0cc,260,80,0.5,0.6,1.6);spot.position.set(3,16,14);spot.target.position.set(0,2,0);scene.add(spot,spot.target);
const world=new THREE.Group();scene.add(world);
// ---------- pitch
function pitchTex(){const c=document.createElement('canvas');c.width=1024;c.height=1536;const g=c.getContext('2d');
 for(let i=0;i<12;i++){g.fillStyle=i%2?'#0b2e19':'#0e3920';g.fillRect(0,i*128,1024,128)}
 g.strokeStyle='rgba(255,255,255,.78)';g.lineWidth=7;g.strokeRect(40,40,944,1456);
 g.beginPath();g.moveTo(40,768);g.lineTo(984,768);g.stroke();g.beginPath();g.arc(512,768,130,0,Math.PI*2);g.stroke();
 g.strokeRect(262,40,500,230);g.strokeRect(262,1266,500,230);g.strokeRect(392,40,240,90);g.strokeRect(392,1406,240,90);
 g.fillStyle='rgba(255,255,255,.85)';g.beginPath();g.arc(512,768,8,0,7);g.fill();
 const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=8;return t}
const pitch=new THREE.Mesh(new THREE.PlaneGeometry(68,105),new THREE.MeshStandardMaterial({map:pitchTex(),roughness:.85,metalness:0}));
pitch.rotation.x=-Math.PI/2;world.add(pitch);
const apron=new THREE.Mesh(new THREE.PlaneGeometry(400,400),new THREE.MeshStandardMaterial({color:0x0a1a10,roughness:1}));
apron.rotation.x=-Math.PI/2;apron.position.y=-0.02;world.add(apron);
// ---------- night sky (the world is opaque: it replaces the flat 2D backgrounds)
function skyTex(){const c=document.createElement('canvas');c.width=16;c.height=512;const g=c.getContext('2d');
 const r=g.createLinearGradient(0,0,0,512);r.addColorStop(0,'#010205');r.addColorStop(.42,'#060a14');r.addColorStop(.5,'#1a2236');
 r.addColorStop(.53,'#2a2416');r.addColorStop(1,'#050403');g.fillStyle=r;g.fillRect(0,0,16,512);
 const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t}
const sky=new THREE.Mesh(new THREE.SphereGeometry(300,48,24),new THREE.MeshBasicMaterial({map:skyTex(),side:THREE.BackSide,fog:false,depthWrite:false}));
world.add(sky);
// ---------- seating bowl with crowd lights
function crowdTex(){const c=document.createElement('canvas');c.width=2048;c.height=256;const g=c.getContext('2d');
 g.fillStyle='#07080b';g.fillRect(0,0,2048,256);for(let i=0;i<5200;i++){const a=rnd();
 g.fillStyle=a>.985?'rgba(255,245,210,.95)':a>.9?'rgba(212,175,55,.55)':'rgba(120,130,160,.35)';
 g.fillRect(rnd()*2048,rnd()*256,2,2)}
 for(let y=0;y<256;y+=22){g.fillStyle='rgba(0,0,0,.35)';g.fillRect(0,y,2048,5)}
 const t=new THREE.CanvasTexture(c);t.wrapS=THREE.RepeatWrapping;t.repeat.set(3,1);t.colorSpace=THREE.SRGBColorSpace;return t}
const bowl=new THREE.Mesh(new THREE.CylinderGeometry(92,70,30,96,1,true),
 new THREE.MeshBasicMaterial({map:crowdTex(),side:THREE.BackSide,fog:true}));bowl.position.y=13;bowl.scale.z=1.25;world.add(bowl);
// ---------- floodlights: towers, glowing heads, light cones
function glowTex(){const c=document.createElement('canvas');c.width=c.height=128;const g=c.getContext('2d');
 const r=g.createRadialGradient(64,64,0,64,64,64);r.addColorStop(0,'rgba(255,255,255,1)');r.addColorStop(.25,'rgba(255,240,200,.8)');
 r.addColorStop(1,'rgba(255,220,150,0)');g.fillStyle=r;g.fillRect(0,0,128,128);return new THREE.CanvasTexture(c)}
const glow=glowTex();
const towers=[[-46,-62],[46,-62],[-46,62],[46,62]];
for(const [x,z] of towers){
 const pole=new THREE.Mesh(new THREE.CylinderGeometry(.5,.8,40,8),new THREE.MeshStandardMaterial({color:0x22252b,metalness:.6,roughness:.5}));
 pole.position.set(x,20,z);world.add(pole);
 const head=new THREE.Sprite(new THREE.SpriteMaterial({map:glow,color:0xfff3d6,blending:THREE.AdditiveBlending,depthWrite:false,fog:false}));
 head.position.set(x,41,z);head.scale.set(22,22,1);world.add(head);
 const cone=new THREE.Mesh(new THREE.ConeGeometry(16,46,32,1,true),new THREE.MeshBasicMaterial({color:0xfff1c8,transparent:true,opacity:.055,
  blending:THREE.AdditiveBlending,depthWrite:false,side:THREE.DoubleSide,fog:false}));
 cone.position.set(x*.62,19,z*.62);cone.lookAt(x,41,z);cone.rotateX(Math.PI/2);world.add(cone)}
world.visible=!photo;if(photo)scene.fog=null;
// ---------- gold dust (near = big = fast)
const N=900,pos=new Float32Array(N*3),spd=new Float32Array(N);
for(let i=0;i<N;i++){pos[i*3]=(rnd()-.5)*60;pos[i*3+1]=rnd()*22;pos[i*3+2]=(rnd()-.5)*60;spd[i]=.2+rnd()*.8}
const pg=new THREE.BufferGeometry();pg.setAttribute('position',new THREE.BufferAttribute(pos.slice(),3));
const dust=new THREE.Points(pg,new THREE.PointsMaterial({map:glow,size:.35,color:0xffd77a,transparent:true,opacity:.85,
 blending:THREE.AdditiveBlending,depthWrite:false,sizeAttenuation:true}));scene.add(dust);
// ---------- the hero of this scene
const hero=new THREE.Group();hero.position.set(0,0,0);scene.add(hero);
const goldMat=new THREE.MeshStandardMaterial({color:gold,metalness:1,roughness:.22,envMapIntensity:1.6});
const say=(meta.say||'')+' '+((document.querySelector('[data-m=big]')||{}).textContent||'');
const m=say.match(/(\d{1,3})\s?(%|por ciento)/i)||say.match(/(\d{1,2})\s?(de cada)\s?(\d{2,3})/i)||say.match(/\b(\d{1,2})\s?(-|a)\s?(\d{1,2})\b/)||say.match(/\b(\d{1,4})\b/);
let stat='';if(m){stat=m[2]&&/%|por/.test(m[2])?m[1]+'%':m[2]&&/cada/.test(m[2])?m[1]+'/'+m[3]:m[3]?m[1]+'-'+m[3]:m[1]}
const crests=[...document.querySelectorAll('img')].map(i=>i.src).filter(s=>s&&s.length>200).slice(0,2);
const domBig=[...document.querySelectorAll('[data-m=big],.pp-big,.al-big,.rl-big')].map(e=>e.textContent).join(' ');
let kind=['balon','escudos','numero'][sc[0]%3];
if(sc[0]===0)kind=stat?'numero':'balon';
if(kind==='escudos'&&crests.length===0)kind=stat?'numero':'balon';
if(kind==='numero'&&!stat)kind='balon';
if(sc[0]>0&&kind==='numero'&&domBig.includes(stat.split('/')[0]))kind=crests.length?'escudos':'balon';   // never the same number twice
if(window.__ed&&kind==='balon')kind=crests.length?'escudos':(stat&&!domBig.includes(stat.split('/')[0])?'numero':'nada');   // editorial: no cartoon ball
const parts=[];
async function build(){
 if(kind==='numero'){
  const font=new FontLoader().parse(window.__tresFont);
  const g=new TextGeometry(stat,{font,size:2.4,depth:0.9,curveSegments:10,bevelEnabled:true,bevelThickness:.18,bevelSize:.11,bevelSegments:5});
  g.computeBoundingBox();const b=g.boundingBox;g.translate(-(b.max.x+b.min.x)/2,0,-(b.max.z+b.min.z)/2);
  const mesh=new THREE.Mesh(g,goldMat);hero.add(mesh);parts.push(mesh);
  const halo=new THREE.Sprite(new THREE.SpriteMaterial({map:glow,color:0xffcf6a,blending:THREE.AdditiveBlending,depthWrite:false,opacity:.5,transparent:true}));
  halo.scale.set(16,10,1);halo.position.set(0,1.8,-1.5);hero.add(halo);
 }else if(kind==='balon'){
  const ball=new THREE.Group();
  ball.add(new THREE.Mesh(new THREE.SphereGeometry(1.4,64,48),new THREE.MeshStandardMaterial({color:0xf4f4f0,roughness:.35,metalness:0})));
  const ico=new THREE.IcosahedronGeometry(1.41,0),p=ico.getAttribute('position'),seen=new Set(),black=new THREE.MeshStandardMaterial({color:0x111214,roughness:.45});
  for(let i=0;i<p.count;i++){const v=new THREE.Vector3().fromBufferAttribute(p,i);const k=v.toArray().map(x=>x.toFixed(2)).join();if(seen.has(k))continue;seen.add(k);
   const pent=new THREE.Mesh(new THREE.CircleGeometry(.5,5),black);pent.position.copy(v.normalize().multiplyScalar(1.405));pent.lookAt(v.clone().multiplyScalar(3));ball.add(pent)}
  hero.add(ball);parts.push(ball);
 }else{
  const ld=new THREE.TextureLoader();
  const tex=await Promise.all(crests.map(s=>new Promise(r=>ld.load(s,t=>{t.colorSpace=THREE.SRGBColorSpace;r(t)},undefined,()=>r(null)))));
  tex.forEach((t,i)=>{const face=new THREE.MeshStandardMaterial({map:t,roughness:.4,metalness:.1,color:0xffffff});
   const base=new THREE.MeshStandardMaterial({color:0xf3efe4,roughness:.5});
   const coin=new THREE.Group();
   coin.add(new THREE.Mesh(new THREE.CylinderGeometry(2,2,.42,72),[goldMat,base,base]));
   const disc=new THREE.Mesh(new THREE.CircleGeometry(1.72,72),face);disc.position.y=.215;disc.rotation.x=-Math.PI/2;coin.add(disc);
   const back=disc.clone();back.position.y=-.215;back.rotation.x=Math.PI/2;coin.add(back);
   coin.rotation.x=Math.PI/2;const holder=new THREE.Group();holder.add(coin);holder.userData.side=tex.length>1?(i?1:-1):0;hero.add(holder);parts.push(holder)});
 }
}
// ---------- framing
let hw=3,hh=3,cy=2.2,D=12,targetY=H*0.62;
function frame(){
 hero.updateMatrixWorld(true);const b=new THREE.Box3();parts.forEach(o=>b.expandByObject(o));
 if(!b.isEmpty()){const sz=b.getSize(new THREE.Vector3());hw=Math.max(1,sz.x);hh=Math.max(1,sz.y)}
 cy=kind==='numero'?0.9+hh/2:kind==='balon'?1.45:2.4;
 const tv=Math.tan(THREE.MathUtils.degToRad(36/2)),th=tv*W/H;
 D=Math.max(hw/(1.6*th),hh/(0.5*tv));
 // the band with the least text on screen (the hero goes there, the text stays readable)
 const strips=new Array(16).fill(0),sh=H/16;
 const root=host===document.body?document.body:host;
 root.querySelectorAll('*').forEach(e=>{if(e===cv||!e.childNodes.length)return;
  const own=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())||e.tagName==='IMG'||e.classList.contains('card');if(!own)return;
  const r=e.getBoundingClientRect();if(r.width<4||r.height<4||r.width>W*0.98&&r.height>H*0.9)return;
  for(let i=0;i<16;i++){const a=Math.max(r.top,i*sh),z=Math.min(r.bottom,(i+1)*sh);if(z>a)strips[i]+=(z-a)*Math.min(r.width,W)/(sh*W)}});
 let best=1e9;for(let i=2;i<=11;i++){const c=strips.slice(i,i+5).reduce((x,y)=>x+y,0);if(c<best-0.05){best=c;targetY=(i+2.5)*sh}}
}
const variant=(sc[0]+Math.floor(rnd()*4))%4;
const V=new THREE.Vector3();
function camAt(p){
 let dir,f;
 if(variant===0){dir=[0,0.16,1];f=1.75-0.75*p}
 else if(variant===1){const a=-0.75+1.5*p;dir=[Math.sin(a),0.2,Math.cos(a)];f=1.12}
 else if(variant===2){dir=[0.38-0.26*p,0.95-0.75*p,0.7+0.3*p];f=1.6-0.6*p}
 else{dir=[-0.32+0.2*p,0.04,1];f=1.5-0.5*p}
 const l=Math.hypot(...dir);V.set(dir[0]/l*D*f,cy+dir[1]/l*D*f,dir[2]/l*D*f);if(V.y<0.35)V.y=0.35;
 return V}
// ---------- the 3D tilt of the page's own content
const stages=[...document.querySelectorAll('[data-m=stage]')];
const tilt=stages.length?stages:[...document.querySelectorAll('.wrap')].slice(0,1);
const cards=[];
function dom(t,d,yaw,pitchA){
 const k=E(t/0.55),out=d-t<0.22?(0.22-(d-t))/0.22:0;
 const els=tilt.length?tilt:cards;
 els.forEach((el,i)=>{const prev=el.__tresT||'';let base=el.style.transform||'';if(prev&&base.startsWith(prev))base=base.slice(prev.length);
  const z=(1-k)*-420+(cards.length?Math.sin(t*1.1+i)*14:0),rx=(1-k)*22+pitchA,ry=yaw+(1-k)*(i%2?-10:10)+out*-18;
  const mine='perspective(1600px) translateZ('+z.toFixed(1)+'px) rotateX('+rx.toFixed(2)+'deg) rotateY('+ry.toFixed(2)+'deg) ';
  el.style.transform=mine+base;el.__tresT=mine;el.style.transformStyle='preserve-3d'})}
// ---------- one frame
window.__tres=(t,d)=>{
 const p=E(Math.min(1,t/Math.max(1.2,d*0.9)));
 const c=camAt(p).clone();
 c.x+=Math.sin(t*1.7)*.05+Math.sin(t*3.1)*.03;c.y+=Math.sin(t*2.3)*.04;           // handheld
 const out=d-t<0.22?(0.22-(d-t))/0.22:0;                                              // whip on the way out
 const look=new THREE.Vector3(0,cy,0);
 cam.position.copy(c);cam.lookAt(look);cam.rotateY(-out*out*0.55);cam.rotateZ(Math.sin(t*0.8)*0.012);
 cam.fov=36+out*14;cam.setViewOffset(W,H,0,H/2-targetY,W,H);cam.updateProjectionMatrix();
 // hero motion
 if(kind==='numero'){const s=spring(t/0.9);hero.position.y=-3.6+3.6*Math.min(1.08,s)+0.9;hero.rotation.y=Math.sin(t*0.9)*0.35+(1-S(t/0.9))*1.2;hero.scale.setScalar(0.4+0.6*Math.min(1,S(t/0.6)))}
 else if(kind==='balon'){const b=parts[0];if(b){const tt=Math.max(0,t-0.05);const drop=Math.max(0,8*Math.exp(-2.2*tt)*Math.abs(Math.cos(tt*5.2)));
  b.position.set(Math.sin(t*0.7)*0.6,1.45+drop,0);b.rotation.set(t*2.1,t*3.2,t*0.6)}}
 else{parts.forEach((h,i)=>{const s=h.userData.side||0,k=spring((t-0.12*i)/0.9);h.position.set(s*2.7,2.4+Math.sin(t*1.4+i)*0.15,0);
  h.rotation.set(0,(1-Math.min(1,k))*Math.PI*3+Math.sin(t*1.2+i)*0.25,s*0.08);h.scale.setScalar(Math.max(0.01,Math.min(1.05,k)))})}
 // dust drift
 const a=pg.getAttribute('position');for(let i=0;i<N;i++){a.array[i*3+1]=(pos[i*3+1]+t*spd[i]*0.8)%22;a.array[i*3]=pos[i*3]+Math.sin(t*0.5+i)*0.3}a.needsUpdate=true;
 R.render(scene,cam);
 dom(t,d,(c.x/10)*-9,(c.y-3)*0.6);
};
build().then(()=>{frame();window.__tresReady=true;window.__tres(0,1)}).catch(e=>{console.error('tres',e);window.__tresReady=true});
</script>
"""


def inject(html: str) -> str:
    """The 3D layer for one scene's HTML (right before </body>)."""
    if not enabled():
        return html
    layer = _head() + JS
    return html.replace("</body>", layer + "</body>", 1) if "</body>" in html else html + layer
