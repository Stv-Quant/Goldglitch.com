"""EGG motion · motores "pop" (clickbait) y "alerta" (alarmista).

POP — el lenguaje de los videos virales: texto gigante con contorno, palabra clave resaltada, flecha roja que se
dibuja hacia el dato, círculo a mano, cara de reacción (dibujo original), cinta superior ("NO VAS A CREER ESTO"),
barra de "espera al final", conteo #3 #2 #1, mito/realidad partido en dos, golpes de zoom en cada palabra y
subtítulos estilo TikTok (la palabra que suena, amarilla y grande).
  fmt: banner, fondo (rayas|color|foto|split), pal, layout (centro|top|mito|quiz|antes), cara (shock|piensa|boom|risa),
       sticker (ojos|fuego|rayo|ninguno), fuente (anton|archivo|bebas)

ALERTA — urgencia de último minuto: sirenas que giran, cinta de peligro, barra "ÚLTIMA HORA / EN VIVO", titular en
bloque rojo con glitch, radar detrás del dato, triángulo de advertencia, cinta de noticias abajo, viñeta que late.
  fmt: banner, color (rojo|ambar|azul), cinta (bool), radar (bool), fondo (oscuro|foto)

La exageración es de la forma, nunca del dato: los textos los escribe el agente con datos verdaderos.
"""
from __future__ import annotations

POP_LOOKS = ("pop",)
ALERTA_LOOKS = ("alerta",)

_CAPS = r"""
const say=(M.say||'').replace(/\s+/g,' ').trim(),vd=+M.vd||0,words=say?say.split(' '):[];
let wt;if(Array.isArray(M.wt)&&M.wt.length===words.length)wt=M.wt.map(x=>0.12+x);
else{const wl=w=>w.length+1+(/[.!?:;…]$/.test(w)?9:/,$/.test(w)?3:0),tot=words.reduce((a,w)=>a+wl(w),0)||1;let acc=0;wt=words.map(w=>{const t=0.12+vd*(acc/tot);acc+=wl(w);return t})}
const chunks=[];{let c=[];words.forEach((w,i)=>{c.push(i);const nx=words[i+1]||'';if(c.length===2||(w.length>3&&/[.,;:!?…]$/.test(w))||(c.length===1&&(w.length+nx.length)>12)){chunks.push(c);c=[]}});if(c.length)chunks.push(c)}
const capEnd=0.12+vd+0.35;
const curWord=t=>{let cur=-1;for(let i=0;i<wt.length;i++)if(t>=wt[i])cur=i;return cur};
const impulse=t=>{let s=0;for(const w of wt){const a=t-w;if(a>=0&&a<0.25)s+=Math.exp(-a*18)}return Math.min(s,1.4)};
"""

