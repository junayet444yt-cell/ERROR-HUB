/* ===================== PLUS layer: share-to-app, smart quality, player gestures, activity, sleep timer ===================== */
(function(){
'use strict';
const g=id=>document.getElementById(id);
const E=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e};
const ST=(k,d)=>store.get(k,d),SS=(k,v)=>store.set(k,v);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

/* ---------- 1. clean tracking junk out of links ---------- */
function cleanTrack(u){
  try{
    const p=new URL(u),h=p.hostname.toLowerCase();
    const drop=[];p.searchParams.forEach((v,k)=>{
      if(/^(utm_\w+|fbclid|gclid|igshid|igsh|si|feature|pp|mibextid|rdid|share_url|fs|sfnsn)$/i.test(k))drop.push(k);
      else if(/(^|\.)(x|twitter)\.com$/.test(h)&&/^(s|t|ref_src|ref_url)$/i.test(k))drop.push(k);
    });
    drop.forEach(k=>p.searchParams.delete(k));
    return p.toString();
  }catch(e){return u}
}
/* ---------- 2. share to the app (Android share sheet, installed web app, ?url= links) ---------- */
function nxShare(text){
  const m=String(text||'').match(/https?:\/\/[^\s<>"']+/i);
  const raw=m?m[0].replace(/[)\].,;!?]+$/,''):cleanUrl(String(text||''));
  if(!/^https?:\/\//i.test(raw))return false;
  const u=cleanTrack(raw);
  const bt=document.querySelector('.nx-modes [data-m=single]');if(bt)bt.click();
  setUrl(u);
  if(ST('plusAuto','1')==='1')setTimeout(()=>run(),250);
  return true;
}
window.nxShare=nxShare;
(function fromQuery(){
  const q=new URLSearchParams(location.search),t=q.get('url')||q.get('text')||q.get('u')||q.get('title');
  if(!t)return;
  history.replaceState(null,'',location.pathname);
  setTimeout(()=>nxShare(t),700);
})();

/* ---------- 3. smart quality: follows the network ---------- */
function smartApply(){
  if(ST('plusSmart','0')!=='1')return;
  const c=navigator.connection;if(!c)return;
  let q='1080';
  if(c.saveData||/^(slow-2g|2g)$/.test(c.effectiveType))q='360';
  else if(c.effectiveType==='3g')q='480';
  else if(c.effectiveType==='4g'&&c.downlink&&c.downlink<3)q='720';
  quality=q;try{drawChips()}catch(e){}
}
if(navigator.connection)navigator.connection.addEventListener('change',smartApply);
smartApply();

/* ---------- 4. player gestures: brightness (left), volume (right), seek (horizontal), hold = 2x ---------- */
const player=g('player'),hud=E('div','pl-hud');player.appendChild(hud);
let hudT=0;const say=t=>{hud.textContent=t;hud.classList.add('on');clearTimeout(hudT);hudT=setTimeout(()=>hud.classList.remove('on'),700)};
let bright=1;
const G={on:false,x:0,y:0,t:0,axis:'',zone:'',v0:0,time0:0,hold:0,held:false,moved:false,rate:1,seek:0};
const skip=e=>e.target.closest&&e.target.closest('.pctl,.pbig,button,input');
player.addEventListener('pointerdown',e=>{
  if(skip(e)||e.pointerType==='mouse'&&e.button!==0)return;
  const r=player.getBoundingClientRect();
  Object.assign(G,{on:true,x:e.clientX,y:e.clientY,t:Date.now(),axis:'',moved:false,held:false,seek:0,time0:vid.currentTime,
    zone:(e.clientX-r.left)<r.width/3?'L':(e.clientX-r.left)>r.width*2/3?'R':'C'});
  G.v0=G.zone==='L'?bright:vid.volume;G.rate=vid.playbackRate;
  clearTimeout(G.hold);G.hold=setTimeout(()=>{if(G.on&&!G.moved&&!vid.paused){G.held=true;vid.playbackRate=2;say('2x SPEED')}},450);
});
player.addEventListener('pointermove',e=>{
  if(!G.on)return;const dx=e.clientX-G.x,dy=e.clientY-G.y;
  if(!G.axis){if(Math.abs(dx)<12&&Math.abs(dy)<12)return;G.axis=Math.abs(dx)>Math.abs(dy)?'x':'y';G.moved=true;clearTimeout(G.hold)}
  const r=player.getBoundingClientRect();
  if(G.axis==='y'&&G.zone!=='C'){
    const d=-dy/(r.height*.8);
    if(G.zone==='L'){bright=Math.max(.3,Math.min(1.6,G.v0+d));vid.style.filter='brightness('+bright.toFixed(2)+')';say('☀ '+Math.round(bright*100)+'%')}
    else{vid.volume=Math.max(0,Math.min(1,G.v0+d));vid.muted=false;say('🔊 '+Math.round(vid.volume*100)+'%')}
  }else if(G.axis==='x'){
    const dur=vid.duration||0;G.seek=Math.round(dx/r.width*Math.min(120,dur||120));
    const t=Math.max(0,Math.min(dur||1e9,G.time0+G.seek));say((G.seek>=0?'▶▶ +':'◀◀ ')+G.seek+'s · '+Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0'));
  }
});
const endG=()=>{
  if(!G.on)return;G.on=false;clearTimeout(G.hold);
  if(G.held){vid.playbackRate=G.rate;hud.classList.remove('on')}
  else if(G.axis==='x'&&G.seek)vid.currentTime=Math.max(0,Math.min(vid.duration||1e9,G.time0+G.seek));
  if(G.moved||G.held){G.stamp=Date.now();if(navigator.vibrate&&ST('nxHap','1')==='1')try{navigator.vibrate(15)}catch(e){}}
};
['pointerup','pointercancel'].forEach(ev=>player.addEventListener(ev,endG));
player.addEventListener('click',e=>{if(G.stamp&&Date.now()-G.stamp<350){e.stopPropagation();e.preventDefault();G.stamp=0}},true);
const _show=window.showRes;
window.showRes=function(d){bright=1;vid.style.filter='';_show(d);logAct()};

/* ---------- 5. activity dashboard (System pane) ---------- */
function actLoad(){try{return JSON.parse(ST('plusAct','{"d":{},"s":{}}'))}catch(e){return {d:{},s:{}}}}
function logAct(){
  if(ST('nxPriv','0')==='1')return;
  let host='';try{host=new URL(cleanUrl(url.value)).hostname.replace(/^www\./,'')}catch(e){}
  if(!host)return;
  const a=actLoad(),day=new Date().toISOString().slice(0,10);
  a.d[day]=(a.d[day]||0)+1;a.s[host]=(a.s[host]||0)+1;
  const days=Object.keys(a.d).sort().slice(-60);const nd={};days.forEach(k=>nd[k]=a.d[k]);a.d=nd;
  const top=Object.entries(a.s).sort((x,y)=>y[1]-x[1]).slice(0,30);a.s=Object.fromEntries(top);
  SS('plusAct',JSON.stringify(a));
}
const hudPane=g('nxHud'),act=E('div','nx-stat wide pl-act');
act.innerHTML='<small>ACTIVITY · LAST 14 DAYS</small><b id="plN">0</b><span id="plS">videos fetched</span><canvas id="plC" height="96"></canvas><div class="pl-top" id="plT"></div>';
if(hudPane){const gr=hudPane.querySelector('.nx-grid');gr&&gr.appendChild(act)}
function drawAct(){
  const a=actLoad(),cv=g('plC');if(!cv||!cv.clientWidth)return;
  const days=[];for(let i=13;i>=0;i--){const d=new Date(Date.now()-i*864e5).toISOString().slice(0,10);days.push([d,a.d[d]||0])}
  const tot=days.reduce((s,x)=>s+x[1],0);g('plN').textContent=tot;
  g('plS').textContent=ST('nxPriv','0')==='1'?'private mode is on: nothing is counted':'videos fetched in 14 days';
  const dpr=Math.min(devicePixelRatio||1,2),w=cv.clientWidth,h=cv.clientHeight;cv.width=w*dpr;cv.height=h*dpr;
  const c=cv.getContext('2d');c.scale(dpr,dpr);c.clearRect(0,0,w,h);
  const mx=Math.max(...days.map(x=>x[1]),1),bw=w/days.length,col1=getComputedStyle(document.documentElement).getPropertyValue('--n1').trim()||'#7c3aed',col2=getComputedStyle(document.documentElement).getPropertyValue('--n2').trim()||'#22d3ee';
  days.forEach(([d,v],i)=>{const bh=Math.max(2,v/mx*(h-18)),x=i*bw+3,gr=c.createLinearGradient(0,h,0,h-bh);gr.addColorStop(0,col1);gr.addColorStop(1,col2);
    c.fillStyle=v?gr:'rgba(255,255,255,.08)';c.beginPath();c.roundRect?c.roundRect(x,h-14-bh,bw-6,bh,3):c.rect(x,h-14-bh,bw-6,bh);c.fill();
    c.fillStyle='#7e77a6';c.font='9px sans-serif';c.textAlign='center';c.fillText(d.slice(8),x+(bw-6)/2,h-3)});
  const top=Object.entries(a.s).sort((x,y)=>y[1]-x[1]).slice(0,5),m=top.length?top[0][1]:1;
  g('plT').innerHTML=top.map(([n,v])=>'<div><span class="n">'+esc(n)+'</span><span class="b"><i style="width:'+Math.round(v/m*100)+'%"></i></span><em>'+v+'</em></div>').join('');
}
new MutationObserver(()=>{if(document.body.classList.contains('nx-m-hud'))setTimeout(drawAct,60)}).observe(document.body,{attributes:true,attributeFilter:['class']});

/* ---------- 6. sleep timer ---------- */
const sl=E('div','nx-range pl-sleep');
sl.innerHTML='<span>SLEEP TIMER</span><span class="sp"></span><button type="button" data-m="0" class="on">OFF</button><button type="button" data-m="15">15m</button><button type="button" data-m="30">30m</button><button type="button" data-m="60">60m</button>';
const rg=g('nxRg');if(rg)rg.after(sl);
let slT=0;
sl.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;const m=+b.dataset.m;
  sl.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));clearTimeout(slT);
  if(m)slT=setTimeout(()=>{vid.pause();sl.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x.dataset.m==='0'));say('😴 SLEEP TIMER')},m*60000);
});

/* ---------- settings ---------- */
const box=E('div');
box.innerHTML='<p class="cap" style="margin-top:20px">Plus</p>'+
 '<div class="row"><span>Fetch at once when a link is shared to the app</span><input id="plA" type="checkbox"></div>'+
 '<div class="row"><span>Smart quality (follows your network)</span><input id="plQ" type="checkbox"></div>'+
 '<p class="hint" style="margin-top:8px">Player: swipe up/down on the left = brightness, on the right = volume, swipe sideways = seek, hold = 2x speed, double-tap = 10 s.</p>';
const pn=document.querySelector('#panel .in');if(pn)pn.appendChild(box);
const bind=(id,key,def,fn)=>{const c=g(id);c.checked=ST(key,def)==='1';c.onchange=()=>{SS(key,c.checked?'1':'0');if(fn)fn()}};
bind('plA','plusAuto','1');bind('plQ','plusSmart','0',smartApply);

/* ---------- command palette entries are not extended here; the palette lists the quality commands already ---------- */
})();
