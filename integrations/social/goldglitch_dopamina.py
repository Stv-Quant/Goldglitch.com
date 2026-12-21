"""EGG motion · capa "dopamina": movimiento de cámara y golpes visuales encima de TODOS los motores.

Se aplica a cualquier formato (señal, toon, pop, alerta, real, arte). Nombres según el vocabulario de animación:
  push-in continuo     la cámara nunca está quieta: empuje lento (ease-in-out) durante toda la escena
  punch-in por palabra cada palabra de la voz da un golpe de zoom corto (ease-out ~180 ms); en las cifras, más fuerte
  shake en las cifras  sacudida breve cuando la voz dice un número o un porcentaje
  entradas             cada escena entra distinto (orquestación): scale-in con blur, whip pan lateral o giro
  pattern interrupt    en escenas largas, un snap-zoom cada ~2,4 s para resetear la atención
  burst                ráfaga de chispas/confeti al entrar la escena y en cada cifra dicha
  number ticker        __tick(): los motores cuentan la cifra grande desde 0 hasta su valor
  progress bar         barra de avance del video arriba (goal-gradient: "ya casi termina")
La exageración es de la forma; los datos no cambian.
"""
from __future__ import annotations

TICK = r"""<script>
window.__bigText=function(){const el=document.querySelector('[data-m=big]');if(!el)return '';return (el.dataset.count&&el.dataset.n)?el.dataset.n+'%':el.textContent.trim()};
window.__tick=function(s,p){p=Math.min(1,Math.max(0,p));if(p>=1||!s)return s;const m=String(s).match(/\d[\d.,]*/);if(!m)return s;
 const raw=m[0],dec=(raw.match(/[.,](\d{1,2})$/)||[0,''])[1].length,sep=dec?raw.slice(-dec-1,-dec):'',num=parseFloat(raw.replace(/[.,](?=\d{3}(\D|$))/g,'').replace(',', '.'));
 if(!isFinite(num))return s;const e=1-Math.pow(1-p,3),v=num*e;let out=dec?v.toFixed(dec).replace('.',sep||'.'):String(Math.round(v));
 if(!dec&&raw.length>4&&/[.,]\d{3}/.test(raw)){out=Math.round(v).toLocaleString('es-CO')}
 return String(s).replace(raw,out)};
</script>"""

DOPA_EDITORIAL = r"""<script>
(function(){
const SC=window.__scene||[0,1],M=window.__meta||{};
const cl=x=>Math.min(1,Math.max(0,x)),EO=x=>{x=cl(x);return 1-Math.pow(1-x,3)},EIO=x=>{x=cl(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
const html=document.documentElement,body=document.body;
if(!M.bg)html.style.background='#000';
html.style.overflow='hidden';body.style.transformOrigin='540px 960px';body.style.willChange='transform,opacity';
// editorial: a slow push-in and a soft entrance (fade + 28 px rise); no punches, shakes, bursts, flashes or bars
window.__dopa=function(t,T){
 T=Math.max(T,0.1);const k=t/T;
 const s=1+0.022*EIO(k),e=EO(t/0.6),ty=(1-e)*28;
 body.style.transform='translateY('+ty.toFixed(1)+'px) scale('+s.toFixed(4)+')';
 body.style.opacity=SC[0]>0||t<0.6?String(0.15+0.85*e):'1';
 body.style.filter='';
};
})();
</script>"""

