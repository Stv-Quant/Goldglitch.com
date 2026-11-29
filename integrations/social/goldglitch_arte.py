"""EGG motion · motor "arte": 23 estilos de animación 100% animados, para videos y para imágenes.

Un solo motor de canvas dibuja la escena (titular, dato, subtítulos, personaje) y cada estilo cambia TODO: fondo,
tipografía, cómo se dibujan las líneas, el personaje, los cuadros por segundo y el filtro final.

  flash (Flash 2000s) · stopmotion · plastilina · recortes · manguera (rubber hose 30s) · squiggle · trapo (ragdoll)
  cel (anime/cómic plano) · pixel (8/16-bit) · lowpoly (PS1) · voxel · roto (rotoscopia sobre foto real) · papel
  (papercraft/origami) · marioneta · libreta (flipbook) · tiza · vhs · palitos (stick figures) · sombras (chinescas)
  ascii · dither · capas (2.5D parallax ilustrado) · garabato (MS Paint)

meta.fmt.estilo elige el estilo. meta.foto (opcional) es la foto real que usa la rotoscopia.
still(): la misma escena congelada, para las imágenes de los posts.
"""
from __future__ import annotations

ARTE_LOOKS = ("arte",)
ESTILOS = ("flash", "stopmotion", "plastilina", "recortes", "manguera", "squiggle", "trapo", "cel", "pixel", "lowpoly",
           "voxel", "roto", "papel", "marioneta", "libreta", "tiza", "vhs", "palitos", "sombras", "ascii", "dither",
           "capas", "garabato")