POP = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Anton&family=Archivo+Black&family=Bebas+Neue&family=Inter:wght@800;900&display=block');
body.pp{background:#000!important}
body.pp>*:not(.pp){visibility:hidden!important}
.pp{position:fixed;inset:0;overflow:hidden;z-index:50;visibility:visible}
.pp-bg,.pp-fx{position:absolute;inset:0}
.pp-ph{position:absolute;left:-80px;top:-140px;width:1240px;height:2200px;background-size:cover;background-position:center;filter:blur(6px) brightness(.55) saturate(1.3)}
.pp-big{position:absolute;left:30px;right:30px;text-align:center;color:#fff;line-height:.9;text-transform:uppercase;-webkit-text-stroke:12px #000;paint-order:stroke fill;
 text-shadow:0 14px 0 #000,0 20px 40px rgba(0,0,0,.6)}
.pp-big b{font-weight:inherit;color:var(--k)}
.pp-small{position:absolute;left:70px;right:70px;text-align:center;font:900 56px/1.1 Inter,sans-serif;color:#000;background:#fff;padding:16px 26px;transform:rotate(-1.5deg);box-shadow:10px 10px 0 #000;text-transform:uppercase}
.pp-banner{position:absolute;left:50%;top:150px;white-space:nowrap;font:400 66px/1 Anton,sans-serif;color:#fff;background:#e5192c;padding:20px 34px 14px;letter-spacing:.02em;box-shadow:0 10px 0 #000;border:6px solid #000}
.pp-kick{position:absolute;left:50%;top:300px;white-space:nowrap;font:900 40px/1 Inter;color:#000;background:var(--k);padding:12px 24px;border:5px solid #000;text-transform:uppercase}
.pp-prog{position:absolute;left:0;right:0;top:0;height:22px;background:rgba(0,0,0,.45)}
.pp-prog b{display:block;height:100%;background:linear-gradient(90deg,#ffde00,#ff2d2d);transform-origin:0 50%}
.pp-prog i{position:absolute;right:16px;top:30px;font:900 30px/1 Inter;color:#fff;font-style:normal;text-shadow:0 3px 0 #000}
.pp-cap{position:absolute;left:40px;right:40px;top:1300px;text-align:center;font:400 130px/1 Anton,sans-serif;color:#fff;text-transform:uppercase;-webkit-text-stroke:10px #000;paint-order:stroke fill;text-shadow:0 10px 0 #000}
.pp-cap span{display:inline-block;margin:0 .1em}
.pp-cap .on{color:var(--k)}
.pp-face{position:absolute;width:330px;height:330px}
.pp-stk{position:absolute;width:190px;height:190px}
.pp-badge{position:absolute;left:50px;top:420px;width:200px;height:200px;border-radius:50%;background:var(--k);border:10px solid #000;display:flex;align-items:center;justify-content:center;font:400 120px/1 Anton;color:#000;box-shadow:10px 12px 0 #000}
.pp-half{position:absolute;left:0;right:0;height:50%}
.pp-lbl{position:absolute;left:50%;font:400 90px/1 Anton;color:#fff;-webkit-text-stroke:8px #000;paint-order:stroke fill;white-space:nowrap}
.pp-mark{position:absolute;width:240px;height:240px}
.pp-banner.mini{left:40px;top:58px;font-size:40px;padding:12px 20px 8px;border-width:5px;box-shadow:0 6px 0 #000}
.pp.neon .pp-big{-webkit-text-stroke:0;color:var(--k)!important;text-shadow:0 0 6px var(--k),0 0 26px var(--k)}
.pp.neon .pp-big b{color:#fff;text-shadow:0 0 18px #fff,0 0 50px var(--k)}
.pp.neon .pp-small{background:rgba(10,8,20,.85);color:#fff;border:4px solid var(--k);box-shadow:0 0 30px var(--k)}
.pp.neon .pp-cap .on{text-shadow:0 0 24px var(--k)}
.pp.papel .pp-big{-webkit-text-stroke:0;color:#111!important;text-shadow:none}
.pp.papel .pp-big b{color:#111;background:linear-gradient(transparent 52%,var(--k) 52%,var(--k) 90%,transparent 90%)}
.pp.papel .pp-small{background:#111;color:#fff;box-shadow:10px 10px 0 var(--k)}
.pp.papel .pp-url{color:#111;text-shadow:none}
.pp-url{position:absolute;left:0;right:0;bottom:46px;text-align:center;font:900 34px/1 Inter;color:#fff;text-shadow:0 3px 0 #000;letter-spacing:.04em}
</style>
<script>
(function(){
const M=window.__meta||{},F=M.fmt||{},SC=window.__scene||[0,1],W=1080,H=1920;
document.body.classList.add('pp');
const cl=x=>Math.min(1,Math.max(0,x)),E=x=>{x=cl(x);return 1-Math.pow(1-x,3)};
const BK=x=>{x=cl(x);const c=2.2;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
let seed=(SC[0]+7)*7919+(F.id||'').length*131;const R=()=>{seed=(seed*9301+49297)%233280;return seed/233280};
const PALS={fuego:['#ff3d00','#ffb300','#ffde00'],azul:['#0047ff','#00b3ff','#ffde00'],verde:['#00c853','#007a33','#ffde00'],morado:['#7c00ff','#ff00a8','#00f0ff'],
 negro:['#111','#2a2a2a','#ffde00'],rosa:['#ff2d87','#ff8a00','#fff200'],rojo:['#d50000','#7f0000','#ffffff'],cian:['#00e5ff','#2962ff','#ffea00']};
const pal=PALS[F.pal||['fuego','azul','morado','rosa','cian','verde'][SC[0]%6]]||PALS.fuego;const KC=pal[2];
const font={anton:"Anton",archivo:"'Archivo Black'",bebas:"'Bebas Neue'"}[F.fuente||'anton'];
const q=s=>document.querySelector('[data-m='+s+']');
const bigT=((window.__bigText?window.__bigText():((q('big')||{}).textContent||''))).trim(),smallT=((q('small')||{}).textContent||'').trim(),kickT=((q('kick')||{}).textContent||'').trim();
const isNum=/\d/.test(bigT),isEnd=/GRATIS/i.test(bigT),isQ=/[¿?]/.test(bigT),first=SC[0]===0,last=SC[0]===SC[1]-1;
const layout=F.layout||'centro',fondo=F.fondo||'rayas';
const root=document.createElement('div');root.className='pp';root.style.setProperty('--k',KC);document.body.appendChild(root);
root.innerHTML="<div class='pp-bg'></div><canvas class='pp-fx' width='1080' height='1920'></canvas><div class='pp-prog'><b></b><i></i></div>"+
 "<div class='pp-banner'></div><div class='pp-kick'></div><div class='pp-big'></div><div class='pp-small'></div>"+
 "<svg class='pp-draw' viewBox='0 0 1080 1920' style='position:absolute;inset:0;width:100%;height:100%'><path class='arrow' fill='none' stroke='#ff1a1a' stroke-width='22' stroke-linecap='round' stroke-linejoin='round'/><path class='head' fill='none' stroke='#ff1a1a' stroke-width='22' stroke-linecap='round' stroke-linejoin='round'/><path class='ring' fill='none' stroke='#ff1a1a' stroke-width='16' stroke-linecap='round'/></svg>"+
 "<svg class='pp-face' viewBox='-100 -100 200 200'></svg><svg class='pp-stk' viewBox='-100 -100 200 200'></svg><div class='pp-cap'></div><div class='pp-url'>easygoldglitch.com</div>";
const $=c=>root.querySelector('.'+c);
const bg=$('pp-bg');
if(fondo==='foto'&&M.bg){document.documentElement.style.background='transparent';document.body.style.setProperty('background','transparent','important');bg.style.background='linear-gradient(180deg,rgba(0,0,0,.25),rgba(0,0,0,.55))'}
else if((fondo==='foto')&&M.foto){bg.innerHTML="<div class='pp-ph' style=\"background-image:url('"+M.foto+"')\"></div>"}
else if(fondo==='split'||layout==='mito'||layout==='antes'){bg.innerHTML="<div class='pp-half' style='top:0;background:"+(layout==='antes'?'#3a3a3a':'#e5192c')+"'></div><div class='pp-half' style='bottom:0;background:"+(layout==='antes'?pal[0]:'#00b84a')+"'></div>"}
else if(fondo==='neon'){root.classList.add('neon');bg.style.background='radial-gradient(ellipse at 50% 40%,#1a1030,#05040a 70%)';bg.innerHTML="<div style='position:absolute;inset:0;background-image:linear-gradient("+KC+"22 2px,transparent 2px),linear-gradient(90deg,"+KC+"22 2px,transparent 2px);background-size:90px 90px'></div>"}
else if(fondo==='cuadricula'){root.classList.add('papel');bg.style.background='#f6f1e4';bg.innerHTML="<div style='position:absolute;inset:0;background-image:linear-gradient(#6aa0ff44 2px,transparent 2px),linear-gradient(90deg,#6aa0ff44 2px,transparent 2px);background-size:60px 60px'></div><div style='position:absolute;left:120px;top:0;bottom:0;width:4px;background:#ff5a5a88'></div>"}
else if(fondo==='zigzag'){bg.style.background='repeating-linear-gradient(-35deg,'+pal[0]+' 0 70px,'+pal[1]+' 70px 140px)'}
else if(fondo==='color'){bg.style.background='linear-gradient(160deg,'+pal[0]+','+pal[1]+')';bg.innerHTML="<div style='position:absolute;inset:-200px;background-image:radial-gradient(rgba(0,0,0,.22) 34%,transparent 37%);background-size:46px 46px;transform:rotate(12deg)'></div>"}
else bg.style.background='radial-gradient(ellipse at 50% 40%,'+pal[0]+','+pal[1]+')';
// texts
const ban=$('pp-banner');ban.textContent=(F.banner||'NO VAS A CREER ESTO').toUpperCase();if(!first)ban.classList.add('mini');
const kick=$('pp-kick');kick.textContent=kickT;if(!kickT||first)kick.style.display='none';
const big=$('pp-big');big.style.fontFamily=font;
const ws=bigT.split(/\s+/);const keyIdx=ws.reduce((b,w,i)=>(/\d|%/.test(w)||w.length>ws[b].length)?i:b,0);
big.innerHTML=ws.map((w,i)=>i===keyIdx&&ws.length>1?'<b>'+w.replace(/</g,'&lt;')+'</b>':w.replace(/</g,'&lt;')).join(' ');
if(ws.length===1)big.style.color=isNum||isEnd?KC:'#fff';big.__html=big.innerHTML;
const len=bigT.length,longest=Math.max(...ws.map(w=>w.length),1);let fs=len<=3?440:len<=6?300:len<=11?210:len<=18?160:120;fs=Math.min(fs,1000/(longest*0.52));big.style.fontSize=fs+'px';
const by=layout==='mito'||layout==='antes'?300:(first?520:560);big.style.top=by+'px';
const small=$('pp-small');small.textContent=smallT;if(!smallT)small.style.display='none';
// countdown badge for top lists
const badge=document.createElement('div');badge.className='pp-badge';const rank=SC[1]-1-SC[0];
if(layout==='top'&&SC[0]>=2&&rank>=1&&rank<=10){badge.textContent='#'+rank;root.appendChild(badge)}
// mito / realidad, antes / después
if(layout==='mito'||layout==='antes'){const L=layout==='mito'?['MITO','REALIDAD']:['ANTES','AHORA'];
 root.insertAdjacentHTML('beforeend',"<div class='pp-lbl' style='top:120px;transform:translateX(-50%)'>"+L[0]+"</div><div class='pp-lbl' style='top:1010px;transform:translateX(-50%)'>"+L[1]+"</div>"+
 "<svg class='pp-mark mx' viewBox='-60 -60 120 120' style='right:50px;top:110px'><path d='M-40 -40L40 40M40 -40L-40 40' stroke='#fff' stroke-width='22' stroke-linecap='round'/></svg>"+
 "<svg class='pp-mark mk' viewBox='-60 -60 120 120' style='right:50px;top:1000px'><path d='M-42 2L-12 32L44 -34' stroke='#fff' stroke-width='22' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>")}
// reaction face (original drawing)
const face=$('pp-face'),kind=F.cara||['shock','piensa','boom','risa'][SC[0]%4];
const eyes=kind==='risa'?"<path d='M-48 -22 q14 -18 28 0' stroke='#000' stroke-width='9' fill='none'/><path d='M20 -22 q14 -18 28 0' stroke='#000' stroke-width='9' fill='none'/>":
 "<ellipse cx='-34' cy='-22' rx='20' ry='"+(kind==='piensa'?14:26)+"' fill='#fff' stroke='#000' stroke-width='6'/><ellipse cx='34' cy='-22' rx='20' ry='"+(kind==='piensa'?14:26)+"' fill='#fff' stroke='#000' stroke-width='6'/><circle class='pu' cx='-32' cy='-18' r='9'/><circle class='pu' cx='36' cy='-18' r='9'/>";
const mouth={shock:"<ellipse class='mo' cx='0' cy='38' rx='20' ry='28' fill='#5a0d14' stroke='#000' stroke-width='6'/>",piensa:"<path d='M-26 42 q26 -10 40 4' stroke='#000' stroke-width='8' fill='none'/>",
 boom:"<ellipse class='mo' cx='0' cy='40' rx='34' ry='20' fill='#5a0d14' stroke='#000' stroke-width='6'/>",risa:"<path class='mo' d='M-46 20 Q0 90 46 20 Z' fill='#5a0d14' stroke='#000' stroke-width='6'/>"}[kind];
const extra=kind==='boom'?[...Array(10)].map((_,i)=>{const a=-Math.PI*(0.1+0.8*i/9);return "<path class='ray' d='M"+(Math.cos(a)*95).toFixed(0)+" "+(Math.sin(a)*95-20).toFixed(0)+"L"+(Math.cos(a)*130).toFixed(0)+" "+(Math.sin(a)*130-20).toFixed(0)+"' stroke='#ff1a1a' stroke-width='10' stroke-linecap='round'/>"}).join(''):
 kind==='shock'?"<path d='M-88 30 q-14 30 6 52 M88 30 q14 30 -6 52' stroke='#000' stroke-width='8' fill='#ffcc33'/>":kind==='piensa'?"<circle cx='70' cy='70' r='16' fill='#ffcc33' stroke='#000' stroke-width='6'/>":"";
face.innerHTML="<circle r='82' fill='#ffcc33' stroke='#000' stroke-width='8'/>"+(kind==='shock'?"<path d='M-70 -50 q-6 -20 10 -30' stroke='#000' stroke-width='6' fill='none'/>":"")+eyes+mouth+extra;
const fpos=first?{r:40,t:1560}:(SC[0]%2?{l:40,t:1500}:{r:40,t:1500});
if(fpos.r!=null)face.style.right=fpos.r+'px';else face.style.left=fpos.l+'px';face.style.top=fpos.t+'px';
const showFace=F.cara!=='ninguna'&&first;   // reaction faces only on the hook: the rest is dataif(!showFace)face.style.display='none';
// sticker
const stk=$('pp-stk'),sk=F.sticker||['ojos','fuego','rayo'][SC[0]%3];
stk.innerHTML=sk==='ojos'?"<ellipse cx='-38' cy='0' rx='34' ry='46' fill='#fff' stroke='#000' stroke-width='7'/><ellipse cx='38' cy='0' rx='34' ry='46' fill='#fff' stroke='#000' stroke-width='7'/><circle class='e1' cx='-30' cy='6' r='16'/><circle class='e2' cx='46' cy='6' r='16'/>":
 sk==='fuego'?"<path d='M0 -90 C40 -40 70 -10 60 30 C52 70 20 90 0 90 C-20 90 -55 70 -60 30 C-66 -10 -30 -20 -20 -60 C-10 -30 0 -40 0 -90Z' fill='#ff5a00' stroke='#000' stroke-width='7'/><path d='M0 -20 C20 10 30 30 24 50 C18 70 6 76 0 76 C-6 76 -24 66 -26 46 C-28 26 -12 18 0 -20Z' fill='#ffd000'/>":
 sk==='rayo'?"<path d='M20 -95 L-50 10 L-5 10 L-25 95 L55 -15 L8 -15 Z' fill='#ffde00' stroke='#000' stroke-width='8' stroke-linejoin='round'/>":"";
stk.style.left=(SC[0]%2?820:70)+'px';stk.style.top=(first?330:1080)+'px';if(sk==='ninguno'||!first)stk.style.display='none';
// arrow + ring around the number
const arrow=root.querySelector('.arrow'),head=root.querySelector('.head'),ring=root.querySelector('.ring');let al=0,rl=0,hl=0;
const fx=$('pp-fx').getContext('2d');
let ready=false;function setup(){ready=true;const r=big.getBoundingClientRect();
 if(isNum&&!isEnd){const cx=(r.left+r.right)/2,cy=(r.top+r.bottom)/2,rx=Math.min(520,r.width/2+50),ry=r.height/2+40;let d='';
  for(let i=0;i<=40;i++){const a=-2.4+i/40*7.0,k=1+0.03*Math.sin(i*1.7);d+=(i?'L':'M')+(cx+Math.cos(a)*rx*k).toFixed(0)+' '+(cy+Math.sin(a)*ry*k).toFixed(0)}
  ring.setAttribute('d',d);rl=ring.getTotalLength();
  const sx=SC[0]%2?110:970,sy=Math.max(420,r.top-230),ex=SC[0]%2?cx-rx*0.75:cx+rx*0.75,ey=r.top-10;
  const qx=(sx+ex)/2,qy=sy-60;arrow.setAttribute('d','M'+sx+' '+sy+' Q'+qx+' '+qy+' '+ex+' '+ey);al=arrow.getTotalLength();
  const ang=Math.atan2(ey-qy,ex-qx);const hx=(a)=>ex-Math.cos(ang+a)*70,hy=(a)=>ey-Math.sin(ang+a)*70;
  head.setAttribute('d','M'+hx(0.5).toFixed(0)+' '+hy(0.5).toFixed(0)+' L'+ex+' '+ey+' L'+hx(-0.5).toFixed(0)+' '+hy(-0.5).toFixed(0));hl=head.getTotalLength()}
 [arrow,head,ring].forEach(p=>{const L=p.getTotalLength?p.getTotalLength():0;p.style.strokeDasharray=L||1;p.style.strokeDashoffset=L||1})}
const cap=$('pp-cap');
"""+_CAPS+r"""
window.__pop=function(t,T){
 if(!ready)setup();
 const imp=impulse(t),shake=imp*10*(F.shake??1);
 root.style.transform='translate('+(Math.sin(t*61)*shake)+'px,'+(Math.cos(t*47)*shake)+'px) scale('+(1+0.015*imp)+')';
 // background speed lines / rays
 fx.clearRect(0,0,W,H);if(fondo==='rayas'&&layout!=='mito'&&layout!=='antes'){fx.save();fx.translate(540,800);fx.rotate(t*0.15);
  for(let i=0;i<48;i++){const a=i/48*Math.PI*2;fx.fillStyle=i%2?'rgba(255,255,255,.10)':'rgba(0,0,0,.08)';fx.beginPath();fx.moveTo(0,0);fx.arc(0,0,2400,a,a+Math.PI/48);fx.fill()}fx.restore()}
 else{fx.fillStyle='rgba(255,255,255,.06)';for(let i=0;i<24;i++){const y=(i*97+t*900)%2000-40;fx.fillRect(0,y,W,3)}}
 // flash on scene start
 fx.fillStyle='rgba(255,255,255,'+Math.max(0,1-t/0.12)*0.9+')';fx.fillRect(0,0,W,H);
 // progress (retention)
 $('pp-prog').querySelector('b').style.transform='scaleX('+((SC[0]+cl(t/Math.max(T,.1)))/SC[1])+')';
 $('pp-prog').querySelector('i').textContent=last?'¡FINAL!':'ESPERA AL FINAL';
 // banner + kick
 {const k=cl((t-0.05)/0.35);ban.style.transform=(first?'translateX(-50%) ':'')+'rotate('+(-3+Math.sin(t*3)*1.2)+'deg) scale('+(k?0.3+0.7*BK(k):0)+')'}
 {const k=cl((t-0.1)/0.3);kick.style.transform='translateX(-50%) rotate(2deg) scale('+(k?0.3+0.7*BK(k):0)+')'}
 // big: slam in
 if(isNum&&!isEnd&&window.__tick){if(t<1.7){big.textContent=window.__tick(bigT,(t-0.2)/1.4)}else if(!big.__done){big.__done=1;big.innerHTML=big.__html}}
 {const k=cl((t-0.12)/0.32);big.style.opacity=k>0?1:0;big.style.transform='scale('+(k<1?2.3-1.3*BK(k):1+0.02*Math.sin(t*5)+0.04*imp)+') rotate('+(-2+Math.sin(t*1.6)*1.2)+'deg)'}
 {const k=cl((t-0.55)/0.35);small.style.top=(by+big.offsetHeight+70)+'px';small.style.opacity=k;small.style.transform='rotate(-1.5deg) translateY('+(1-BK(k))*120+'px)'}
 badge.style.transform='rotate('+(-10+Math.sin(t*4)*4)+'deg) scale('+(0.2+0.8*BK(cl((t-0.2)/0.35)))+')';
 // arrow draws, ring circles the number
 if(al){arrow.style.strokeDashoffset=al*(1-E((t-0.9)/0.35));head.style.strokeDashoffset=hl*(1-E((t-1.2)/0.15));ring.style.strokeDashoffset=rl*(1-E((t-0.6)/0.55))}
 // mito / realidad
 const mx=root.querySelector('.mx'),mk=root.querySelector('.mk');if(mx){mx.style.transform='scale('+BK(cl((t-0.6)/0.3))+') rotate(-8deg)';mk.style.transform='scale('+BK(cl((t-1.4)/0.3))+') rotate(6deg)'}
 // face pops and reacts
 {const k=cl((t-0.35)/0.35);face.style.transform='scale('+(k?0.2+0.8*BK(k):0)+') rotate('+(Math.sin(t*3)*8)+'deg) translateY('+(-Math.abs(Math.sin(t*4))*14)+'px)';
  const mo=face.querySelector('.mo');if(mo&&mo.tagName==='ellipse')mo.setAttribute('ry',(kind==='boom'?20:28)*(1+0.35*Math.sin(t*9)));
  face.querySelectorAll('.ray').forEach((r,i)=>r.style.opacity=0.5+0.5*Math.sin(t*12+i));
  face.querySelectorAll('.pu').forEach(p=>p.setAttribute('transform','translate('+(Math.sin(t*1.7)*6)+' 0)'))}
 {const k=cl((t-0.5)/0.35);stk.style.transform='scale('+(k?0.2+0.8*BK(k):0)+') rotate('+(Math.sin(t*2.5)*12)+'deg)';
  stk.querySelectorAll('.e1,.e2').forEach(e=>e.setAttribute('transform','translate('+(Math.sin(t*2.2)>0?8:-14)+' 0)'))}
 // captions (TikTok style)
 const cur=curWord(t);
 if(cur<0||!chunks.length||t>capEnd){cap.innerHTML=''}else{const ch=chunks.find(c=>c.includes(cur))||chunks[chunks.length-1];
  cap.innerHTML=ch.filter(i=>i<=cur).map(i=>"<span class='"+(i===cur?'on':'')+"'>"+words[i].replace(/</g,'&lt;')+"</span>").join('');
  const on=cap.querySelector('.on');if(on){const a=t-wt[cur];on.style.transform='scale('+(1+0.3*Math.exp(-a*10))+') rotate('+(Math.sin(cur*1.7)*3)+'deg)'}}
};
})();
</script>"""

ALERTA = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Oswald:wght@600;700&family=Inter:wght@800;900&family=JetBrains+Mono:wght@700&display=block');
body.al{background:#000!important}
body.al>*:not(.al){visibility:hidden!important}
.al{position:fixed;inset:0;overflow:hidden;z-index:50;visibility:visible}
.al-bg{position:absolute;inset:0}
.al-ph{position:absolute;left:-80px;top:-140px;width:1240px;height:2200px;background-size:cover;background-position:center;filter:grayscale(.6) brightness(.45) contrast(1.3)}
.al-fx{position:absolute;inset:0}
.al-tape{position:absolute;left:-200px;right:-200px;height:90px;background:repeating-linear-gradient(-45deg,#ffd400 0 50px,#111 50px 100px);border-top:6px solid #111;border-bottom:6px solid #111;overflow:hidden}
.al-tape span{position:absolute;top:50%;transform:translateY(-50%);white-space:nowrap;font:700 54px/1 Oswald;color:#111;background:#ffd400;padding:2px 30px;letter-spacing:.1em}
.al-top{position:absolute;left:50px;right:50px;top:250px;display:flex;align-items:center;gap:20px}
.al-chip{background:var(--a);color:#fff;font:900 52px/1 Inter;padding:16px 26px;letter-spacing:.04em;text-transform:uppercase}
.al-dot{width:30px;height:30px;border-radius:50%;background:var(--a);box-shadow:0 0 30px var(--a)}
.al-clock{margin-left:auto;font:700 38px/1 'JetBrains Mono';color:#fff;opacity:.85}
.al-big{position:absolute;left:50px;right:50px;text-align:left;font:700 200px/.92 Oswald;color:#fff;text-transform:uppercase;text-shadow:0 0 30px rgba(0,0,0,.8)}
.al-big span{background:var(--a);box-decoration-break:clone;-webkit-box-decoration-break:clone;padding:0 18px}
.al-small{position:absolute;left:50px;right:50px;font:700 50px/1.25 'JetBrains Mono';color:#fff;text-shadow:0 2px 10px #000}
.al-kick{position:absolute;left:50px;top:380px;font:900 40px/1 Inter;color:var(--a);letter-spacing:.12em;text-transform:uppercase}
.al-tri{position:absolute;right:70px;top:400px;width:200px;height:180px}
.al-tick{position:absolute;left:0;right:0;bottom:120px;height:100px;background:var(--a);overflow:hidden;display:flex;align-items:center}
.al-tick span{white-space:nowrap;font:700 56px/1 Oswald;color:#fff;letter-spacing:.03em;text-transform:uppercase}
.al-tick b{position:absolute;left:0;top:0;bottom:0;background:#fff;color:var(--a);font:900 44px/100px Inter;padding:0 26px;z-index:2}
.al-cap{position:absolute;left:50px;right:50px;top:1360px;font:900 84px/1.05 Inter;color:#fff;text-transform:uppercase;text-shadow:0 4px 0 #000,0 0 20px #000}
.al-cap span{display:inline-block;margin-right:.22em}
.al-cap .on{color:#111;background:#ffd400;padding:0 .1em}
.al-url{position:absolute;left:0;right:0;bottom:46px;text-align:center;font:800 32px/1 'JetBrains Mono';color:#fff;opacity:.85}
</style>
<script>
(function(){
const M=window.__meta||{},F=M.fmt||{},SC=window.__scene||[0,1],W=1080,H=1920;
document.body.classList.add('al');
const cl=x=>Math.min(1,Math.max(0,x)),E=x=>{x=cl(x);return 1-Math.pow(1-x,3)};
const A={rojo:'#e5101f',ambar:'#ff8f00',azul:'#1565ff'}[F.color||'rojo'],A2=F.color==='azul'?'#e5101f':(F.color==='ambar'?'#ffd400':'#1565ff');
const q=s=>document.querySelector('[data-m='+s+']');
const bigT=((window.__bigText?window.__bigText():((q('big')||{}).textContent||''))).trim(),smallT=((q('small')||{}).textContent||'').trim(),kickT=((q('kick')||{}).textContent||'').trim();
const root=document.createElement('div');root.className='al';root.style.setProperty('--a',A);document.body.appendChild(root);
const banner=(F.banner||'ÚLTIMA HORA').toUpperCase();
root.innerHTML="<div class='al-bg'></div><canvas class='al-fx' width='1080' height='1920'></canvas>"+
 (F.cinta!==false?"<div class='al-tape' style='top:70px;transform:rotate(-3deg)'><span></span></div>":"")+
 "<div class='al-top'><div class='al-dot'></div><div class='al-chip'>"+banner+"</div><div class='al-clock'></div></div><div class='al-kick'></div>"+
 "<svg class='al-tri' viewBox='0 0 200 180'><path d='M100 8 L192 172 L8 172 Z' fill='#ffd400' stroke='#111' stroke-width='10' stroke-linejoin='round'/><rect x='90' y='60' width='20' height='64' rx='6' fill='#111'/><circle cx='100' cy='146' r='12' fill='#111'/></svg>"+
 "<div class='al-big'></div><div class='al-small'></div><div class='al-cap'></div>"+
 "<div class='al-tick'><b>EGG</b><span></span></div><div class='al-url'>easygoldglitch.com</div>";
const $=c=>root.querySelector('.'+c);
if(F.fondo==='foto'&&M.bg){document.documentElement.style.background='transparent';document.body.style.setProperty('background','transparent','important');$('al-bg').style.background='linear-gradient(180deg,rgba(40,0,0,.55),rgba(0,0,0,.7))'}else if(F.fondo==='foto'&&M.foto)$('al-bg').innerHTML="<div class='al-ph' style=\"background-image:url('"+M.foto+"')\"></div>";else $('al-bg').style.background='radial-gradient(ellipse at 50% 30%,#2a0508,#050505 70%)';
const tapeS=root.querySelector('.al-tape span');if(tapeS)tapeS.textContent=(' ⚠ '+banner).repeat(8);
const kick=$('al-kick');kick.textContent=kickT?('// '+kickT):'';
const big=$('al-big');const ws=bigT.split(/\s+/),longest=Math.max(...ws.map(w=>w.length),1);
let fs=bigT.length<=4?300:bigT.length<=9?210:bigT.length<=16?160:120;fs=Math.min(fs,960/(longest*0.5));big.style.fontSize=fs+'px';big.style.top='560px';
big.innerHTML='<span>'+bigT.replace(/</g,'&lt;')+'</span>';
const small=$('al-small');
const tick=root.querySelector('.al-tick span');tick.textContent=(' ● '+(smallT||bigT)+' ● '+banner+' ● datos verificados ● historial público').repeat(4);
const tri=$('al-tri');if(F.triangulo===false)tri.style.display='none';
const fx=$('al-fx').getContext('2d');
const cap=$('al-cap');
"""+_CAPS+r"""
window.__alerta=function(t,T){
 const imp=impulse(t);
 root.style.transform='translate('+(Math.sin(t*71)*imp*7)+'px,'+(Math.cos(t*53)*imp*5)+'px)';
 fx.clearRect(0,0,W,H);
 // sirens: two rotating beams from the top corners
 [[0,0,A],[W,0,A2]].forEach(([x,y,c],k)=>{const a=t*3.2+(k?Math.PI:0);fx.save();fx.translate(x,y);fx.rotate(Math.sin(a)*0.9+(k?Math.PI*0.75:Math.PI*0.25));
  const g=fx.createLinearGradient(0,0,1800,0);g.addColorStop(0,c);g.addColorStop(1,'rgba(0,0,0,0)');fx.globalAlpha=0.35+0.25*Math.max(0,Math.sin(a*2));fx.fillStyle=g;
  fx.beginPath();fx.moveTo(0,0);fx.lineTo(1800,-260);fx.lineTo(1800,260);fx.closePath();fx.fill();fx.restore()});fx.globalAlpha=1;
 // radar behind the number
 if(F.radar!==false){const cx=540,cy=760,r=430;fx.strokeStyle='rgba(255,255,255,.12)';fx.lineWidth=3;for(let i=1;i<=4;i++){fx.beginPath();fx.arc(cx,cy,r*i/4,0,7);fx.stroke()}
  const a=t*2.4;const g=fx.createConicGradient?fx.createConicGradient(a,cx,cy):null;if(g){g.addColorStop(0,'rgba(255,255,255,0)');g.addColorStop(0.9,'rgba(255,255,255,0)');g.addColorStop(1,A);fx.globalAlpha=.45;fx.fillStyle=g;fx.beginPath();fx.arc(cx,cy,r,0,7);fx.fill();fx.globalAlpha=1}}
 // pulsing red vignette + scanlines
 const p=0.35+0.25*Math.max(0,Math.sin(t*6));const vg=fx.createRadialGradient(540,900,500,540,900,1300);vg.addColorStop(0,'rgba(0,0,0,0)');vg.addColorStop(1,A);fx.globalAlpha=p;fx.fillStyle=vg;fx.fillRect(0,0,W,H);fx.globalAlpha=1;
 fx.fillStyle='rgba(0,0,0,.18)';for(let y=0;y<H;y+=6)fx.fillRect(0,y,W,2);
 {const sp=big.firstChild;if(sp&&window.__tick&&/\d/.test(bigT))sp.textContent=window.__tick(bigT,(t-0.2)/1.4)}
 // glitch slices on entry
 const gl=t<0.35?1-t/0.35:imp*0.2;big.style.transform='translateX('+(Math.sin(t*90)*gl*30)+'px)';big.style.textShadow=(gl*14)+'px 0 rgba(0,255,255,.7),'+(-gl*14)+'px 0 rgba(255,0,60,.7)';
 big.style.clipPath=t<0.25?'inset(0 '+((1-t/0.25)*100)+'% 0 0)':'none';
 // typewriter small text
 const n=Math.floor(cl((t-0.5)/1.4)*smallT.length);small.textContent=smallT.slice(0,n)+(n<smallT.length&&Math.floor(t*4)%2?'█':'');
 small.style.top=(560+big.offsetHeight+60)+'px';
 // chrome
 root.querySelector('.al-dot').style.opacity=Math.floor(t*3)%2?0.25:1;
 const s=Math.floor(t)+SC[0]*7;$('al-clock').textContent='EN VIVO 00:'+String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0');
 tri.style.transform='scale('+(1+0.08*Math.max(0,Math.sin(t*6)))+')';tri.style.opacity=0.6+0.4*Math.max(0,Math.sin(t*6));
 tick.style.transform='translateX('+(200-t*260)+'px)';
 const tp=root.querySelector('.al-tape span');if(tp)tp.style.left=(-((t*180)%600))+'px';
 // captions
 const cur=curWord(t);
 if(cur<0||!chunks.length||t>capEnd){cap.innerHTML=''}else{const ch=chunks.find(c=>c.includes(cur))||chunks[chunks.length-1];
  cap.innerHTML=ch.filter(i=>i<=cur).map(i=>"<span class='"+(i===cur?'on':'')+"'>"+words[i].replace(/</g,'&lt;')+"</span>").join('')}
};
})();
</script>"""