DOPA = r"""<script>
(function(){
const M=window.__meta||{},SC=window.__scene||[0,1],LK=window.__look||'';
if(M.fmt&&M.fmt.dopamina===false)return;
const say=(M.say||'').replace(/\s+/g,' ').trim(),vd=+M.vd||0,words=say?say.split(' '):[];
let wt;if(Array.isArray(M.wt)&&M.wt.length===words.length)wt=M.wt.map(x=>0.12+x);
else{const wl=w=>w.length+1+(/[.!?:;…]$/.test(w)?9:/,$/.test(w)?3:0),tot=words.reduce((a,w)=>a+wl(w),0)||1;let acc=0;wt=words.map(w=>{const t=0.12+vd*(acc/tot);acc+=wl(w);return t})}
const numW=words.map(w=>/\d|%|por ciento|cien|mil|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|veinte|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa/i.test(w));
const cl=x=>Math.min(1,Math.max(0,x)),EO=x=>{x=cl(x);return 1-Math.pow(1-x,3)},EIO=x=>{x=cl(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
const hr=(a,b)=>{let h=Math.sin(a*127.1+b*311.7+SC[0]*17.3)*43758.5453;return h-Math.floor(h)};
const html=document.documentElement,body=document.body;
const transparent=!!M.bg;
if(!transparent)html.style.background='#000';
html.style.overflow='hidden';body.style.transformOrigin='540px 900px';body.style.willChange='transform';
// particles + progress live outside the moving body so they stay sharp
const cv=document.createElement('canvas');cv.width=1080;cv.height=1920;cv.style.cssText='position:fixed;left:0;top:0;width:1080px;height:1920px;z-index:2147483000;pointer-events:none';
html.appendChild(cv);const g=cv.getContext('2d');
const PAL=['#ffd23f','#ffffff','#ff4d6d','#2ec4f1','#5be3a0','#ffb400'];
const bursts=[];if(SC[0]>0)bursts.push({t:0.05,n:22,x:540,y:820,big:false});
wt.forEach((w,i)=>{if(numW[i]&&(i===0||!numW[i-1]))bursts.push({t:w,n:30,x:540,y:820,big:true})});
const mode=(SC[0]*7+(M.say||'').length)%4;
const showBar=LK!=='pop'&&SC[1]>2;
window.__dopa=function(t,T){
 T=Math.max(T,0.1);const k=t/T;
 // continuous push-in, never static
 let s=1+0.035*EIO(k),tx=0,ty=0,rot=0,blur=0;
 // punch-in on each spoken word (stronger on numbers) + shake on numbers
 let imp=0,num=0;for(let i=0;i<wt.length;i++){const a=t-wt[i];if(a>=0&&a<0.24){const v=Math.exp(-a*15);imp+=v;if(numW[i])num+=v}}
 s+=0.008*Math.min(imp,2)+0.025*Math.min(num,1.2);
 tx+=Math.sin(t*40)*num*6;ty+=Math.cos(t*33)*num*4;
 // scene entrance, orchestrated: a different move each scene
 const e=cl(t/0.45),ie=1-EO(e);
 if(SC[0]>0||t<0.3){
  if(mode===0){s*=1+0.24*ie;blur=ie*9}
  else if(mode===1){tx+=ie*(SC[0]%2?1:-1)*760;blur=ie*12}
  else if(mode===2){rot+=ie*-7;s*=1+0.14*ie;blur=ie*6}
  else{ty+=ie*-520;blur=ie*10}}
 // pattern interrupt in long scenes
 if(T>4.5){const a=t-Math.floor(t/3.6)*3.6;if(t>1.8&&a<0.22)s*=1+0.03*(1-a/0.22)}
 body.style.transform='translate('+tx.toFixed(1)+'px,'+ty.toFixed(1)+'px) rotate('+rot.toFixed(2)+'deg) scale('+s.toFixed(4)+')';
 body.style.filter=blur>0.3?'blur('+blur.toFixed(1)+'px)':'';
 // bursts
 g.clearRect(0,0,1080,1920);
 bursts.forEach((b,bi)=>{const a=t-b.t;if(a<0||a>1.1)return;for(let i=0;i<b.n;i++){const ang=hr(i,bi)*Math.PI*2,sp=(b.big?900:600)*(0.4+hr(i+40,bi)),
   x=b.x+Math.cos(ang)*sp*a,y=b.y+Math.sin(ang)*sp*a+700*a*a,al=Math.max(0,1-a/1.1);g.save();g.globalAlpha=al;g.translate(x,y);g.rotate(a*8+i);
   g.fillStyle=PAL[i%PAL.length];if(i%3===0){g.beginPath();for(let j=0;j<10;j++){const r=j%2?7:18,aa=j/10*Math.PI*2;g.lineTo(Math.cos(aa)*r,Math.sin(aa)*r)}g.fill()}
   else g.fillRect(-6,-14,12,28*Math.abs(Math.cos(a*10+i)));g.restore()}});
 // white flash on number hits
 if(num>0.8){g.fillStyle='rgba(255,255,255,'+Math.min(0.12,(num-0.8)*0.3)+')';g.fillRect(0,0,1080,1920)}
 // progress bar (goal-gradient)
 if(showBar){const p=(SC[0]+cl(k))/SC[1];g.fillStyle='rgba(0,0,0,.35)';g.fillRect(0,0,1080,12);const gr=g.createLinearGradient(0,0,1080,0);gr.addColorStop(0,'#ffd23f');gr.addColorStop(1,'#ff4d6d');g.fillStyle=gr;g.fillRect(0,0,1080*p,12)}
};
})();
</script>"""


def capa() -> str:
    """The motion layer for every scene: calm editorial (default) or the old dopamine one (REDES_ESTILO=viral)."""
    import os
    return DOPA if os.environ.get("REDES_ESTILO", "editorial") != "editorial" else DOPA_EDITORIAL