ARTE = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&family=VT323&family=Permanent+Marker&family=Comic+Neue:wght@700&family=Patrick+Hand&family=Bangers&family=Fredoka:wght@700&family=Special+Elite&family=Rye&family=Cabin+Sketch:wght@700&family=Silkscreen:wght@700&family=Rubik+Mono+One&family=Lilita+One&family=Gochi+Hand&display=block');
body.ar{background:#000!important}
body.ar>*:not(.ar){visibility:hidden!important}
.ar{position:fixed;inset:0;z-index:50;visibility:visible}
.ar canvas{position:absolute;inset:0;width:1080px;height:1920px}
</style>
<script>
(function(){
const M=window.__meta||{},F=M.fmt||{},SC=window.__scene||[0,1],W=1080,H=1920,ST=F.estilo||'flash';
document.body.classList.add('ar');
const root=document.createElement('div');root.className='ar';document.body.appendChild(root);
const cv=document.createElement('canvas');cv.width=W;cv.height=H;root.appendChild(cv);const g=cv.getContext('2d');
const lo=document.createElement('canvas'),lg=lo.getContext('2d',{willReadFrequently:true});
const q=s=>document.querySelector('[data-m='+s+']');
const bigT=(M.big||(window.__bigText?window.__bigText():((q('big')||{}).textContent||''))).trim(),smallT=(M.small!=null?M.small:((q('small')||{}).textContent||'')).trim(),kickT=(M.kick!=null?M.kick:((q('kick')||{}).textContent||'')).trim();
const isNum=/\d/.test(bigT),isQ=/[¿?]/.test(bigT),isEnd=/GRATIS/i.test(bigT);
const cl=x=>Math.min(1,Math.max(0,x)),E=x=>{x=cl(x);return 1-Math.pow(1-x,3)};
const BK=x=>{x=cl(x);const c=2;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
const hr=(a,b)=>{let h=Math.sin(a*127.1+b*311.7+SC[0]*74.7)*43758.5453;return h-Math.floor(h)};   // stable noise
// ---------------- style table
const S={
 flash:{fps:12,font:"'Lilita One'",ink:'#1b1b1b',bg:['#62c3ff','#2a7fd4'],acc:'#ffcc00',lw:6,boil:0,char:'ball',cap:"'Lilita One'"},
 stopmotion:{fps:10,font:"'Special Elite'",ink:'#2a2118',bg:['#c9b79c','#9d8a6d'],acc:'#e2492f',lw:5,boil:3,char:'ball',cap:"'Special Elite'",jit:6},
 plastilina:{fps:12,font:"'Fredoka'",ink:'#3a2a20',bg:['#7fd0c5','#4aa79a'],acc:'#ff8a3d',lw:0,boil:2,char:'clay',cap:"'Fredoka'",jit:3},
 recortes:{fps:8,font:"'Lilita One'",ink:'#111',bg:['#9be070','#5cae3a'],acc:'#ffd23f',lw:4,boil:0,char:'cut',cap:"'Lilita One'",jit:4},
 manguera:{fps:12,font:"'Rye'",ink:'#111',bg:['#efe0b9','#d6c08a'],acc:'#b8322a',lw:7,boil:2,char:'hose',cap:"'Rye'",post:'sepia'},
 squiggle:{fps:12,font:"'Gochi Hand'",ink:'#111',bg:['#fff6d8','#f3e6bd'],acc:'#ff5a5a',lw:5,boil:6,char:'ball',cap:"'Gochi Hand'"},
 trapo:{fps:24,font:"'Lilita One'",ink:'#111',bg:['#ffb86b','#ff7a59'],acc:'#fff',lw:8,boil:0,char:'rag',cap:"'Lilita One'"},
 cel:{fps:12,font:"'Bangers'",ink:'#0d0d0d',bg:['#ff6ea8','#7a5cff'],acc:'#fff35c',lw:9,boil:0,char:'cel',cap:"'Bangers'",lines:true},
 pixel:{fps:12,font:"'Press Start 2P'",ink:'#0f0f1b',bg:['#5b6ee1','#222034'],acc:'#fbf236',lw:6,boil:0,char:'ball',cap:"'Press Start 2P'",post:'pixel'},
 lowpoly:{fps:15,font:"'Rubik Mono One'",ink:'#111',bg:['#3a2f6b','#120f29'],acc:'#ffdd33',lw:0,boil:0,char:'poly',cap:"'Rubik Mono One'",post:'snap'},
 voxel:{fps:24,font:"'Silkscreen'",ink:'#1d1d1d',bg:['#8fd3ff','#59a7e0'],acc:'#ffd23f',lw:0,boil:0,char:'voxel',cap:"'Silkscreen'"},
 roto:{fps:12,font:"'Permanent Marker'",ink:'#111',bg:['#f4efe6','#e6dccb'],acc:'#ff3d3d',lw:5,boil:4,char:'none',cap:"'Permanent Marker'",post:'roto'},
 papel:{fps:12,font:"'Lilita One'",ink:'#20304a',bg:['#f6e7cf','#ead3ad'],acc:'#ff6b4a',lw:0,boil:0,char:'origami',cap:"'Lilita One'"},
 marioneta:{fps:12,font:"'Rye'",ink:'#2b1a10',bg:['#7a1f2b','#3d0d15'],acc:'#ffcf5a',lw:5,boil:0,char:'puppet',cap:"'Rye'"},
 libreta:{fps:8,font:"'Patrick Hand'",ink:'#26335a',bg:['#fbf8ee','#f1ecdc'],acc:'#e84a5f',lw:4,boil:3,char:'stick',cap:"'Patrick Hand'",lines:'notebook'},
 tiza:{fps:12,font:"'Cabin Sketch'",ink:'#f4f4ee',bg:['#2f4a3a','#1d2f25'],acc:'#ffe680',lw:5,boil:2,char:'stick',cap:"'Cabin Sketch'",chalk:true},
 vhs:{fps:24,font:"'VT323'",ink:'#fff',bg:['#1a1033','#05030c'],acc:'#ff2a6d',lw:5,boil:0,char:'ball',cap:"'VT323'",post:'vhs'},
 palitos:{fps:24,font:"'Permanent Marker'",ink:'#111',bg:['#ffffff','#f1f1f1'],acc:'#ff2e2e',lw:9,boil:0,char:'stickfight',cap:"'Permanent Marker'"},
 sombras:{fps:12,font:"'Rye'",ink:'#0b0705',bg:['#ffb547','#c2410c'],acc:'#0b0705',lw:0,boil:0,char:'shadow',cap:"'Rye'",post:'shadow'},
 ascii:{fps:12,font:"'VT323'",ink:'#7CFF7C',bg:['#06140a','#020803'],acc:'#d4ffd4',lw:6,boil:0,char:'ball',cap:"'VT323'",post:'ascii'},
 dither:{fps:12,font:"'Rubik Mono One'",ink:'#111',bg:['#e8e2d0','#b9b29c'],acc:'#111',lw:6,boil:0,char:'ball',cap:"'Rubik Mono One'",post:'dither'},
 capas:{fps:24,font:"'Lilita One'",ink:'#14213d',bg:['#ffd6a5','#ff8fab'],acc:'#ffffff',lw:0,boil:0,char:'none',cap:"'Lilita One'",layers:true},
 garabato:{fps:8,font:"'Comic Neue'",ink:'#000',bg:['#ffffff','#ffffff'],acc:'#ff0000',lw:7,boil:5,char:'doodle',cap:"'Comic Neue'"}
};
const C=S[ST]||S.flash;
// ---------------- helpers
function rline(pts,amp,k,close){g.beginPath();pts.forEach((p,i)=>{const x=p[0]+(hr(i,k)-.5)*amp*2,y=p[1]+(hr(i+50,k)-.5)*amp*2;i?g.lineTo(x,y):g.moveTo(x,y)});if(close)g.closePath()}
function circlePts(cx,cy,r,n=28){return [...Array(n)].map((_,i)=>{const a=i/n*Math.PI*2;return [cx+Math.cos(a)*r,cy+Math.sin(a)*r]})}
function fit(str,maxW,maxS,font){let s=maxS;g.font=s+'px '+font;while(s>30&&g.measureText(str).width>maxW){s-=6;g.font=s+'px '+font}return s}
function wrap(str,maxW,font,size){g.font=size+'px '+font;const ws=str.split(/\s+/),lines=[];let cur='';ws.forEach(w=>{const tt=cur?cur+' '+w:w;if(g.measureText(tt).width>maxW&&cur){lines.push(cur);cur=w}else cur=tt});if(cur)lines.push(cur);return lines}
function bgGrad(){const gr=g.createLinearGradient(0,0,0,H);gr.addColorStop(0,C.bg[0]);gr.addColorStop(1,C.bg[1]);g.fillStyle=gr;g.fillRect(0,0,W,H)}
// ---------------- captions (real word timings when present)
const say=(M.say||'').replace(/\s+/g,' ').trim(),vd=+M.vd||0,words=say?say.split(' '):[];
let wt;if(Array.isArray(M.wt)&&M.wt.length===words.length)wt=M.wt.map(x=>0.12+x);
else{const wl=w=>w.length+1+(/[.!?:;…]$/.test(w)?9:/,$/.test(w)?3:0),tot=words.reduce((a,w)=>a+wl(w),0)||1;let acc=0;wt=words.map(w=>{const t=0.12+vd*(acc/tot);acc+=wl(w);return t})}
const chunks=[];{let c=[];words.forEach((w,i)=>{c.push(i);if(c.length===3||/[.,;:!?…]$/.test(w)){chunks.push(c);c=[]}});if(c.length)chunks.push(c)}
const curW=t=>{let c=-1;for(let i=0;i<wt.length;i++)if(t>=wt[i])c=i;return c};
const talking=t=>{const c=curW(t);return c>=0&&t<wt[c]+0.12+words[c].length*0.07&&M.voz!==false};
// ---------------- photo for rotoscoping
let foto=null;if(M.foto&&ST==='roto'){foto=new Image();foto.src=M.foto}
// ---------------- ragdoll (verlet) for 'trapo'
const rag={p:[],c:[]};
if(C.char==='rag'){const bx=780,by=1250,P=(x,y)=>rag.p.push({x,y,ox:x,oy:y});
 P(bx,by);P(bx,by+70);P(bx,by+150);P(bx-60,by+90);P(bx+60,by+90);P(bx-40,by+250);P(bx+40,by+250);P(bx-90,by+160);P(bx+90,by+160);
 const L=(a,b)=>rag.c.push([a,b,Math.hypot(rag.p[a].x-rag.p[b].x,rag.p[a].y-rag.p[b].y)]);
 L(0,1);L(1,2);L(1,3);L(1,4);L(2,5);L(2,6);L(3,7);L(4,8);L(3,4);L(0,3);L(0,4)}
let ragT=0;
function ragStep(t){const dt=1/24;while(ragT<t){ragT+=dt;
 rag.p.forEach((p,i)=>{const vx=(p.x-p.ox)*0.985,vy=(p.y-p.oy)*0.985;p.ox=p.x;p.oy=p.y;p.x+=vx;p.y+=vy+1.6});
 // a word "kicks" the doll
 for(const w of wt){if(Math.abs(ragT-w)<dt/2){const p=rag.p[Math.floor(hr(w,3)*9)];p.x+=(hr(w,4)-.5)*40;p.y-=18+hr(w,5)*22;p.ox=p.x+(hr(w,6)-.5)*6}}
 for(let k=0;k<4;k++){rag.c.forEach(([a,b,l])=>{const A=rag.p[a],B=rag.p[b],dx=B.x-A.x,dy=B.y-A.y,d=Math.hypot(dx,dy)||1,f=(d-l)/d/2;A.x+=dx*f;A.y+=dy*f;B.x-=dx*f;B.y-=dy*f});
  rag.p.forEach(p=>{if(p.y>1780){p.y=1780;p.oy=p.y+(p.y-p.oy)*0.4}if(p.y<1050){p.y=1050;p.oy=p.y}if(p.x<560){p.x=560}if(p.x>1040)p.x=1040})}}}
// ---------------- characters
function face(x,y,r,k,t){const tk=talking(t),mo=tk?0.25+0.75*Math.abs(Math.sin(t*22)):0.15,bl=((t+SC[0])%3)<0.12;
 g.fillStyle='#fff';g.strokeStyle=C.ink;g.lineWidth=Math.max(3,r*0.05);
 [[-.35,-.15],[.35,-.15]].forEach(([ex,ey])=>{g.beginPath();g.ellipse(x+ex*r,y+ey*r,r*.2,bl?r*.03:r*.26,0,0,7);g.fill();g.stroke();
  if(!bl){g.fillStyle=C.ink;g.beginPath();g.arc(x+ex*r+r*.05,y+ey*r+r*(isNum?-.06:.04),r*.09,0,7);g.fill();g.fillStyle='#fff'}});
 g.fillStyle='#7a1f2b';g.beginPath();g.ellipse(x,y+r*.42,r*.26,r*.22*mo+3,0,0,7);g.fill();g.stroke()}
function ball(x,y,r,t,k,o={}){g.save();const sq=1+0.06*Math.sin(t*7);g.translate(x,y);g.scale(1/sq,sq);g.translate(-x,-y);
 g.fillStyle=o.fill||'#fff';g.strokeStyle=C.ink;g.lineWidth=C.lw||6;rline(circlePts(x,y,r),C.boil,k,true);g.fill();if(C.lw)g.stroke();
 g.fillStyle=o.patch||C.ink;[[0,-.62],[-.62,.1],[.62,.1],[-.35,.68],[.35,.68]].forEach(([px,py])=>{rline(circlePts(x+px*r,y+py*r,r*.2,5),C.boil*.6,k+7,true);g.fill()});
 face(x,y+r*.05,r*.9,k,t);
 // arms + shoes
 g.lineWidth=Math.max(6,r*.07);g.strokeStyle=C.ink;g.lineCap='round';const wv=talking(t)?Math.sin(t*9)*25:0;
 rline([[x-r*.95,y],[x-r*1.35,y-40+wv],[x-r*1.45,y-r*.9+wv]],C.boil,k+3);g.stroke();rline([[x+r*.95,y],[x+r*1.3,y+30],[x+r*1.25,y+r*.8]],C.boil,k+4);g.stroke();
 g.fillStyle=C.acc;[[-.45,1.12],[.45,1.12]].forEach(([fx,fy])=>{g.beginPath();g.ellipse(x+fx*r,y+fy*r,r*.3,r*.13,0,0,7);g.fill();if(C.lw)g.stroke()});g.restore()}
function stick(x,y,s,t,k,col){g.strokeStyle=col||C.ink;g.lineWidth=C.lw;g.lineCap='round';g.lineJoin='round';
 const tk=talking(t),sw=Math.sin(t*(tk?8:3)),A=s;
 rline(circlePts(x,y-A*1.5,A*.32,16),C.boil,k,true);g.stroke();
 rline([[x,y-A*1.18],[x,y-A*.2]],C.boil,k+1);g.stroke();
 rline([[x,y-A*.95],[x-A*.55,y-A*(.5+(isNum?.6:0))+sw*12],[x-A*.75,y-A*(.2+(isNum?.9:0))]],C.boil,k+2);g.stroke();
 rline([[x,y-A*.95],[x+A*.55,y-A*.55-sw*14],[x+A*.7,y-A*.9-sw*20]],C.boil,k+3);g.stroke();
 rline([[x,y-A*.2],[x-A*.35,y+A*.5]],C.boil,k+4);g.stroke();rline([[x,y-A*.2],[x+A*.35,y+A*.5]],C.boil,k+5);g.stroke();
 g.fillStyle=col||C.ink;const mo=tk?6+Math.abs(Math.sin(t*20))*12:4;g.beginPath();g.ellipse(x,y-A*1.4,A*.1,mo/2,0,0,7);g.fill()}
function drawChar(t,k){const tq=t,cx=820,cy=1560;if(M.still){g.save();g.translate(cx,cy);g.scale(.78,.78);g.translate(-cx,-cy-40);drawChar2(t,k);g.restore();return}drawChar2(t,k)}
function drawChar2(t,k){const tq=t,cx=820,cy=1560;
 switch(C.char){
 case 'ball':ball(cx,cy+Math.abs(Math.sin(tq*3))*-30,150,tq,k,{fill:ST==='vhs'?'#ddd':'#fff'});break;
 case 'clay':{g.save();const r=150,x=cx,y=cy-Math.abs(Math.sin(tq*3))*20;const gr=g.createRadialGradient(x-50,y-60,20,x,y,r*1.1);gr.addColorStop(0,'#fff3e0');gr.addColorStop(.6,'#ffb38a');gr.addColorStop(1,'#c96a42');
  g.fillStyle=gr;rline(circlePts(x,y,r,40),5,k,true);g.fill();for(let i=0;i<60;i++){g.fillStyle='rgba(120,60,30,.10)';g.beginPath();g.arc(x+(hr(i,1)-.5)*r*1.6,y+(hr(i,2)-.5)*r*1.6,4+hr(i,3)*6,0,7);g.fill()}
  face(x,y,r*.9,k,tq);g.restore();break}
 case 'cut':{const x=cx,y=cy;g.save();g.translate(x,y);g.rotate(Math.sin(Math.floor(tq*6))*0.06);g.fillStyle='#ffe0b5';g.strokeStyle='#111';g.lineWidth=4;
  g.beginPath();g.ellipse(0,0,160,140,0,0,7);g.fill();g.stroke();g.fillStyle='#e63946';g.fillRect(-120,120,240,170);g.strokeRect(-120,120,240,170);g.fillStyle='#1d3557';g.fillRect(-150,-150,300,50);
  g.translate(-x,-y);face(x,y,130,k,tq);g.restore();break}
 case 'hose':{const x=cx,y=cy-Math.abs(Math.sin(tq*6))*50;g.fillStyle='#111';g.beginPath();g.ellipse(x,y,135,150,0,0,7);g.fill();
  g.fillStyle='#f6e7c1';g.beginPath();g.ellipse(x,y+30,95,80,0,0,7);g.fill();
  g.strokeStyle='#111';g.lineWidth=16;g.lineCap='round';const a=Math.sin(tq*10)*60;g.beginPath();g.moveTo(x-120,y+20);g.bezierCurveTo(x-220,y-40+a,x-200,y-160,x-150,y-200+a);g.stroke();
  g.beginPath();g.moveTo(x+120,y+20);g.bezierCurveTo(x+220,y+80,x+230,y+160-a,x+180,y+200);g.stroke();
  g.fillStyle='#fff';[[-150,-200+a],[180,200]].forEach(([dx,dy])=>{g.beginPath();g.arc(x+dx,y+dy,34,0,7);g.fill();g.lineWidth=7;g.stroke()});
  // pie-cut eyes
  g.fillStyle='#fff';[[-40,-40],[40,-40]].forEach(([dx,dy])=>{g.beginPath();g.ellipse(x+dx,y+dy,28,44,0,0,7);g.fill();g.fillStyle='#111';g.beginPath();g.moveTo(x+dx,y+dy+6);g.arc(x+dx,y+dy+6,18,-.3,Math.PI*1.6);g.fill();g.fillStyle='#fff'});
  const mo=talking(tq)?30:10;g.fillStyle='#111';g.beginPath();g.ellipse(x,y+60,45,mo,0,0,Math.PI);g.fill();break}
 case 'rag':{ragStep(tq);g.strokeStyle=C.ink;g.lineWidth=18;g.lineCap='round';rag.c.slice(0,8).forEach(([a,b])=>{g.beginPath();g.moveTo(rag.p[a].x,rag.p[a].y);g.lineTo(rag.p[b].x,rag.p[b].y);g.stroke()});
  const h=rag.p[0];g.fillStyle='#fff';g.beginPath();g.arc(h.x,h.y-30,55,0,7);g.fill();g.lineWidth=8;g.stroke();face(h.x,h.y-30,50,k,tq);break}
 case 'cel':{ball(cx,cy-Math.abs(Math.sin(tq*4))*40,155,tq,k,{fill:'#fff'});g.fillStyle='rgba(60,30,120,.25)';g.beginPath();g.arc(cx+40,cy+30,150,-0.4,1.9);g.fill();break}
 case 'poly':{const x=cx,y=cy-Math.abs(Math.sin(tq*3))*30,n=7;for(let i=0;i<n;i++){const a1=i/n*Math.PI*2+tq*.6,a2=(i+1)/n*Math.PI*2+tq*.6;
   g.fillStyle=`hsl(${45+i*8},90%,${45+15*Math.cos(a1)}%)`;g.beginPath();g.moveTo(x,y);g.lineTo(x+Math.cos(a1)*150,y+Math.sin(a1)*150);g.lineTo(x+Math.cos(a2)*150,y+Math.sin(a2)*150);g.fill()}
  g.fillStyle='#111';g.fillRect(x-60,y-40,30,30);g.fillRect(x+30,y-40,30,30);g.fillRect(x-30,y+40,60,talking(tq)?40:12);break}
 case 'voxel':{const s=34,x0=700,y0=1430,map=['..XXX..','.XXXXX.','XX.X.XX','XXXXXXX','XX...XX','.XXXXX.','..XXX..'];
  map.forEach((row,j)=>[...row].forEach((ch,i)=>{if(ch!=='X')return;const isx=x0+(i-j)*s*.9,isy=y0+(i+j)*s*.5-Math.abs(Math.sin(tq*3))*30;cube(isx,isy,s,(j===2&&ch==='X')?'#222':'#f2f2f2')}));break}
 case 'origami':{const x=cx,y=cy;const f=(pts,c)=>{g.fillStyle=c;g.beginPath();pts.forEach((p,i)=>i?g.lineTo(x+p[0],y+p[1]):g.moveTo(x+p[0],y+p[1]));g.closePath();g.fill()};
  const fl=Math.sin(tq*3)*20;f([[0,-160],[140,0],[0,30]],'#ff8a65');f([[0,-160],[-140,0],[0,30]],'#ff7043');f([[-140,0],[0,30],[0,170+fl]],'#f4511e');f([[140,0],[0,30],[0,170+fl]],'#ffab91');
  g.fillStyle='#111';g.beginPath();g.arc(x-40,y-30,10,0,7);g.arc(x+40,y-30,10,0,7);g.fill();break}
 case 'puppet':{const x=cx,y=cy-40+Math.sin(tq*2)*15;g.strokeStyle='rgba(255,230,180,.6)';g.lineWidth=2;[[-90,-120],[90,-120],[0,-160]].forEach(([dx,dy])=>{g.beginPath();g.moveTo(x+dx,0);g.lineTo(x+dx,y+dy);g.stroke()});
  g.fillStyle='#e9c28f';g.strokeStyle='#2b1a10';g.lineWidth=5;g.beginPath();g.ellipse(x,y-120,80,90,0,0,7);g.fill();g.stroke();
  const jaw=talking(tq)?20+Math.abs(Math.sin(tq*15))*25:5;g.fillRect(x-60,y-70+jaw,120,30);g.strokeRect(x-60,y-70+jaw,120,30);
  g.fillStyle='#2b1a10';g.beginPath();g.arc(x-30,y-140,10,0,7);g.arc(x+30,y-140,10,0,7);g.fill();
  g.fillStyle='#ffcf5a';g.fillRect(x-90,y-20,180,200);g.strokeRect(x-90,y-20,180,200);
  const ar=Math.sin(tq*3)*0.6;[[-1,ar],[1,-ar]].forEach(([sd,a])=>{g.save();g.translate(x+sd*90,y);g.rotate(sd*0.4+a);g.fillStyle='#e9c28f';g.fillRect(-15,0,30,150);g.strokeRect(-15,0,30,150);g.restore()});break}
 case 'stick':stick(cx,cy+60,170,tq,k);break;
 case 'stickfight':{stick(300,1740,150,tq,k,'#111');stick(820,1740,150,tq+1.3,k+9,'#e11');
  // the ball flying between them
  const u=(tq*1.2)%1,bx=300+520*(Math.floor(tq*1.2)%2?1-u:u),by=1560-Math.sin(u*Math.PI)*380;g.fillStyle='#fff';g.strokeStyle='#111';g.lineWidth=7;g.beginPath();g.arc(bx,by,32,0,7);g.fill();g.stroke();break}
 case 'shadow':{g.fillStyle='#0b0705';const x=cx,y=cy;g.beginPath();g.moveTo(x-200,y+260);g.quadraticCurveTo(x-120,y-60,x-40,y-80);g.lineTo(x-20,y-200);g.lineTo(x+10,y-110);g.lineTo(x+60,y-210);g.lineTo(x+70,y-90);
  const jaw=talking(tq)?40:5;g.quadraticCurveTo(x+220,y-60,x+190,y+jaw);g.lineTo(x+60,y+20+jaw);g.quadraticCurveTo(x+40,y+180,x+120,y+260);g.closePath();g.fill();
  g.fillStyle=C.bg[0];g.beginPath();g.arc(x+40,y-60,12,0,7);g.fill();break}
 case 'doodle':{g.strokeStyle='#000';g.lineWidth=7;rline(circlePts(cx,cy,140,14),14,k,true);g.fillStyle='#ffff00';g.fill();g.stroke();
  g.fillStyle='#000';g.beginPath();g.arc(cx-45+hr(1,k)*10,cy-30,14,0,7);g.arc(cx+50,cy-35+hr(2,k)*10,9,0,7);g.fill();
  rline([[cx-60,cy+50],[cx,cy+(talking(tq)?100:70)],[cx+60,cy+40]],8,k+2);g.stroke();
  rline([[cx-130,cy+20],[cx-260,cy-60]],10,k+3);g.stroke();rline([[cx+130,cy+20],[cx+250,cy+90]],10,k+4);g.stroke();break}
 }}
function cube(x,y,s,c){const sh=(col,f)=>{const n=parseInt(col.slice(1),16),r=(n>>16)*f,gg=((n>>8)&255)*f,b=(n&255)*f;return `rgb(${r|0},${gg|0},${b|0})`};
 g.fillStyle=sh(c,1);g.beginPath();g.moveTo(x,y);g.lineTo(x+s*.9,y+s*.45);g.lineTo(x,y+s*.9);g.lineTo(x-s*.9,y+s*.45);g.closePath();g.fill();
 g.fillStyle=sh(c,.75);g.beginPath();g.moveTo(x-s*.9,y+s*.45);g.lineTo(x,y+s*.9);g.lineTo(x,y+s*1.8);g.lineTo(x-s*.9,y+s*1.35);g.closePath();g.fill();
 g.fillStyle=sh(c,.55);g.beginPath();g.moveTo(x+s*.9,y+s*.45);g.lineTo(x,y+s*.9);g.lineTo(x,y+s*1.8);g.lineTo(x+s*.9,y+s*1.35);g.closePath();g.fill()}
// voxel text: render text to a tiny grid and stack cubes
let vox=null;function voxText(str,size){const c=document.createElement('canvas');c.width=size*str.length*0.7+10;c.height=size+6;const x=c.getContext('2d');x.font=size+"px 'Silkscreen'";x.fillStyle='#000';x.textBaseline='top';x.fillText(str,2,2);
 const d=x.getImageData(0,0,c.width,c.height).data,cells=[];for(let j=0;j<c.height;j++)for(let i=0;i<c.width;i++)if(d[(j*c.width+i)*4+3]>128)cells.push([i,j]);return {cells,w:c.width,h:c.height}}
// ---------------- backgrounds
function background(t,k){
 bgGrad();
 if(ST==='libreta'){g.strokeStyle='rgba(80,120,200,.35)';g.lineWidth=3;for(let y=260;y<H;y+=62){g.beginPath();g.moveTo(0,y);g.lineTo(W,y);g.stroke()}g.strokeStyle='rgba(232,74,95,.5)';g.beginPath();g.moveTo(120,0);g.lineTo(120,H);g.stroke();
  // page corner flipping at the start of each scene
  const f=cl(t/0.35);if(f<1){g.fillStyle='rgba(0,0,0,.08)';g.beginPath();g.moveTo(W,H);g.lineTo(W-900*(1-f),H);g.lineTo(W,H-1500*(1-f));g.fill()}}
 if(ST==='tiza'){for(let i=0;i<200;i++){g.fillStyle='rgba(255,255,255,'+(0.02+hr(i,9)*0.04)+')';g.fillRect(hr(i,1)*W,hr(i,2)*H,hr(i,3)*90,2)}g.strokeStyle='#8a5a2b';g.lineWidth=40;g.strokeRect(20,20,W-40,H-40)}
 if(ST==='flash'){g.fillStyle='rgba(255,255,255,.18)';for(let i=0;i<4;i++){const x=(i*320+t*40)%1400-200;g.beginPath();g.ellipse(x,300+i*120,160,50,0,0,7);g.fill()}g.fillStyle='#5cc85c';g.fillRect(0,1700,W,220);g.fillStyle='#3d9d3d';g.fillRect(0,1700,W,18)}
 if(ST==='stopmotion'){for(let i=0;i<120;i++){g.fillStyle='rgba(60,40,20,'+hr(i,4)*0.08+')';g.fillRect(hr(i,1)*W,hr(i,2)*H,4,4)}g.fillStyle='#7a5b3a';g.fillRect(0,1720,W,200)}
 if(ST==='plastilina'){g.fillStyle='#e9d8a6';rline([[0,1680],[300,1650],[700,1700],[1080,1660],[1080,1920],[0,1920]],6,k,true);g.fill()}
 if(ST==='recortes'){g.fillStyle='#fff';[[160,260,90],[880,200,70]].forEach(([x,y,r])=>{g.beginPath();g.arc(x+Math.sin(Math.floor(t*4))*6,y,r,0,7);g.arc(x+70,y+10,r*.8,0,7);g.fill()});g.fillStyle='#4f8a2b';g.fillRect(0,1650,W,270)}
 if(ST==='manguera'){g.fillStyle='rgba(120,80,20,.12)';for(let i=0;i<14;i++){g.beginPath();g.arc(540,900,200+i*90,0,7);g.lineWidth=40;g.strokeStyle='rgba(150,100,40,.06)';g.stroke()}}
 if(ST==='cel'){g.save();g.translate(540,880);g.rotate(t*0.2);for(let i=0;i<60;i++){g.rotate(Math.PI*2/60);g.fillStyle=i%2?'rgba(255,255,255,.12)':'rgba(0,0,0,.05)';g.fillRect(0,-8,1600,16)}g.restore()}
 if(ST==='pixel'){g.fillStyle='#37946e';g.fillRect(0,1650,W,270);for(let i=0;i<30;i++){g.fillStyle='#fff';g.fillRect((hr(i,1)*W+t*30*(i%3+1))%W,hr(i,2)*900,8,8)}}
 if(ST==='lowpoly'||ST==='capas'||ST==='papel'){const n=8;for(let j=0;j<14;j++)for(let i=0;i<n;i++){const x0=i*W/n,y0=j*H/14,w=W/n,h=H/14,s=hr(i,j);
   if(ST==='lowpoly'){g.fillStyle=`hsl(${250+s*30},50%,${10+s*14+(j/14)*8}%)`;g.beginPath();g.moveTo(x0,y0);g.lineTo(x0+w,y0);g.lineTo(x0+(s>.5?w:0),y0+h);g.fill();g.fillStyle=`hsl(${250+s*30},50%,${14+s*10}%)`;g.beginPath();g.moveTo(x0+(s>.5?w:0),y0+h);g.lineTo(x0+w,y0);g.lineTo(x0+w,y0+h);g.lineTo(x0,y0+h);g.fill()}}
  if(ST==='papel'){for(let i=0;i<300;i++){g.fillStyle='rgba(150,110,60,.05)';g.fillRect(hr(i,1)*W,hr(i,2)*H,2,30)}}
  if(ST==='capas'){[[1500,'#ffadad',.15,240],[1600,'#bdb2ff',.35,180],[1700,'#a0c4ff',.6,140],[1800,'#14213d',1.0,100]].forEach(([y,c,sp,amp],L)=>{g.fillStyle=c;g.beginPath();g.moveTo(0,H);
   for(let x=0;x<=W+60;x+=60){const xx=x-(t*90*sp)%60;g.lineTo(xx,y-amp*hr(Math.floor((x+t*90*sp)/60),L)*0.8- (L===3?Math.abs(Math.sin(x*.02))*60:0))}g.lineTo(W,H);g.fill()});
   g.fillStyle='#fff6';g.beginPath();g.arc(840-t*12,420,120,0,7);g.fill()}}
 if(ST==='voxel'){for(let i=0;i<12;i++)cube(60+i*90-(t*20%90),1720,46,'#5fbf3f')}
 if(ST==='sombras'){const gr=g.createRadialGradient(540,800,100,540,900,1200);gr.addColorStop(0,'#ffe2a8');gr.addColorStop(1,'#a33a0a');g.fillStyle=gr;g.fillRect(0,0,W,H);g.fillStyle='#0b0705';g.fillRect(0,0,W,90);g.fillRect(0,H-90,W,90)}
 if(ST==='vhs'){g.strokeStyle='rgba(255,42,109,.35)';g.lineWidth=2;for(let k2=-10;k2<=10;k2++){g.beginPath();g.moveTo(540+k2*20,1150);g.lineTo(540+k2*220,H);g.stroke()}for(let j=0;j<10;j++){const u=((j+t)%10)/10,y=1150+(H-1150)*u*u;g.beginPath();g.moveTo(0,y);g.lineTo(W,y);g.stroke()}
  g.fillStyle='#ff2a6d';g.beginPath();g.arc(540,1060,260,Math.PI,0);g.fill()}
 if(ST==='garabato'){g.strokeStyle='#00a2ff';g.lineWidth=10;rline([[60,1760],[400,1720],[800,1780],[1040,1740]],10,k);g.stroke();g.fillStyle='#ffde00';g.beginPath();g.arc(900,260,90,0,7);g.fill()}
 if(ST==='roto'&&foto&&foto.complete){const ar=foto.width/foto.height;const fw=H*ar;g.drawImage(foto,(W-fw)/2-20*t,0,fw*1.05,H*1.05)}
}
// ---------------- text
function drawText(t,k){
 const font=C.font,mw=ST==='pixel'?900:960;
 // kicker
 if(kickT){const a=E((t-.1)/.3);g.globalAlpha=a;const ks=fit(kickT.toUpperCase(),700,ST==='pixel'?34:54,font);g.font=ks+'px '+font;const w=g.measureText(kickT.toUpperCase()).width;
  g.save();g.translate(540,330);g.rotate(ST==='garabato'?-.08:(ST==='recortes'||ST==='stopmotion')?(hr(1,k)-.5)*.08:-.03);
  g.fillStyle=C.acc;if(ST!=='tiza'&&ST!=='sombras'&&ST!=='ascii')g.fillRect(-w/2-26,-ks*.75,w+52,ks*1.4);g.fillStyle=ST==='tiza'?C.acc:(ST==='dither'?'#e8e2d0':C.ink);g.textAlign='center';g.textBaseline='middle';g.fillText(kickT.toUpperCase(),0,0);g.restore();g.globalAlpha=1}
 // big
 const up0=ST==='libreta'||ST==='garabato'||ST==='tiza'?bigT:bigT.toUpperCase();
 const up=(window.__tick&&ST!=='voxel'&&!M.still&&/\d/.test(up0))?window.__tick(up0,(t-0.3)/1.4):up0;
 const maxS=bigT.length<=4?(ST==='pixel'?200:400):(ST==='pixel'?110:250);let s=fit(up,mw,maxS,font);let lines=[up];
 if(s<130&&up.includes(' ')){s=Math.min(maxS,fit(up.split(' ').reduce((a,b)=>a.length>b.length?a:b),mw,maxS,font));lines=wrap(up,mw,font,s)}
 const y0=820-(lines.length-1)*s*.5;
 lines.forEach((ln,li)=>{const y=y0+li*s*1.02;
  if(ST==='voxel'){if(!vox)vox=voxText(ln,16);const cs=Math.min(40,960/vox.w);const ox=540-vox.w*cs*.5,oy=y-vox.h*cs*.8;
   vox.cells.forEach(([i,j],n)=>{const a=cl((t-.2-n*0.002)/.3);if(a<=0)return;cube(ox+i*cs,oy+j*cs*0.9-(1-E(a))*300,cs*0.75,isNum?'#ffc61a':'#ffffff')});return}
  const chars=[...ln];g.font=s+'px '+font;let x=540-g.measureText(ln).width/2;
  chars.forEach((ch,i)=>{const cw=g.measureText(ch).width;const a=cl((t-.25-i*(ST==='tiza'||ST==='libreta'?0.07:0.04))/.35);if(a<=0){x+=cw;return}
   let dx=0,dy=0,rot=0,sc=1;
   if(['flash','cel','plastilina','trapo','garabato'].includes(ST)){sc=0.3+0.7*BK(a);dy=Math.sin(t*4+i)*6}
   if(['stopmotion','recortes','marioneta'].includes(ST)){dx=(hr(i,k)-.5)*(C.jit||4);dy=(hr(i+9,k)-.5)*(C.jit||4)-(1-a)*200;rot=(hr(i+3,k)-.5)*.1}
   if(ST==='squiggle'){dx=(hr(i,k)-.5)*6;dy=(hr(i+5,k)-.5)*6}
   if(ST==='manguera'){dy=Math.sin(t*10+i)*10;sc=1+0.06*Math.sin(t*8+i)}
   if(ST==='papel'){rot=(i%2?.05:-.05);dy=-(1-E(a))*120}
   if(ST==='lowpoly'){dx=Math.round((hr(i,Math.floor(t*15))-.5)*4);sc=0.5+0.5*E(a)}
   if(ST==='capas'){dy=(1-E(a))*160}
   g.save();g.translate(x+cw/2+dx,y+dy);g.rotate(rot);g.scale(sc,sc);g.textAlign='center';g.textBaseline='middle';
   const col=isNum||isEnd?C.acc:(ST==='tiza'?C.ink:(['vhs','ascii','lowpoly','marioneta'].includes(ST)?'#fff':'#fff'));
   if(ST==='papel'){g.fillStyle='rgba(0,0,0,.18)';g.fillText(ch,10,12);g.fillStyle=col==='#fff'?'#ffffff':col;g.fillText(ch,0,0);g.fillStyle='rgba(0,0,0,.08)';g.fillRect(-cw/2,0,cw,s*.45)}
   else if(ST==='tiza'){g.strokeStyle=C.ink;g.lineWidth=3;for(let r=0;r<3;r++){g.globalAlpha=.6;g.strokeText(ch,(hr(r,i)-.5)*4,(hr(r+3,i)-.5)*4)}g.globalAlpha=1}
   else if(ST==='libreta'||ST==='garabato'){g.fillStyle=ST==='libreta'?C.ink:(isNum?C.acc:'#000');g.fillText(ch,0,0)}
   else if(ST==='sombras'){g.fillStyle=C.ink;g.fillText(ch,0,0)}
   else{g.lineJoin='round';g.strokeStyle=C.ink;g.lineWidth=ST==='pixel'?10:(ST==='cel'?22:16);if(!['plastilina','lowpoly','capas','vhs','ascii'].includes(ST))g.strokeText(ch,0,0);
    if(ST==='plastilina'){const gr=g.createLinearGradient(0,-s/2,0,s/2);gr.addColorStop(0,'#fff6e6');gr.addColorStop(1,isNum?'#ff8a3d':'#ffd7a8');g.fillStyle=gr;g.shadowColor='rgba(80,40,20,.45)';g.shadowOffsetY=10;g.shadowBlur=8}
    else if(ST==='vhs'){g.fillStyle='#00e5ff';g.fillText(ch,-5,0);g.fillStyle='#ff2a6d';g.fillText(ch,5,0);g.fillStyle='#fff'}
    else if(ST==='capas'){g.fillStyle=C.ink;g.shadowColor='rgba(0,0,0,.25)';g.shadowOffsetY=14}
    else g.fillStyle=col;
    g.fillText(ch,0,0);g.shadowColor='transparent';
    if(ST==='cel'){g.fillStyle='rgba(0,0,0,.18)';g.save();g.beginPath();g.rect(-cw,0,cw*2,s);g.clip();g.fillText(ch,0,0);g.restore()}}
   g.restore();x+=cw})});
 // small
 if(smallT){const a=E((t-.7)/.4);g.globalAlpha=a;const fs=ST==='pixel'?30:46;const ls=wrap(smallT,800,C.font,fs);const by=y0+lines.length*s*1.02-s*.2+20;
  ls.forEach((ln,i)=>{g.font=fs+'px '+C.font;g.textAlign='center';g.textBaseline='middle';const w=g.measureText(ln).width;
   if(!['tiza','sombras','ascii','libreta','garabato'].includes(ST)){g.fillStyle=ST==='vhs'?'rgba(0,0,0,.6)':'#fff';g.fillRect(540-w/2-24,by+i*fs*1.3-fs*.75,w+48,fs*1.45)}
   g.fillStyle=ST==='tiza'?C.ink:(ST==='vhs'?'#fff':C.ink);g.fillText(ln,540,by+i*fs*1.3)});g.globalAlpha=1}}
function drawCaption(t){const c=curW(t);if(c<0||t>0.12+vd+0.35||!chunks.length)return;const ch=chunks.find(x=>x.includes(c))||chunks[chunks.length-1];
 const txt=ch.filter(i=>i<=c).map(i=>words[i]).join(' ');const up=(ST==='libreta'||ST==='garabato'||ST==='tiza')?txt:txt.toUpperCase();
 const fs=fit(up,900,ST==='pixel'?44:84,C.cap);g.font=fs+'px '+C.cap;g.textAlign='center';g.textBaseline='middle';const y=1330;
 if(['tiza','sombras','ascii'].includes(ST)){g.fillStyle=ST==='sombras'?'#0b0705':C.acc;g.fillText(up,540,y);return}
 g.lineJoin='round';g.lineWidth=ST==='pixel'?8:14;g.strokeStyle=ST==='libreta'||ST==='garabato'?'#fff':'#111';g.strokeText(up,540,y);
 g.fillStyle=ST==='libreta'?C.ink:(ST==='garabato'?'#000':'#fff');g.fillText(up,540,y);
 const last=words[c];const w=g.measureText(up).width,lw=g.measureText((ST==='libreta'||ST==='garabato'||ST==='tiza'?last:last.toUpperCase())).width;g.fillStyle=C.acc==='#111'?'#ff3b3b':C.acc;g.fillRect(540+w/2-lw,y+fs*.55,lw,8)}
// ---------------- post filters
function post(t,k){const P=C.post;if(!P)return;
 if(P==='pixel'||P==='dither'||P==='ascii'){const sw=P==='pixel'?180:(P==='dither'?360:110),sh=Math.round(sw*H/W);lo.width=sw;lo.height=sh;lg.imageSmoothingEnabled=true;lg.drawImage(cv,0,0,sw,sh);
  const im=lg.getImageData(0,0,sw,sh),d=im.data;
  if(P==='pixel'){const pal=[[34,32,52],[69,40,60],[102,57,49],[143,86,59],[223,113,38],[217,160,102],[238,195,154],[251,242,54],[153,229,80],[106,190,48],[55,148,110],[75,105,47],[82,75,36],[50,60,57],[63,63,116],[48,96,130],[91,110,225],[99,155,255],[95,205,228],[203,219,252],[255,255,255],[155,173,183],[132,126,135],[105,106,106],[89,86,82],[118,66,138],[172,50,50],[217,87,99],[215,123,186],[143,151,74],[138,111,48],[0,0,0]];
   for(let i=0;i<d.length;i+=4){let b=0,bd=1e9;for(let j=0;j<pal.length;j++){const p=pal[j],dd=(d[i]-p[0])**2+(d[i+1]-p[1])**2+(d[i+2]-p[2])**2;if(dd<bd){bd=dd;b=j}}d[i]=pal[b][0];d[i+1]=pal[b][1];d[i+2]=pal[b][2]}
   lg.putImageData(im,0,0);g.imageSmoothingEnabled=false;g.drawImage(lo,0,0,W,H);g.imageSmoothingEnabled=true}
  if(P==='dither'){const B=[[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]];for(let y=0;y<sh;y++)for(let x=0;x<sw;x++){const i=(y*sw+x)*4,l=(d[i]*.3+d[i+1]*.59+d[i+2]*.11)/255,v=l>(B[y%4][x%4]+.5)/16?1:0;
    d[i]=v?232:17;d[i+1]=v?226:17;d[i+2]=v?208:17}lg.putImageData(im,0,0);g.imageSmoothingEnabled=false;g.drawImage(lo,0,0,W,H);g.imageSmoothingEnabled=true}
  if(P==='ascii'){const chars=' .:-=+*#%@';g.fillStyle=C.bg[1];g.fillRect(0,0,W,H);const cw=W/sw,chh=H/sh;g.font=Math.round(chh*1.15)+"px 'VT323'";g.textAlign='center';g.textBaseline='middle';
   let mn=255,mx=0;for(let i=0;i<d.length;i+=4){const l=d[i]*.3+d[i+1]*.59+d[i+2]*.11;if(l<mn)mn=l;if(l>mx)mx=l}
   for(let y=0;y<sh;y++)for(let x=0;x<sw;x++){const i=(y*sw+x)*4,l=Math.pow(((d[i]*.3+d[i+1]*.59+d[i+2]*.11)-mn)/Math.max(1,mx-mn),0.7);const c=chars[Math.min(9,Math.floor(l*10))];if(c===' ')continue;g.fillStyle=l>.7?C.acc:(l>.3?C.ink:'#3f9a4f');g.fillText(c,x*cw+cw/2,y*chh+chh/2)}}}
 if(P==='vhs'){const im=g.getImageData(0,0,W,H);const band=(t*300)%H;g.putImageData(im,Math.round(Math.sin(t*50)*3),0);
  g.globalCompositeOperation='screen';g.fillStyle='rgba(255,0,80,.05)';g.fillRect(0,0,W,H);g.globalCompositeOperation='source-over';
  g.fillStyle='rgba(255,255,255,.08)';g.fillRect(0,band,W,26);for(let y=0;y<H;y+=4){g.fillStyle='rgba(0,0,0,.18)';g.fillRect(0,y,W,1.5)}
  g.font="56px 'VT323'";g.fillStyle='#fff';g.textAlign='left';g.fillText('▶ PLAY   SP',60,150);g.textAlign='right';g.fillText('00:0'+SC[0]+':'+String(Math.floor(t*10)%60).padStart(2,'0'),1020,150)}
 if(P==='sepia'){g.fillStyle='rgba(112,66,20,.18)';g.globalCompositeOperation='multiply';g.fillRect(0,0,W,H);g.globalCompositeOperation='source-over';
  for(let i=0;i<40;i++){g.fillStyle='rgba(30,20,10,'+hr(i,k)*0.35+')';g.fillRect(hr(i,k+1)*W,hr(i,k+2)*H,2,hr(i,k+3)*90)}
  const vg=g.createRadialGradient(540,960,500,540,960,1150);vg.addColorStop(0,'rgba(0,0,0,0)');vg.addColorStop(1,'rgba(30,15,0,.7)');g.fillStyle=vg;g.fillRect(0,0,W,H);g.globalAlpha=0.06+0.06*hr(k,1);g.fillStyle='#fff';g.fillRect(0,0,W,H);g.globalAlpha=1}
 if(P==='snap'){const im=g.getImageData(0,0,W,H);g.imageSmoothingEnabled=false;lo.width=W/3;lo.height=H/3;lg.drawImage(cv,0,0,W/3,H/3);g.drawImage(lo,0,0,W,H);g.imageSmoothingEnabled=true}
 if(P==='roto'){lo.width=270;lo.height=480;lg.drawImage(cv,0,0,270,480);const im=lg.getImageData(0,0,270,480),d=im.data,o=new Uint8ClampedArray(d.length);
  const L=(x,y)=>{const i=(Math.min(479,Math.max(0,y))*270+Math.min(269,Math.max(0,x)))*4;return d[i]*.3+d[i+1]*.59+d[i+2]*.11};
  for(let y=0;y<480;y++)for(let x=0;x<270;x++){const gx=L(x+1,y)-L(x-1,y),gy=L(x,y+1)-L(x,y-1),e=Math.hypot(gx,gy),i=(y*270+x)*4,l=L(x,y);const pv=l>170?250:l>110?205:150;
   const ink=e>38?0:pv;o[i]=ink===0?20:Math.min(255,pv+5);o[i+1]=ink===0?20:pv;o[i+2]=ink===0?24:Math.max(0,pv-18);o[i+3]=255}
  im.data.set(o);lg.putImageData(im,0,0);g.drawImage(lo,(hr(1,k)-.5)*4,(hr(2,k)-.5)*4,W,H)}
 if(P==='shadow'){g.fillStyle='rgba(255,170,60,.10)';g.fillRect(0,0,W,H)}}
// ---------------- frame
window.__arte=function(t,T){
 const tq=Math.floor(t*C.fps)/C.fps,k=Math.floor(t*12);
 g.setTransform(1,0,0,1,0,0);g.globalAlpha=1;
 if(C.jit&&(ST==='stopmotion'||ST==='plastilina')){g.translate((hr(k,1)-.5)*C.jit,(hr(k,2)-.5)*C.jit)}
 background(tq,k);
 if(ST==='roto'){post(tq,k);g.setTransform(1,0,0,1,0,0)}
 drawText(tq,k);drawChar(tq,k);drawCaption(t);
 // brand
 g.setTransform(1,0,0,1,0,0);g.font=(ST==='pixel'?'26px ':'40px ')+C.font;g.textAlign='left';g.textBaseline='alphabetic';g.fillStyle=['tiza','vhs','ascii','lowpoly','marioneta'].includes(ST)?'#fff':C.ink;
 const by2=M.still?1600:1860;g.fillText('EGG',50,by2);g.textAlign='right';g.font=(ST==='pixel'?'18px ':'30px ')+C.font;g.fillText('easygoldglitch.com',1030,by2);
 if(ST!=='roto')post(tq,k);
 // scene-in wipe
 if(t<0.2&&!M.still){g.fillStyle=ST==='tiza'?'#1d2f25':'#000';g.globalAlpha=1-t/0.2;g.fillRect(0,0,W,H);g.globalAlpha=1}
};
})();
</script>"""



def still(big: str, small: str, kick: str, estilo: str, out: str, w: int = 1080, h: int = 1350) -> str | None:
    """The same art style as a still image for a post (cover / text card). 1080×1350 by default (feed 4:5)."""
    import json
    import os
    from playwright.sync_api import sync_playwright
    meta = {"fmt": {"estilo": estilo}, "big": big or "", "small": small or "", "kick": kick or "", "still": True,
            "say": "", "vd": 0}
    html = ("<html><head><meta charset='utf-8'></head><body><script>window.__meta=" + json.dumps(meta, ensure_ascii=False)
            + ";window.__scene=[1,3];</script>" + ARTE + "</body></html>")
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            pg = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            pg.set_content(html, wait_until="networkidle")
            pg.evaluate("document.fonts.ready.then(()=>1)")
            for i in range(0, 72, 3):
                pg.evaluate(f"window.__arte({i / 24:.3f},3)")
            top = max(0, min(1920 - h, 240))
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            pg.screenshot(path=out, type="jpeg", quality=93, clip={"x": 0, "y": top, "width": w, "height": h})
            b.close()
        return out
    except Exception as e:
        print("  imagen con estilo no disponible:", str(e)[:200])
        return None


def estilo_para(key: str, recientes: list | None = None) -> str:
    import hashlib
    cands = [e for e in ESTILOS if e not in (recientes or [])[-8:] and e != "roto"] or list(ESTILOS)
    return cands[int(hashlib.md5(("img|" + key).encode()).hexdigest()[:6], 16) % len(cands)]
