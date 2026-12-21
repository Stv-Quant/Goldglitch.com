"""EGG motion · motor "real": fotografía real de estadios (panorámicas CC0 de Poly Haven) con cámara viva.

Python prepara el fondo: descarga una vez la panorámica 360° (redes_fondos/), la proyecta en perspectiva hacia
un ángulo distinto en cada escena (yaw) y la entrega a la página como imagen. La página la mueve como una cámara
(Ken Burns con paralaje), le pone grano de película, luz, clima y la gráfica según el formato:
  tv          gráfica de transmisión deportiva: barra inferior, chapa "EN VIVO", cifras grandes en placas inclinadas
  documental  serif elegante, líneas finas, viñeta, tono cálido
  cine        franjas de cine, título espaciado al centro, teal & orange
  noticia     zócalo de noticiero, rótulo rojo, reloj
  deporte     itálicas condensadas sobre losas de color en diagonal, energía de promo deportiva
Parámetros (fmt): estilo, grade (teal|calido|frio|bn|noche|vivo), clima (lluvia|niebla|ninguno), hdris, acento.
"""
from __future__ import annotations

import base64
import hashlib
import math
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "redes_fondos")
REAL_LOOKS = ("real",)
HDRIS = {   # Poly Haven, CC0: free for any use, no attribution required
    "dia": ["stadium_01", "orlando_stadium"],
    "nublado": ["suburban_football_field", "suburban_soccer_park", "stadium_exterior"],
    "noche": ["modern_buildings_night", "dresden_station_night", "cobblestone_street_night"],
}
URL = "https://dl.polyhaven.org/file/ph-assets/HDRIs/extra/Tonemapped%20JPG/{}.jpg"


