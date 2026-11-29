"""EGG motion · look "toon": dibujo animado con mucha vida.

Una capa propia que reemplaza el diseño de la escena (lee el texto grande, el pequeño y el kicker de la página):
  fondo     colores planos que cambian por escena, rayos de sol girando, semitono de cómic y garabatos que "hierven"
            (se redibujan 12 veces por segundo, como la animación hecha a mano)
  texto     letras de caricatura que rebotan una por una (squash & stretch), contorno grueso y sombra de sticker,
            estallido de cómic detrás de los números
  Pibe      la mascota de EGG (un balón con cara, original): entra saltando, parpadea, mira el dato, señala, y mueve
            la boca al ritmo de la voz palabra por palabra
  subtítulos  en globo de cómic, sincronizados con los tiempos reales de cada palabra (meta.wt)
  cortes    entrada en iris (círculo que se abre) y confeti en el cierre
"""
from __future__ import annotations

TOON_LOOKS = ("toon",)

TOON = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Luckiest+Guy&family=Bangers&family=Baloo+2:wght@700;800&family=Fredoka:wght@600;700&display=block');
body.tn{background:#000!important}
body.tn>*:not(.tn){visibility:hidden!important}
.tn{position:fixed;inset:0;overflow:hidden;z-index:50;visibility:visible}
.tn *{box-sizing:border-box}
.tn-bg{position:absolute;inset:0}
.tn-rays{position:absolute;left:50%;top:40%;width:3400px;height:3400px;margin:-1700px 0 0 -1700px;border-radius:50%;opacity:.55}
.tn-dots{position:absolute;inset:0;background-image:radial-gradient(rgba(0,0,0,.16) 30%,transparent 33%);background-size:22px 22px;mix-blend-mode:multiply}
.tn-vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 42%,transparent 55%,rgba(0,0,0,.35))}
.tn-doo{position:absolute;inset:0}
.tn-burst{position:absolute;left:50%;top:0;width:1000px;height:1000px;margin-left:-500px}
.tn-big{position:absolute;left:30px;right:30px;text-align:center;font-family:'Luckiest Guy','Baloo 2',Anton,sans-serif;line-height:.92;
 color:#fff;-webkit-text-stroke:14px #111;paint-order:stroke fill;letter-spacing:.02em;white-space:normal}
.tn-big span{display:inline-block;transform-origin:50% 90%;text-shadow:12px 14px 0 #111}
.tn-small{position:absolute;left:90px;right:90px;text-align:center;font:800 54px/1.12 'Baloo 2',sans-serif;color:#111;
 background:#fff;border:7px solid #111;border-radius:26px;padding:16px 30px;box-shadow:10px 12px 0 #111}
.tn-kick{position:absolute;left:50%;top:300px;font:400 50px/1 'Luckiest Guy',Anton,sans-serif;color:#111;background:#ffd23f;
 border:7px solid #111;border-radius:16px;padding:16px 30px 8px;box-shadow:8px 10px 0 #111;white-space:nowrap;letter-spacing:.04em}
.tn-logo{position:absolute;left:48px;top:64px;font:400 54px/1 'Luckiest Guy',Anton,sans-serif;color:#ffd23f;-webkit-text-stroke:8px #111;
 paint-order:stroke fill;text-shadow:6px 7px 0 #111}
.tn-url{position:absolute;left:48px;bottom:56px;font:800 34px/1 'Baloo 2',sans-serif;color:#111;background:#fff;border:5px solid #111;
 border-radius:40px;padding:12px 26px 8px;box-shadow:6px 7px 0 #111}
.tn-cap{position:absolute;left:60px;right:60px;top:1255px;text-align:center}
.tn-cap .bub{display:inline-block;background:#fff;border:8px solid #111;border-radius:40px;padding:18px 34px 6px;box-shadow:10px 12px 0 #111;
 font:400 92px/1.05 'Luckiest Guy',Anton,sans-serif;color:#111;letter-spacing:.02em;text-transform:uppercase}
.tn-cap span{display:inline-block;margin:0 .12em;padding:0 .12em;border-radius:14px}
.tn-cap .on{background:#ffd23f}
.tn-pibe{position:absolute;width:520px;height:520px;right:10px;bottom:110px;transform-origin:50% 100%}
.tn-cf{position:absolute;width:22px;height:34px;border:3px solid #111;border-radius:4px}
.tn-iris{position:absolute;inset:0;background:#000;pointer-events:none}
</style>
<script>
(function(){
const M=window.__meta||{},F=M.fmt||{},SC=window.__scene||[0,1],W=1080,H=1920;
document.body.classList.add('tn');
const cl=x=>Math.min(1,Math.max(0,x)),E=x=>{x=cl(x);return 1-Math.pow(1-x,3)};
const BK=x=>{x=cl(x);const c=1.9;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};          // back-out: overshoot
const EL=x=>{x=cl(x);return x===0?0:x===1?1:Math.pow(2,-9*x)*Math.sin((x*10-0.75)*2.094)+1};    // elastic
let seed=(SC[0]+1)*9301+((M.say||'').length*49297)%233280;const R=()=>{seed=(seed*9301+49297)%233280;return seed/233280};
const PAL=[["#2ec4f1","#1b98e0","#ffd23f"],["#ff5d5d","#e23b3b","#ffe14d"],["#ffd23f","#ffb400","#ff4d6d"],["#5be3a0","#22b573","#ffd23f"],
 ["#9b6bff","#6c3dff","#5be3ff"],["#ff8a3d","#ff6a00","#fff07a"],["#ff6fb5","#e0408f","#ffe14d"],["#3dd6d0","#14a3a8","#ff5d5d"]];
const PSET=F.pals||[0,1,2,3,4,5,6,7];const pal=F.oscuro?["#1b1036","#07040f",["#ffd23f","#5be3ff","#ff4d6d"][SC[0]%3]]:PAL[PSET[(SC[0]*3+((M.say||'').length))%PSET.length]];
const q=s=>document.querySelector('[data-m='+s+']');
const bigT=((window.__bigText?window.__bigText():((q('big')||{}).textContent||''))).trim(),smallT=((q('small')||{}).textContent||'').trim(),kickT=((q('kick')||{}).textContent||'').trim();
const isNum=/\d|\?|%/.test(bigT),isEnd=/GRATIS/i.test(bigT),isQ=/^\s*[¿?]/.test(bigT);
const root=document.createElement('div');root.className='tn';document.body.appendChild(root);
root.innerHTML="<div class='tn-bg'></div><div class='tn-rays'></div><div class='tn-dots'></div><svg class='tn-doo' viewBox='0 0 1080 1920'></svg>"+
 "<svg class='tn-burst' viewBox='-500 -500 1000 1000'><polygon/></svg><div class='tn-vig'></div>"+
 "<div class='tn-logo'>EGG</div><div class='tn-kick'></div><div class='tn-big'></div><div class='tn-small'></div><div class='tn-cap'></div>"+
 "<svg class='tn-pibe' viewBox='-260 -300 520 520'></svg><div class='tn-url'>easygoldglitch.com</div><div class='tn-iris'></div>";
const $=c=>root.querySelector('.'+c);
$('tn-bg').style.background='radial-gradient(ellipse at 50% 38%,'+pal[0]+','+pal[1]+')';
$('tn-rays').style.background=F.fondo==='cuadros'?'repeating-conic-gradient(rgba(255,255,255,.16) 0 25%,transparent 0 50%) 0 0/160px 160px':F.fondo==='ondas'?'repeating-radial-gradient(circle,rgba(255,255,255,.18) 0 40px,transparent 40px 90px)':'repeating-conic-gradient(rgba(255,255,255,.22) 0 9deg,transparent 9deg 18deg)';
if(F.fondo==='cuadros'){const r=$('tn-rays');r.style.borderRadius='0'}
if(F.fuente){root.querySelectorAll('.tn-big,.tn-cap,.tn-kick,.tn-logo').forEach(e=>e.style.fontFamily=F.fuente)}
if(F.comic){root.insertAdjacentHTML('beforeend',"<div style='position:absolute;inset:24px;border:14px solid #111;border-radius:18px;pointer-events:none'></div><div class='tn-ono' style=\"position:absolute;left:60px;top:1080px;font:400 110px/1 'Bangers','Luckiest Guy',sans-serif;color:#ffd23f;-webkit-text-stroke:9px #111;paint-order:stroke fill;text-shadow:8px 9px 0 #111\">"+(['¡ZAS!','¡BOOM!','¡WOW!','¡PUM!','¡OJO!'][SC[0]%5])+"</div>")}
// ---- text
const big=$('tn-big'),bigLen=bigT.length,fs=bigLen<=3?420:bigLen<=6?280:bigLen<=10?190:bigLen<=16?150:112;
big.style.fontSize=fs+'px';big.style.top=(isNum?560:590)-(fs>250?60:0)+'px';
big.innerHTML=bigT.split(/\s+/).map(w=>"<b style='display:inline-block;white-space:nowrap;font-weight:400'>"+[...w].map(ch=>'<span>'+ch.replace(/</g,'&lt;')+'</span>').join('')+'</b>').join(' ');
const letters=[...big.querySelectorAll('span')];
{const longest=Math.max(...bigT.split(/\s+/).map(w=>w.length));const cap=Math.floor(1000/(Math.max(longest,1)*0.62));if(fs>cap)big.style.fontSize=cap+'px'}letters.forEach(s=>{s.style.color=isNum||isEnd?pal[2]:'#fff'});
const small=$('tn-small');if(smallT){small.textContent=smallT}else small.style.display='none';
const kick=$('tn-kick');if(kickT){kick.textContent=kickT.toUpperCase()}else kick.style.display='none';
// ---- burst behind numbers
const bp=root.querySelector('.tn-burst polygon');{let p=[];const n=18;for(let i=0;i<n*2;i++){const a=i/(n*2)*Math.PI*2,r=i%2?300:470+R()*40;p.push((Math.cos(a)*r).toFixed(0)+','+(Math.sin(a)*r).toFixed(0))}
 bp.setAttribute('points',p.join(' '));bp.setAttribute('fill',isEnd?'#fff':'#111');bp.setAttribute('stroke','#111');bp.setAttribute('stroke-width','14')}
const burst=$('tn-burst');burst.style.display=isNum||isEnd?'block':'none';
// ---- doodles that boil
const doo=$('tn-doo'),DOO=[...Array(14)].map(()=>({x:60+R()*960,y:180+R()*1500,k:Math.floor(R()*4),s:30+R()*40,r:R()*6,c:R()<.5?'#fff':'#111'}));
const shape=(d,j)=>{const s=d.s,J=()=>(R()-.5)*5*j;switch(d.k){
 case 0:{let p='';for(let i=0;i<10;i++){const a=i/10*Math.PI*2-Math.PI/2,r=i%2?s*.42:s;p+=(i?'L':'M')+(Math.cos(a)*r+J()).toFixed(1)+' '+(Math.sin(a)*r+J()).toFixed(1)}return p+'Z'}
 case 1:return 'M'+(-s+J())+' '+J()+'L'+(s+J())+' '+J()+'M'+J()+' '+(-s+J())+'L'+J()+' '+(s+J());
 case 2:return 'M'+(-s)+' 0Q'+(-s/2)+' '+(-s+J())+' 0 0T'+s+' 0';
 default:return 'M'+(s*.6+J())+' 0A'+(s*.6)+' '+(s*.6)+' 0 1 1 '+(s*.6-.1+J())+' -1';}};
// ---- Pibe, the mascot (an original cartoon football)
const pibe=$('tn-pibe');if(F.mascota===false){pibe.style.display='none';root.querySelector('.tn-cap').style.top='1450px'}
pibe.innerHTML="<ellipse class='sh' cx='0' cy='212' rx='150' ry='18' fill='rgba(0,0,0,.28)'/>"+
 "<g class='body'>"+
 "<path class='armL' d='M-150 20 Q-215 60 -205 130' stroke='#111' stroke-width='16' fill='none' stroke-linecap='round'/>"+
 "<path class='armR' d='M150 20 Q215 -10 230 -80' stroke='#111' stroke-width='16' fill='none' stroke-linecap='round'/>"+
 "<circle class='gL' cx='-205' cy='135' r='26' fill='#fff' stroke='#111' stroke-width='9'/><circle class='gR' cx='230' cy='-85' r='26' fill='#fff' stroke='#111' stroke-width='9'/>"+
 "<path d='M-70 150 L-80 200' stroke='#111' stroke-width='16' stroke-linecap='round'/><path d='M70 150 L80 200' stroke='#111' stroke-width='16' stroke-linecap='round'/>"+
 "<path d='M-130 188 q0 -30 50 -30 q35 0 35 30 z' fill='#ff4d6d' stroke='#111' stroke-width='9'/><path d='M130 188 q0 -30 -50 -30 q-35 0 -35 30 z' fill='#ff4d6d' stroke='#111' stroke-width='9'/>"+
 "<circle cx='0' cy='0' r='165' fill='#fff' stroke='#111' stroke-width='12'/>"+
 "<polygon points='0,-165 40,-138 25,-100 -25,-100 -40,-138' fill='#111'/>"+
 "<polygon points='-160,-40 -128,-70 -100,-45 -110,-5 -150,5' fill='#111'/><polygon points='160,-40 128,-70 100,-45 110,-5 150,5' fill='#111'/>"+
 "<polygon points='-95,130 -60,110 -30,135 -45,160 -85,160' fill='#111'/><polygon points='95,130 60,110 30,135 45,160 85,160' fill='#111'/>"+
 "<g class='eyes'><ellipse class='eL' cx='-52' cy='-28' rx='40' ry='48' fill='#fff' stroke='#111' stroke-width='9'/><ellipse class='eR' cx='52' cy='-28' rx='40' ry='48' fill='#fff' stroke='#111' stroke-width='9'/>"+
 "<circle class='pL' cx='-46' cy='-20' r='17' fill='#111'/><circle class='pR' cx='58' cy='-20' r='17' fill='#111'/>"+
 "<circle class='hL' cx='-40' cy='-28' r='6' fill='#fff'/><circle class='hR' cx='64' cy='-28' r='6' fill='#fff'/>"+
 "</g>"+
 "<path class='brL' d='M-92 -95 Q-55 -112 -18 -98' stroke='#111' stroke-width='13' fill='none' stroke-linecap='round'/><path class='brR' d='M18 -98 Q55 -112 92 -95' stroke='#111' stroke-width='13' fill='none' stroke-linecap='round'/>"+
 "<path class='mouth' d='' fill='#7a1f2b' stroke='#111' stroke-width='9' stroke-linejoin='round'/>"+
 "<ellipse class='ck1' cx='-100' cy='45' rx='22' ry='12' fill='#ff8fa3' opacity='.8'/><ellipse class='ck2' cx='100' cy='45' rx='22' ry='12' fill='#ff8fa3' opacity='.8'/>"+
 "</g>";
const P=c=>pibe.querySelector('.'+c);
// ---- word timing (real times from the voice when available)
const say=(M.say||'').replace(/\s+/g,' ').trim(),vd=+M.vd||0,words=say?say.split(' '):[];
let wt;if(Array.isArray(M.wt)&&M.wt.length===words.length)wt=M.wt.map(x=>0.12+x);
else{const wl=w=>w.length+1+(/[.!?:;…]$/.test(w)?9:/,$/.test(w)?3:0),tot=words.reduce((a,w)=>a+wl(w),0)||1;let acc=0;wt=words.map(w=>{const t=0.12+vd*(acc/tot);acc+=wl(w);return t})}
const we=words.map((w,i)=>Math.min(i+1<wt.length?wt[i+1]:0.12+vd,wt[i]+0.12+w.length*0.075));
const chunks=[];{let c=[];words.forEach((w,i)=>{c.push(i);const nx=words[i+1]||'';if(c.length===2||(w.length>3&&/[.,;:!?…]$/.test(w))||(c.length===1&&(w.length+nx.length)>12)){chunks.push(c);c=[]}});if(c.length)chunks.push(c)}
const cap=$('tn-cap'),capEnd=0.12+vd+0.35;
// ---- confetti on the outro
const cfs=isEnd?[...Array(70)].map(()=>{const d=document.createElement('div');d.className='tn-cf';d.style.background=['#ffd23f','#ff4d6d','#2ec4f1','#5be3a0','#fff','#9b6bff'][Math.floor(R()*6)];root.appendChild(d);
 return {d,x:540+(R()-.5)*200,y:700,vx:(R()-.5)*1500,vy:-900-R()*900,r:R()*360,vr:(R()-.5)*900,dl:0.25+R()*0.2}}):[];
window.__toon=function(t,T){
 const f12=Math.floor(t*12);
 // background life
 $('tn-rays').style.transform='rotate('+(t*14+SC[0]*20)+'deg)';
 if(f12!==window.__tf){window.__tf=f12;seed=f12*7919+SC[0]*31;
  doo.innerHTML=DOO.map(d=>"<path d='"+shape(d,1)+"' transform='translate("+(d.x+Math.sin(t*.8+d.r)*20).toFixed(0)+" "+(d.y+Math.cos(t*.6+d.r)*24).toFixed(0)+") rotate("+(d.r*60+t*30).toFixed(0)+")' stroke='"+d.c+"' stroke-width='8' fill='none' stroke-linecap='round' stroke-linejoin='round' opacity='.85'/>").join('')}
 // iris in
 const ir=E(t/0.42)*1500;$('tn-iris').style.clipPath=t<0.45?'polygon(evenodd,0 0,100% 0,100% 100%,0 100%,0 0,'+[...Array(25)].map((_,i)=>{const a=-i/24*Math.PI*2;return (540+Math.cos(a)*ir).toFixed(0)+'px '+(900+Math.sin(a)*ir).toFixed(0)+'px'}).join(',')+')':'circle(0)';
 // kicker sticker slaps in
 {const k=cl((t-0.15)/0.35);kick.style.transform='translateX(-50%) rotate('+(-6+Math.sin(t*2)*1.5)+'deg) scale('+(k?(0.2+0.8*EL(k)):0)+')'}
 // big letters bounce in one by one, then wobble
 letters.forEach((s,i)=>{const a=t-0.3-i*0.05,k=cl(a/0.45);const sy=k<1?(0.3+0.7*BK(k))*(1+0.25*Math.sin(k*Math.PI)):1+0.03*Math.sin(t*6+i);
  const sx=k<1?(1.3-0.3*BK(k)):1-0.02*Math.sin(t*6+i);s.style.opacity=a>0?1:0;
  s.style.transform='translateY('+((1-E(k))*-260+Math.sin(t*3.2+i*.7)*8)+'px) scale('+sx.toFixed(3)+','+sy.toFixed(3)+') rotate('+(Math.sin(t*2.4+i*1.3)*4)+'deg)'});
 {const k=cl((t-0.2)/0.5);burst.style.top=(parseFloat(big.style.top)+big.offsetHeight/2-500)+'px';
  burst.style.transform='scale('+(0.1+0.9*BK(k))*(1+0.04*Math.sin(t*5))+') rotate('+(t*22)+'deg)'}
 {const k=cl((t-0.7)/0.4);small.style.top=(parseFloat(big.style.top)+big.offsetHeight+60)+'px';
  small.style.opacity=k;small.style.transform='translateY('+((1-BK(k))*80)+'px) rotate('+(1.5*Math.sin(t*1.8))+'deg)'}
 // captions in a comic bubble
 let cur=-1;for(let i=0;i<wt.length;i++)if(t>=wt[i])cur=i;
 if(cur<0||!chunks.length||t>capEnd||!M.voz&&!vd){cap.innerHTML=''}else{const ch=chunks.find(c=>c.includes(cur))||chunks[chunks.length-1];
  cap.innerHTML="<div class='bub'>"+ch.filter(i=>i<=cur).map(i=>"<span class='"+(i===cur?'on':'')+"'>"+words[i].replace(/&/g,'&amp;').replace(/</g,'&lt;')+"</span>").join('')+"</div>";
  const a=t-wt[ch[0]],b=cap.firstChild;b.style.transform='scale('+(1+0.18*Math.exp(-a*10)*Math.cos(a*28))+') rotate('+(-1.5+Math.sin(t*2)*1)+'deg)'}
 // Pibe: hop in, bob, blink, look, talk
 const ent=cl(t/0.5),hop=t<0.5?(1-BK(ent))*600:0,bob=Math.abs(Math.sin(t*3.4))*-18,land=Math.exp(-Math.max(0,t-0.45)*9)*Math.sin(Math.max(0,t-0.45)*30);
 const talkI=cur>=0&&t<we[cur]&&M.voz!==false?1:0;
 const syl=talkI?Math.abs(Math.sin((t-wt[cur])*Math.PI*7.5)):0;
 pibe.style.transform='translateY('+(hop+bob)+'px) scale('+(1+0.08*land)+','+(1-0.1*land)+') rotate('+(Math.sin(t*1.7)*4+talkI*Math.sin(t*9)*1.5)+'deg)';
 P('sh').setAttribute('rx',150-bob*-1.5);
 const blink=((t+SC[0]*0.7)%2.9)<0.12?1:0;
 ['eL','eR'].forEach(c=>P(c).setAttribute('ry',blink?5:48));['pL','pR','hL','hR'].forEach(c=>P(c).style.opacity=blink?0:1);
 const lx=-14+Math.sin(t*0.9)*6,ly=isNum?-14:-4;P('pL').setAttribute('cx',-52+lx*0.9+12);P('pR').setAttribute('cx',52+lx*0.9+12);
 P('pL').setAttribute('cy',-28+ly);P('pR').setAttribute('cy',-28+ly);P('hL').setAttribute('cx',-46+lx*0.9+12);P('hR').setAttribute('cx',58+lx*0.9+12);
 const br=isQ?-22:(isNum?-10:0)+Math.sin(t*2.3)*3+talkI*syl*-6;
 P('brL').setAttribute('transform','translate(0 '+br+') rotate('+(isQ?-12:0)+' -55 -100)');P('brR').setAttribute('transform','translate(0 '+br+') rotate('+(isQ?12:0)+' 55 -100)');
 const mo=talkI?6+syl*46:(isEnd||isNum?4:2),mw=talkI?48-syl*8:(isQ?22:46);
 P('mouth').setAttribute('d',isQ&&!talkI?'M-22 60 Q0 50 22 60 Q0 '+(80)+' -22 60Z':'M'+(-mw)+' 55 Q0 '+(55+mo*0.15)+' '+mw+' 55 Q'+(mw*0.6)+' '+(62+mo*1.6)+' 0 '+(62+mo*1.6)+' Q'+(-mw*0.6)+' '+(62+mo*1.6)+' '+(-mw)+' 55Z');
 const wave=isEnd?Math.sin(t*12)*25:(isNum?-30:Math.sin(t*2)*8);
 P('armR').setAttribute('d','M150 20 Q215 '+(-10+wave)+' 230 '+(-80+wave*1.4));P('gR').setAttribute('cy',-85+wave*1.4);
 const al=Math.sin(t*2.6)*10;P('armL').setAttribute('d','M-150 20 Q-215 '+(60+al)+' -205 '+(130+al));P('gL').setAttribute('cy',135+al);
 // confetti
 cfs.forEach(c=>{const a=t-c.dl;if(a<0){c.d.style.opacity=0;return}c.d.style.opacity=1;
  const x=c.x+c.vx*a,y=c.y+c.vy*a+1400*a*a;c.d.style.transform='translate('+x+'px,'+y+'px) rotate('+(c.r+c.vr*a)+'deg) scaleX('+Math.cos(a*9+c.r)+')'});
 {const o=root.querySelector('.tn-ono');if(o){const k=cl((t-0.9)/0.3);o.style.transform='rotate(-12deg) scale('+(k?0.2+0.8*BK(k):0)+')';o.style.display=t>2.4?'none':'block'}}
 // logo bounce on the beat
 $('tn-logo').style.transform='rotate(-8deg) scale('+(1+0.06*Math.abs(Math.sin(t*Math.PI*2.1)))+')';
};
})();
</script>"""