def _pano(name: str) -> str | None:
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f"{name}.jpg")
    if not os.path.exists(p) or os.path.getsize(p) < 100_000:
        try:
            req = urllib.request.Request(URL.format(name), headers={"User-Agent": "EGG-social/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r, open(p + ".part", "wb") as f:
                f.write(r.read())
            os.replace(p + ".part", p)
        except Exception:
            return None
    return p


def vista(name: str, yaw: float, pitch: float = -4.0, fov: float = 78.0, W: int = 1240, H: int = 2200) -> str | None:
    """Perspective view of a 360° panorama (degrees). Cached JPEG path."""
    out = os.path.join(CACHE, f"v_{name}_{int(yaw)}_{int(pitch)}_{int(fov)}_{W}.jpg")
    if os.path.exists(out):
        return out
    src = _pano(name)
    if not src:
        return None
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(src).convert("RGB")
    if im.width > 4096:
        im = im.resize((4096, 2048), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32)
    h, w = a.shape[:2]
    f = (W / 2) / math.tan(math.radians(fov) / 2)
    xs, ys = np.meshgrid(np.arange(W) - W / 2 + 0.5, np.arange(H) - H / 2 + 0.5)
    dx, dy, dz = xs, -ys, np.full_like(xs, f)
    p, yw = math.radians(pitch), math.radians(yaw)
    dy, dz = dy * math.cos(p) + dz * math.sin(p), -dy * math.sin(p) + dz * math.cos(p)
    dx, dz = dx * math.cos(yw) + dz * math.sin(yw), -dx * math.sin(yw) + dz * math.cos(yw)
    lon = np.arctan2(dx, dz)
    lat = np.arctan2(dy, np.sqrt(dx * dx + dz * dz))
    u = (lon / (2 * math.pi) + 0.5) * w - 0.5
    v = (0.5 - lat / math.pi) * h - 0.5
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = (u - u0)[..., None], (v - v0)[..., None]
    u0 %= w
    u1 = (u0 + 1) % w
    v0 = np.clip(v0, 0, h - 1)
    v1 = np.clip(v0 + 1, 0, h - 1)
    img = (a[v0, u0] * (1 - fu) * (1 - fv) + a[v0, u1] * fu * (1 - fv) + a[v1, u0] * (1 - fu) * fv + a[v1, u1] * fu * fv)
    Image.fromarray(np.clip(img, 0, 255).astype("uint8")).save(out, quality=84)
    return out


def data_uri(path: str | None) -> str:
    if not path:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(open(path, "rb").read()).decode()


def vistas(fmt: dict, n: int, key: str) -> list[str | None]:
    """One real photo per scene for this video (paths): same place, the camera turns around the stadium."""
    pool = fmt.get("hdris") or HDRIS[fmt.get("luz", "dia")]
    h = int(hashlib.md5(key.encode()).hexdigest()[:8], 16)
    name = pool[h % len(pool)]
    base = h % 360
    return [vista(name, (base + i * (47 + h % 31)) % 360, pitch=-14 + (i % 3) * 5, fov=70 if i % 2 else 62)
            for i in range(n)]


def fondos(fmt: dict, n: int, key: str) -> list[str]:
    return [data_uri(p) for p in vistas(fmt, n, key)]


REAL = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Inter:wght@500;700;900&family=Playfair+Display:ital,wght@0,700;1,700&family=Barlow+Condensed:ital,wght@1,800;1,900&display=block');
body.rl{background:#000!important}
body.rl>*:not(.rl){visibility:hidden!important}
.rl{position:fixed;inset:0;overflow:hidden;z-index:50;visibility:visible;font-family:Inter,sans-serif}
.rl-ph{position:absolute;left:-80px;top:-140px;width:1240px;height:2200px;background-size:cover;background-position:center;will-change:transform}
.rl-grade{position:absolute;inset:0}
.rl-grain{position:absolute;inset:0;opacity:.13;mix-blend-mode:overlay}
.rl-leak{position:absolute;width:1400px;height:1400px;border-radius:50%;mix-blend-mode:screen;filter:blur(40px)}
.rl-bars{position:absolute;left:0;right:0;height:250px;background:#000}
.rl-rain{position:absolute;inset:0}
.rl-big{position:absolute;left:60px;right:60px;text-align:center;color:#fff;line-height:.95}
.rl-small{position:absolute;left:80px;right:80px;text-align:center;color:#fff}
.rl-kick{position:absolute;color:#fff;white-space:nowrap}
.rl-cap{position:absolute;left:60px;right:60px;top:1420px;text-align:center;font:900 82px/1.08 Inter,sans-serif;color:#fff;
 text-shadow:0 4px 18px rgba(0,0,0,.85),0 0 2px #000;text-transform:uppercase;letter-spacing:-.01em}
.rl-cap span{display:inline-block;margin:0 .14em;position:relative}
.rl-cap .on:after{content:'';position:absolute;left:0;right:0;bottom:-8px;height:10px;background:var(--ac)}
body.rl-ed .rl-cap{top:1470px;left:96px;right:96px;font:500 50px/1.32 Inter,sans-serif;text-transform:none;letter-spacing:0;
 text-shadow:0 2px 14px rgba(0,0,0,.85)}
body.rl-ed .rl-cap span{margin:0 .1em}
body.rl-ed .rl-cap .on:after{display:none}
body.rl-ed .rl-live{display:none}
.rl-brand{position:absolute;color:#fff;font:700 30px/1 Inter,sans-serif;letter-spacing:.12em}
.rl-live{display:inline-flex;align-items:center;gap:12px;background:#d7192a;color:#fff;font:800 30px/1 Inter;padding:12px 18px;letter-spacing:.08em}
.rl-live i{width:14px;height:14px;border-radius:50%;background:#fff}
/* styles */
.s-tv .rl-big{font:700 220px/.9 Oswald,sans-serif;text-transform:uppercase;letter-spacing:-.01em;text-shadow:0 10px 40px rgba(0,0,0,.6)}
.s-tv .rl-slab{position:absolute;left:0;right:0;height:16px;background:var(--ac)}
.s-tv .rl-small{font:700 46px/1.15 Oswald;text-transform:uppercase;background:rgba(10,14,28,.88);padding:18px 26px;border-left:14px solid var(--ac);text-align:left}
.s-tv .rl-kick{left:60px;top:250px;font:700 40px/1 Oswald;background:var(--ac);color:#0b0f1d;padding:12px 22px;text-transform:uppercase}
.s-doc .rl-big{font:italic 700 170px/1 'Playfair Display',serif;text-shadow:0 6px 30px rgba(0,0,0,.7)}
.s-doc .rl-small{font:500 44px/1.35 Inter;letter-spacing:.01em;text-shadow:0 2px 14px #000}
.s-doc .rl-kick{left:50%;transform:translateX(-50%);top:300px;font:700 30px/1 Inter;letter-spacing:.42em;text-transform:uppercase;border-top:2px solid #fff;border-bottom:2px solid #fff;padding:14px 10px}
.s-cine .rl-big{font:700 150px/1 Oswald;letter-spacing:.24em;text-transform:uppercase;text-shadow:0 0 40px rgba(0,0,0,.6)}
.s-cine .rl-small{font:500 40px/1.4 Inter;letter-spacing:.18em;text-transform:uppercase;opacity:.92}
.s-cine .rl-kick{left:50%;transform:translateX(-50%);top:290px;font:500 28px/1 Inter;letter-spacing:.6em;text-transform:uppercase;opacity:.8}
.s-noticia .rl-big{font:900 170px/.95 Inter;letter-spacing:-.03em;text-transform:uppercase;text-shadow:0 8px 30px rgba(0,0,0,.7)}
.s-noticia .rl-small{left:0;right:0;bottom:330px;top:auto!important;text-align:left;font:800 48px/1.15 Inter;background:#fff;color:#111;padding:22px 60px;border-top:12px solid #d7192a}
.s-noticia .rl-kick{left:0;top:auto;bottom:470px;background:#d7192a;font:900 40px/1 Inter;padding:16px 60px;text-transform:uppercase;letter-spacing:.04em}
.s-deporte .rl-big{font:italic 900 240px/.86 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:-.02em;text-shadow:10px 10px 0 rgba(0,0,0,.35)}
.s-deporte .rl-slab{position:absolute;left:-200px;right:-200px;height:520px;background:var(--ac);opacity:.92;mix-blend-mode:multiply}
.s-deporte .rl-small{font:italic 800 54px/1.1 'Barlow Condensed';text-transform:uppercase;background:#fff;color:#111;padding:14px 26px;transform:skewX(-10deg)}
.s-deporte .rl-kick{left:60px;top:260px;font:italic 900 52px/1 'Barlow Condensed';background:#111;color:var(--ac);padding:10px 26px;transform:skewX(-10deg);text-transform:uppercase}
</style>
<script>
(function(){
const M=window.__meta||{},F=M.fmt||{},SC=window.__scene||[0,1],W=1080,H=1920;
const st=F.estilo||'tv',ac=F.acento||({tv:'#ffd400',doc:'#e8c07a',cine:'#ffb347',noticia:'#d7192a',deporte:'#00e08a'})[st]||'#ffd400';
document.body.classList.add('rl');
const cl=x=>Math.min(1,Math.max(0,x)),E=x=>{x=cl(x);return 1-Math.pow(1-x,3)},EO=x=>{x=cl(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
let seed=(SC[0]+3)*7919;const R=()=>{seed=(seed*9301+49297)%233280;return seed/233280};
const q=s=>document.querySelector('[data-m='+s+']');
const bigT=((window.__bigText?window.__bigText():((q('big')||{}).textContent||''))).trim(),smallT=((q('small')||{}).textContent||'').trim(),kickT=((q('kick')||{}).textContent||'').trim();
const root=document.createElement('div');root.className='rl s-'+st;root.style.setProperty('--ac',ac);document.body.appendChild(root);
root.innerHTML="<div class='rl-ph'></div><div class='rl-grade'></div><canvas class='rl-rain' width='1080' height='1920'></canvas><div class='rl-leak'></div>"+
 "<div class='rl-slab'></div><div class='rl-kick'></div><div class='rl-big'></div><div class='rl-small'></div><div class='rl-cap'></div>"+
 "<canvas class='rl-grain' width='540' height='960'></canvas><div class='rl-bars' style='top:0'></div><div class='rl-bars' style='bottom:0'></div><div class='rl-brand'></div>";
const $=c=>root.querySelector('.'+c);
const ph=$('rl-ph');if(M.bg){ph.style.display='none';document.documentElement.style.background='transparent';document.body.style.setProperty('background','transparent','important')}else if(M.foto)ph.style.backgroundImage='url('+M.foto+')';else ph.style.background='radial-gradient(#334,#000)';
const G={teal:['contrast(1.12) saturate(1.05)','linear-gradient(180deg,rgba(0,40,60,.35),rgba(255,120,40,.12) 60%,rgba(0,0,0,.65))'],
 calido:['contrast(1.05) saturate(1.1) sepia(.18)','linear-gradient(180deg,rgba(60,30,0,.25),rgba(0,0,0,.6))'],
 frio:['contrast(1.1) saturate(.85) hue-rotate(-8deg)','linear-gradient(180deg,rgba(0,30,70,.35),rgba(0,0,0,.7))'],
 bn:['grayscale(1) contrast(1.25)','linear-gradient(180deg,rgba(0,0,0,.25),rgba(0,0,0,.7))'],
 noche:['brightness(.62) contrast(1.2) saturate(1.2) hue-rotate(-12deg)','linear-gradient(180deg,rgba(10,10,40,.45),rgba(0,0,0,.75))'],
 vivo:['contrast(1.15) saturate(1.35)','linear-gradient(180deg,rgba(0,0,0,.15),rgba(0,0,0,.6))']}[F.grade||'teal'];
ph.style.filter=G[0];$('rl-grade').style.background=G[1];
const cine=st==='cine';[...root.querySelectorAll('.rl-bars')].forEach(b=>b.style.display=cine?'block':'none');
const kick=$('rl-kick'),big=$('rl-big'),small=$('rl-small'),slab=$('rl-slab');
kick.textContent=kickT;if(!kickT)kick.style.display='none';
big.textContent=bigT;small.textContent=smallT;if(!smallT)small.style.display='none';
const len=bigT.length,base={tv:220,doc:170,cine:150,noticia:170,deporte:240}[st]||200;let fs=len<=4?base*1.5:len<=8?base:len<=14?base*.72:base*.55;
const longest=Math.max(...bigT.split(/\s+/).map(w=>w.length),1);fs=Math.min(fs,960/(longest*(st==='cine'?0.85:0.55)));big.style.fontSize=fs+'px';
const by=st==='noticia'?620:st==='cine'?760:680;big.style.top=by+'px';
const brand=$('rl-brand');if(st==='tv'){brand.innerHTML="<span class='rl-live'><i></i>EGG · EN VIVO</span>";brand.style.left='60px';brand.style.top='120px'}
 else if(st==='noticia'){brand.innerHTML="<span class='rl-live'><i></i>EGG NOTICIAS</span>";brand.style.left='60px';brand.style.top='120px'}
 else{brand.textContent='EGG · GOLDGLITCH';brand.style.left='0';brand.style.right='0';brand.style.textAlign='center';brand.style.top=cine?'290px':'120px';brand.style.opacity='.8';if(cine)kick.style.top='360px'}
if(st==='tv'||st==='deporte'){slab.style.display='block'}else slab.style.display='none';
// rain
const rc=$('rl-rain').getContext('2d'),drops=F.clima==='lluvia'?[...Array(260)].map(()=>({x:R()*1300-100,y:R()*1920,v:1800+R()*1400,l:30+R()*50})):[];
const gc=$('rl-grain').getContext('2d'),gimg=gc.createImageData(540,960);
// captions
const say=(M.say||'').replace(/\s+/g,' ').trim(),vd=+M.vd||0,words=say?say.split(' '):[];
let wt;if(Array.isArray(M.wt)&&M.wt.length===words.length)wt=M.wt.map(x=>0.12+x);
else{const wl=w=>w.length+1+(/[.!?:;…]$/.test(w)?9:/,$/.test(w)?3:0),tot=words.reduce((a,w)=>a+wl(w),0)||1;let acc=0;wt=words.map(w=>{const t=0.12+vd*(acc/tot);acc+=wl(w);return t})}
const ED=!!window.__ed;if(ED)document.body.classList.add('rl-ed');
const chunks=[];{let c=[];words.forEach((w,i)=>{c.push(i);if(c.length===(ED?7:3)||/[.,;:!?…]$/.test(w)){chunks.push(c);c=[]}});if(c.length)chunks.push(c)}
const cap=$('rl-cap'),capEnd=0.12+vd+0.35;if(st==='noticia')cap.style.top='1080px';
const dir=SC[0]%2?1:-1;
window.__real=function(t,T){
 const k=t/Math.max(T,1),push=1.0+0.07*EO(k);
 if(!M.bg)ph.style.transform='translate('+(dir*-50*EO(k))+'px,'+(-30*EO(k))+'px) scale('+push+')';
 // light leak drifting
 const lk=$('rl-leak');lk.style.left=(-500+Math.sin(t*0.35+SC[0])*500)+'px';lk.style.top=(-600+Math.cos(t*0.27)*300)+'px';
 lk.style.background='radial-gradient(circle,'+(st==='cine'?'rgba(255,150,60,.30)':'rgba(255,220,160,.20)')+',transparent 60%)';
 // grain (12 fps)
 if(Math.floor(t*12)!==window.__rg){window.__rg=Math.floor(t*12);const d=gimg.data;for(let i=0;i<d.length;i+=4){const v=Math.random()*255;d[i]=d[i+1]=d[i+2]=v;d[i+3]=255}gc.putImageData(gimg,0,0)}
 // rain
 rc.clearRect(0,0,W,H);if(drops.length){rc.strokeStyle='rgba(220,230,255,.35)';rc.lineWidth=2;rc.beginPath();
  drops.forEach(d=>{const y=(d.y+t*d.v)%2000-80,x=d.x+((d.y+t*d.v)/2000|0)*37%1080-y*0.12;rc.moveTo(x,y);rc.lineTo(x-d.l*0.12,y+d.l)});rc.stroke()}
 if(window.__tick&&/\d/.test(bigT))big.textContent=window.__tick(bigT,(t-0.3)/1.4);
 // typography in
 const a=cl((t-0.2)/0.6),b=cl((t-0.55)/0.5),c=cl((t-0.05)/0.4);
 if(st==='cine'){big.style.opacity=E(a);big.style.letterSpacing=(0.24+0.18*(1-E(cl(t/3))))+'em';big.style.filter='blur('+(1-E(a))*14+'px)'}
 else if(st==='doc'){big.style.opacity=E(a);big.style.transform='translateY('+(1-E(a))*40+'px)'}
 else if(st==='deporte'){big.style.transform='translateX('+(1-E(a))*-1200+'px) skewX(-8deg)';slab.style.top=(by-90)+'px';slab.style.transform='rotate(-8deg) translateX('+(1-E(c))*1600+'px)'}
 else{big.style.transform='scale('+(0.6+0.4*E(a))+')';big.style.opacity=E(a);if(st==='tv'){slab.style.top=(by+fs*1.0)+'px';slab.style.transform='scaleX('+E(c)+')';slab.style.transformOrigin='0 50%'}}
 small.style.top=(by+big.offsetHeight+70)+'px';small.style.opacity=E(b);small.style.transform=(st==='deporte'?'skewX(-10deg) ':'')+'translateY('+(1-E(b))*30+'px)';
 kick.style.opacity=E(c);
 // captions
 let cur=-1;for(let i=0;i<wt.length;i++)if(t>=wt[i])cur=i;
 if(cur<0||!chunks.length||t>capEnd){cap.innerHTML=''}else{const ch=chunks.find(x=>x.includes(cur))||chunks[chunks.length-1];
  cap.innerHTML=ch.map(i=>"<span class='"+(i===cur?'on':'')+"' style='opacity:"+(i<=cur?1:(ED?.5:0))+"'>"+words[i].replace(/</g,'&lt;')+"</span>").join('')}
};
})();
</script>"""
