/* ===================== STUDIO layer: futuristic download, video editor + enhance, full info ===================== */
(function(){
'use strict';
const N=window.NX;if(!N)return;
const {g,E,esc,bytes,ft,toast,done,fail,safeName,saveBlob,nativeSave,addOut,svg}=N;
const html=document.documentElement;
const cssv=n=>getComputedStyle(html).getPropertyValue(n).trim()||'#22d3ee';
const lock=on=>html.classList.toggle('fx-lock',on);
const fmtT=s=>{s=Math.max(0,s||0);const m=Math.floor(s/60),x=s-m*60;return m+':'+(x<10?'0':'')+x.toFixed(1)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));

/* =====================================================================
   1) FUTURISTIC DOWNLOAD SCREEN  (about 10 seconds, then the file is saved)
   ===================================================================== */
const DUR=10000;
const STAGES=['LINK','PACK','VERIFY','SAVE'];
const STAGE_TXT=['SECURE LINK','PACKING DATA','VERIFYING','SAVING FILE'];
let fxBusy=false;
async function fxDownload(d){
  if(fxBusy||!d)return;fxBusy=true;
  const name=safeName(d.title)+'.'+(d.ext||'mp4'),size=d.size||0;
  const ov=E('div');ov.id='fxDl';
  ov.innerHTML='<canvas id="fxCv"></canvas><div class="fx-scan"></div><div class="fx-wrap">'+
   '<div class="fx-tag">ERROR HUB · SECURE TRANSFER</div>'+
   '<div class="fx-core"><svg class="fx-svg" viewBox="0 0 220 220" aria-hidden="true"><circle class="r0" cx="110" cy="110" r="106"/><circle class="r1" cx="110" cy="110" r="96"/><circle class="r2" cx="110" cy="110" r="82"/><circle class="trk" cx="110" cy="110" r="68"/><circle class="arc" id="fxArc" cx="110" cy="110" r="68" pathLength="100"/></svg>'+
   '<div class="fx-mid"><b id="fxPct">0</b><i>%</i><small id="fxStage">INITIALIZING</small></div>'+
   '<div class="fx-ok"><svg viewBox="0 0 52 52"><path d="M13 27l9 9 17-19"/></svg></div></div>'+
   '<h3 id="fxName"></h3><p class="fx-sub" id="fxSub">PREPARING</p>'+
   '<div class="fx-stats"><div><small>SPEED</small><b id="fxSp">--</b></div><div><small>DATA</small><b id="fxGot">--</b></div><div><small>TIME LEFT</small><b id="fxEt">10s</b></div></div>'+
   '<div class="fx-steps">'+STAGES.map(s=>'<span>'+s+'</span>').join('')+'</div>'+
   '<button class="fx-x" id="fxX" type="button">CANCEL</button></div>';
  document.body.appendChild(ov);lock(true);
  const $=id=>ov.querySelector('#'+id);
  $('fxName').textContent=name;
  const steps=[...ov.querySelectorAll('.fx-steps span')];
  /* ----- background: falling data + radial burst ----- */
  const cv=$('fxCv'),cx=cv.getContext('2d');let W=0,H=0,dpr=Math.min(devicePixelRatio||1,2);
  const fit=()=>{W=cv.clientWidth;H=cv.clientHeight;cv.width=W*dpr;cv.height=H*dpr;cx.setTransform(dpr,0,0,dpr,0,0)};fit();addEventListener('resize',fit);
  const cols=Math.ceil(W/18),drops=Array.from({length:cols},()=>({y:Math.random()*-H,v:1.2+Math.random()*2.6,c:Math.random()}));
  const GL='01ABCDEF▮▯<>/\\{}';let burst=[];
  let t0=performance.now(),cancelled=false,finished=false,pShow=0,realDone=false,realRes=null,got=0,spEma=0,lastT=t0,lastP=0;
  const accent=()=>cssv('--n2'),acc2=()=>cssv('--n1');
  function paintBg(now){
    cx.fillStyle='rgba(4,3,14,.22)';cx.fillRect(0,0,W,H);
    cx.font='12px monospace';
    const a=accent(),b=acc2();
    drops.forEach((c,i)=>{
      const x=i*18+4;cx.fillStyle=c.c>.5?a:b;cx.globalAlpha=.34+.5*Math.min(1,pShow);
      cx.fillText(GL[(Math.random()*GL.length)|0],x,c.y);
      c.y+=c.v*(1+pShow*1.4);if(c.y>H+20){c.y=Math.random()*-120;c.v=1.2+Math.random()*2.6}
    });cx.globalAlpha=1;
    if(burst.length){burst.forEach(p=>{p.x+=p.vx;p.y+=p.vy;p.vx*=.985;p.vy*=.985;p.a-=.012;cx.globalAlpha=Math.max(0,p.a);cx.fillStyle=p.c;cx.beginPath();cx.arc(p.x,p.y,p.r,0,6.3);cx.fill()});
      cx.globalAlpha=1;burst=burst.filter(p=>p.a>0)}
  }
  function doBurst(){const r=$('fxArc').ownerSVGElement.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,cl=['#34d399',accent(),'#fff',acc2()];
    for(let i=0;i<90;i++){const an=Math.random()*6.283,sp=2+Math.random()*7;burst.push({x,y,vx:Math.cos(an)*sp,vy:Math.sin(an)*sp,r:1+Math.random()*2.6,a:1,c:cl[i%4]})}}
  /* ----- the real transfer runs in the background (parallel parts) ----- */
  let ctl=null;
  const real=(async()=>{
    try{const r=await N.turbo(d,{hold:true,onProg:o=>{got=o.got},bind:c=>{ctl=c}});realRes=r}catch(e){realRes={native:true}}
    realDone=true;
  })();
  /* ----- main loop ----- */
  let raf=0;
  function tick(now){
    if(cancelled)return;
    const el=now-t0,tp=Math.min(1,el/DUR),eased=.5-.5*Math.cos(Math.PI*tp);
    let target=eased;if(tp>=1&&!realDone)target=Math.min(.992,pShow+.0004);   // wait for the real transfer to really finish
    pShow=Math.max(pShow,Math.min(1,target));
    if(tp>=1&&realDone)pShow=1;
    const pct=Math.floor(pShow*100);
    $('fxPct').textContent=pct;$('fxArc').style.strokeDasharray=(pShow*100)+' 100';
    const si=pShow>=.85?3:pShow>=.55?2:pShow>=.25?1:0;
    $('fxStage').textContent=tp>=1&&!realDone?'FINALIZING…':STAGE_TXT[si];
    steps.forEach((s,i)=>{s.className=i<si?'dn':i===si?'on':''});
    $('fxSub').textContent=tp>=1&&!realDone?'WAITING FOR LAST DATA BLOCKS':'STREAM '+(si+1)+' / 4 · ENCRYPTED';
    const shown=size?size*pShow:0,dt=(now-lastT)/1000;
    if(dt>.25){const inst=Math.max(0,(shown-lastP)/dt);spEma=spEma?spEma*.7+inst*.3:inst;lastT=now;lastP=shown}
    $('fxSp').textContent=size?(spEma/1048576).toFixed(1)+' MB/s':'--';
    $('fxGot').textContent=size?bytes(shown)+' / '+bytes(size):'--';
    $('fxEt').textContent=tp>=1?(realDone?'0s':'…'):Math.max(1,Math.ceil((DUR-el)/1000))+'s';
    paintBg(now);
    if(pShow>=1&&realDone){finish();return}
    raf=requestAnimationFrame(tick);
  }
  async function finish(){
    if(finished)return;finished=true;
    $('fxPct').textContent=100;$('fxArc').style.strokeDasharray='100 100';steps.forEach(s=>s.className='dn');
    try{
      const r=realRes||{};
      if(r.blob)saveBlob(r.blob,r.name||name);else nativeSave(d);
    }catch(e){try{nativeSave(d)}catch(_){}}
    ov.classList.add('ok');doBurst();done('Saved: '+name);
    $('fxSub').textContent='DOWNLOAD COMPLETE';$('fxStage').textContent='';$('fxEt').textContent='0s';$('fxSp').textContent='OK';
    $('fxX').textContent='DONE';
    const fall=()=>{if(!ov.isConnected)return;paintBg(performance.now());requestAnimationFrame(fall)};fall();
    setTimeout(close,3600);
  }
  function close(){if(!ov.isConnected)return;removeEventListener('resize',fit);ov.classList.add('out');setTimeout(()=>{ov.remove();lock(false);fxBusy=false},420)}
  $('fxX').onclick=()=>{
    if(finished){close();return}
    cancelled=true;cancelAnimationFrame(raf);if(ctl)ctl.cancel();toast('Download cancelled');close();
  };
  raf=requestAnimationFrame(tick);
}

/* =====================================================================
   2) VIDEO STUDIO: trim, speed, rotate, colour, sound, enhance  (real ffmpeg)
   ===================================================================== */
let edOpen=false;
function openEditor(mode){
  const cur=N.cur;if(!cur||edOpen)return;
  if(cur.audio)return toast('The editor works on videos, not audio files','bad');
  edOpen=true;lock(true);
  const S={start:0,end:cur.duration||0,speed:1,rotate:0,fh:false,fv:false,bright:0,contrast:1,sat:1,vol:1,mute:false,fin:0,fout:0,enh:mode==='enhance'?2:0,res:0};
  let dur=cur.duration||0,tab=mode==='enhance'?'enh':'trim',job=null,pollT=0,thumbsOn=true;
  const m=E('div','fxm');
  m.innerHTML='<div class="fxm-top"><h3>VIDEO STUDIO</h3><button class="fxm-x" id="edX" type="button" aria-label="Close">✕</button></div>'+
   '<div class="fxm-body" id="edBody">'+
    '<div class="ed-stage" id="edSt"><video id="edV" playsinline preload="auto"></video>'+
     '<button class="ed-play" id="edP" type="button" aria-label="Play">'+playIc()+'</button><span class="ed-badge" id="edB">PREVIEW</span></div>'+
    '<div class="ed-time"><span>NOW <b id="edNow">0:00.0</b></span><span>CUT LENGTH <b id="edLen">0:00.0</b></span></div>'+
    '<div class="ed-tl" id="edTl"><div class="ed-strip" id="edStrip"></div><div class="ed-dim" id="edDl"></div><div class="ed-dim" id="edDr"></div><div class="ed-sel" id="edSel"></div><div class="ed-h" id="edHa" role="slider" aria-label="Start"></div><div class="ed-h" id="edHb" role="slider" aria-label="End"></div><div class="ed-ph" id="edPh"></div></div>'+
    '<div class="ed-time" style="margin-top:12px"><span>START <b id="edS">0:00.0</b></span><span>END <b id="edE">0:00.0</b></span></div>'+
    '<div class="ed-tabs" id="edTabs"></div>'+
    '<div class="ed-pane" data-p="trim"></div><div class="ed-pane" data-p="look"></div><div class="ed-pane" data-p="snd"></div><div class="ed-pane" data-p="enh"></div>'+
    '<div class="ed-sum" id="edSum"></div>'+
   '</div>'+
   '<div class="fxm-foot"><button class="fb" id="edRs" type="button">RESET</button><button class="fb pri" id="edGo" type="button">EXPORT VIDEO</button></div>'+
   '<div class="ed-run" id="edRun"></div>';
  document.body.appendChild(m);
  const $=id=>m.querySelector('#'+id),ev=$('edV');
  ev.src='/media/'+cur.id;
  const track=$('edTl');
  function playIc(p){return p?'<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>':'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.2v13.6a1 1 0 0 0 1.5.86l11-6.8a1 1 0 0 0 0-1.72l-11-6.8A1 1 0 0 0 8 5.2z"/></svg>'}
  /* ---- tabs and controls ---- */
  const TABS=[['trim','CUT'],['look','LOOK'],['snd','SOUND'],['enh','ENHANCE']];
  TABS.forEach(([k,l])=>{const b=E('button',null,l);b.type='button';b.dataset.k=k;b.onclick=()=>setTab(k);$('edTabs').appendChild(b)});
  function setTab(k){tab=k;$('edTabs').querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.k===k));m.querySelectorAll('.ed-pane').forEach(p=>p.classList.toggle('on',p.dataset.p===k))}
  const pane=k=>m.querySelector('.ed-pane[data-p='+k+']');
  function slider(p,label,key,min,max,step,fmt){
    const w=E('div','ed-ctl');w.innerHTML='<label><span>'+label+'</span><b></b></label><input type="range" min="'+min+'" max="'+max+'" step="'+step+'">';
    const inp=w.querySelector('input'),out=w.querySelector('b');inp.value=S[key];
    const draw=()=>{out.textContent=fmt(+inp.value)};draw();
    inp.oninput=()=>{S[key]=+inp.value;draw();apply()};inp.sync=()=>{inp.value=S[key];draw()};
    pane(p).appendChild(w);sync.push(inp.sync);return inp;
  }
  function chips(p,label,key,opts,fmt){
    const w=E('div','ed-ctl');w.innerHTML='<label><span>'+label+'</span></label><div class="ed-chips"></div>';const box=w.querySelector('.ed-chips');
    const draw=()=>box.querySelectorAll('button').forEach((b,i)=>b.classList.toggle('on',opts[i]===S[key]));
    opts.forEach((o,i)=>{const b=E('button',null,fmt?fmt(o):String(o));b.type='button';b.onclick=()=>{S[key]=o;draw();apply()};box.appendChild(b)});
    draw();pane(p).appendChild(w);sync.push(draw);
  }
  const sync=[];
  /* CUT tab */
  const tp=pane('trim');
  tp.innerHTML='<div class="ed-trimrow"><button class="fb sm" id="edSi" type="button">SET START = NOW</button><button class="fb sm" id="edSo" type="button">SET END = NOW</button></div>'+
   '<div class="ed-trimrow"><button class="fb sm" data-n="a-" type="button">START −0.1s</button><button class="fb sm" data-n="a+" type="button">START +0.1s</button><button class="fb sm" data-n="b-" type="button">END −0.1s</button><button class="fb sm" data-n="b+" type="button">END +0.1s</button></div>'+
   '<p class="ed-note">Drag the two bright handles on the timeline to choose the part you keep. Tap the timeline to jump. The preview plays only the part you keep.</p>';
  chips('trim','Speed','speed',[.5,.75,1,1.25,1.5,2,3],v=>v+'x');
  /* LOOK tab */
  slider('look','Brightness','bright',-.4,.4,.01,v=>(v>0?'+':'')+Math.round(v*100));
  slider('look','Contrast','contrast',.5,1.8,.01,v=>Math.round(v*100)+'%');
  slider('look','Colour','sat',0,2.5,.01,v=>Math.round(v*100)+'%');
  const lk=pane('look');
  const rb=E('div','ed-ctl');rb.innerHTML='<label><span>Rotate and flip</span></label><div class="ed-chips"><button type="button" data-r="L">⟲ 90°</button><button type="button" data-r="R">⟳ 90°</button><button type="button" data-r="H">FLIP ↔</button><button type="button" data-r="V">FLIP ↕</button></div>';
  lk.appendChild(rb);
  rb.querySelectorAll('button').forEach(b=>b.onclick=()=>{const r=b.dataset.r;if(r==='L')S.rotate=(S.rotate+270)%360;else if(r==='R')S.rotate=(S.rotate+90)%360;else if(r==='H')S.fh=!S.fh;else S.fv=!S.fv;apply()});
  /* SOUND tab */
  slider('snd','Volume','vol',0,3,.05,v=>Math.round(v*100)+'%');
  slider('snd','Fade in','fin',0,5,.5,v=>v?v+'s':'off');
  slider('snd','Fade out','fout',0,5,.5,v=>v?v+'s':'off');
  const mt=E('div','ed-ctl');mt.innerHTML='<label><span>Remove all sound</span></label><div class="ed-chips"><button type="button" data-m="0">KEEP SOUND</button><button type="button" data-m="1">MUTE</button></div>';pane('snd').appendChild(mt);
  const mtDraw=()=>mt.querySelectorAll('button').forEach(b=>b.classList.toggle('on',(b.dataset.m==='1')===S.mute));
  mt.querySelectorAll('button').forEach(b=>b.onclick=()=>{S.mute=b.dataset.m==='1';mtDraw();apply()});mtDraw();sync.push(mtDraw);
  const sn=pane('snd');sn.insertAdjacentHTML('beforeend','<p class="ed-note">Fade in / out also fades the picture from and to black.</p>');
  /* ENHANCE tab */
  const ep=pane('enh');
  const el=E('div','ed-ctl');el.innerHTML='<label><span>Enhance strength</span></label><div class="ed-chips"></div>';ep.appendChild(el);
  const ELV=[[0,'OFF'],[1,'SOFT'],[2,'NORMAL'],[3,'STRONG']];
  const eDraw=()=>el.querySelectorAll('button').forEach((b,i)=>b.classList.toggle('on',ELV[i][0]===S.enh));
  ELV.forEach(([v,l])=>{const b=E('button',null,l);b.type='button';b.onclick=()=>{S.enh=v;eDraw();apply()};el.querySelector('.ed-chips').appendChild(b)});eDraw();sync.push(eDraw);
  chips('enh','Output size (short side)','res',[0,720,1080,1440,2160],v=>v?v+'p':'AUTO');
  ep.insertAdjacentHTML('beforeend','<p class="ed-note">ENHANCE removes noise, sharpens edges, lifts colour and evens out the sound, and upscales low-quality videos to 1080p (AUTO). It makes the picture cleaner and bigger, it cannot invent detail that was never recorded. Strong needs more time on long videos.</p>');
  setTab(tab);

  /* ---- timeline ---- */
  const pc=t=>dur?Math.max(0,Math.min(100,t/dur*100)):0;
  function drawTl(){
    const a=pc(S.start),b=pc(S.end);
    $('edHa').style.left=a+'%';$('edHb').style.left=b+'%';
    $('edDl').style.cssText='left:0;width:'+a+'%';$('edDr').style.cssText='left:'+b+'%;right:0';
    $('edSel').style.cssText='left:'+a+'%;width:'+Math.max(0,b-a)+'%';
    $('edS').textContent=fmtT(S.start);$('edE').textContent=fmtT(S.end);$('edLen').textContent=fmtT((S.end-S.start)/S.speed);
    drawSum();
  }
  function drawPh(){const t=ev.currentTime||0;$('edPh').style.left=pc(t)+'%';$('edNow').textContent=fmtT(t)}
  function outInfo(){
    let w=ev.videoWidth||0,h=ev.videoHeight||0;if(S.rotate===90||S.rotate===270)[w,h]=[h,w];
    const short=Math.min(w,h);let tgt=S.res||(S.enh?(short&&short<1080?1080:0):0);
    return {w,h,short,tgt:tgt&&short&&tgt!==short?tgt:short};
  }
  function drawSum(){
    const o=outInfo(),len=(S.end-S.start)/S.speed,bits=[];
    bits.push('<b>'+fmtT(len)+'</b> long');if(o.tgt)bits.push('<b>'+o.tgt+'p</b>');
    if(S.speed!==1)bits.push('<b>'+S.speed+'x</b> speed');if(S.rotate)bits.push('rotated <b>'+S.rotate+'°</b>');
    if(S.enh)bits.push('enhance <b>'+ELV[S.enh][1].toLowerCase()+'</b>');if(S.mute)bits.push('<b>no sound</b>');
    $('edSum').innerHTML='Result: '+bits.join(' · ');
  }
  function drag(h,which){
    h.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();h.setPointerCapture(e.pointerId);ev.pause();
      const mv=ev2=>{const r=track.getBoundingClientRect(),t=Math.max(0,Math.min(1,(ev2.clientX-r.left)/r.width))*dur;
        if(which==='a'){S.start=Math.min(t,S.end-.3);ev.currentTime=S.start}else{S.end=Math.max(t,S.start+.3);ev.currentTime=Math.max(0,S.end-.05)}drawTl();drawPh()};
      const up=()=>{h.removeEventListener('pointermove',mv);h.removeEventListener('pointerup',up);h.removeEventListener('pointercancel',up)};
      h.addEventListener('pointermove',mv);h.addEventListener('pointerup',up);h.addEventListener('pointercancel',up)});
  }
  drag($('edHa'),'a');drag($('edHb'),'b');
  track.addEventListener('pointerdown',e=>{if(e.target.classList.contains('ed-h'))return;const r=track.getBoundingClientRect();ev.currentTime=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))*dur;drawPh()});
  tp.querySelector('#edSi').onclick=()=>{S.start=Math.min(ev.currentTime,S.end-.3);drawTl()};
  tp.querySelector('#edSo').onclick=()=>{S.end=Math.max(ev.currentTime,S.start+.3);drawTl()};
  tp.querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>{const k=b.dataset.n;
    if(k==='a-')S.start=Math.max(0,S.start-.1);if(k==='a+')S.start=Math.min(S.end-.3,S.start+.1);
    if(k==='b-')S.end=Math.max(S.start+.3,S.end-.1);if(k==='b+')S.end=Math.min(dur,S.end+.1);
    ev.currentTime=(k[0]==='a')?S.start:Math.max(0,S.end-.05);drawTl();drawPh()});

  /* ---- live preview ---- */
  function apply(){
    const boost=S.enh?[0,1.03,1.06,1.10][S.enh]:1,sb=S.enh?[0,1.05,1.12,1.2][S.enh]:1;
    ev.style.filter='brightness('+(1+S.bright*1.6)+') contrast('+(S.contrast*boost)+') saturate('+(S.sat*sb)+')';
    const st=$('edSt').getBoundingClientRect(),nw=ev.videoWidth||16,nh=ev.videoHeight||9;let k=1;
    if(S.rotate===90||S.rotate===270){const s0=Math.min(st.width/nw,st.height/nh),s1=Math.min(st.width/nh,st.height/nw);k=s1/s0}
    ev.style.transform='rotate('+S.rotate+'deg) scale('+(S.fh?-k:k)+','+(S.fv?-k:k)+')';
    ev.playbackRate=S.speed;ev.muted=S.mute;ev.volume=Math.min(1,S.vol);
    $('edB').textContent=(S.enh?'ENHANCED · ':'')+'PREVIEW';
    sync.forEach(f=>f());drawTl();
  }
  ev.addEventListener('loadedmetadata',()=>{dur=ev.duration||dur;if(!S.end||S.end>dur||mode)S.end=dur;apply();drawPh();thumbs()});
  ev.addEventListener('timeupdate',()=>{
    if(!ev.paused&&ev.currentTime>=S.end-.03){ev.currentTime=S.start}
    drawPh();
  });
  ev.addEventListener('play',()=>{if(ev.currentTime<S.start||ev.currentTime>=S.end-.05)ev.currentTime=S.start;$('edP').innerHTML=playIc(true);ev.playbackRate=S.speed});
  ev.addEventListener('pause',()=>{$('edP').innerHTML=playIc(false)});
  $('edP').onclick=()=>{ev.paused?ev.play().catch(()=>{}):ev.pause()};
  ev.addEventListener('click',()=>$('edP').click());
  if(ev.readyState>=1)ev.dispatchEvent(new Event('loadedmetadata'));
  addEventListener('resize',apply);

  /* ---- film-strip thumbnails (made in the page, no extra server work) ---- */
  async function thumbs(){
    const box=$('edStrip');if(box.childElementCount||!dur||!ev.videoWidth)return;
    try{
      const v=document.createElement('video');v.muted=true;v.playsInline=true;v.preload='auto';v.src='/media/'+cur.id;
      await new Promise((res,rej)=>{v.onloadeddata=res;v.onerror=rej;setTimeout(rej,8000)});
      const n=10,c=document.createElement('canvas'),ar=ev.videoWidth/ev.videoHeight;c.height=60;c.width=Math.round(60*ar);const x=c.getContext('2d');
      for(let i=0;i<n&&thumbsOn;i++){
        await new Promise(res=>{const f=()=>{v.removeEventListener('seeked',f);res()};v.addEventListener('seeked',f);v.currentTime=Math.min(dur-.1,(i+.5)/n*dur);setTimeout(f,1500)});
        x.drawImage(v,0,0,c.width,c.height);const im=new Image();im.src=c.toDataURL('image/jpeg',.6);box.appendChild(im);
      }
      v.removeAttribute('src');v.load();
    }catch(e){}
  }

  /* ---- reset / close ---- */
  function reset(){Object.assign(S,{start:0,end:dur,speed:1,rotate:0,fh:false,fv:false,bright:0,contrast:1,sat:1,vol:1,mute:false,fin:0,fout:0,enh:0,res:0});apply();toast('All edits reset')}
  $('edRs').onclick=reset;
  function close(){
    if(job&&job.state!=='done'){try{fetch('/api/job/'+job.id+'/cancel',{method:'POST',headers:N.authH()})}catch(e){}}
    clearTimeout(pollT);thumbsOn=false;ev.pause();ev.removeAttribute('src');ev.load();removeEventListener('resize',apply);
    m.remove();lock(false);edOpen=false;
  }
  $('edX').onclick=close;

  /* ---- export ---- */
  const changed=()=>S.start>.05||S.end<dur-.05||S.speed!==1||S.rotate||S.fh||S.fv||Math.abs(S.bright)>.001||Math.abs(S.contrast-1)>.001||Math.abs(S.sat-1)>.001||S.vol!==1||S.mute||S.fin||S.fout||S.enh||S.res;
  const run=$('edRun');
  function showRun(){run.className='ed-run on';run.innerHTML='<h4>PROCESSING</h4><div class="ed-ring" id="rRing"><b id="rPct">0%</b></div><p id="rTxt">Starting the engine…</p><button class="fb sm" id="rCa" type="button">CANCEL</button>';
    run.querySelector('#rCa').onclick=async()=>{if(job)try{await fetch('/api/job/'+job.id+'/cancel',{method:'POST',headers:N.authH()})}catch(e){}clearTimeout(pollT);job=null;run.className='ed-run';toast('Cancelled')}}
  function showDone(d){
    run.className='ed-run on';
    run.innerHTML='<h4>READY ✓</h4><video controls playsinline preload="metadata"></video><p>'+esc(d.title)+'<br>'+(d.height?d.height+'p · ':'')+bytes(d.size)+(d.duration?' · '+ft(d.duration):'')+'</p>'+
      '<div class="row2"><button class="fb pri sm" id="rDl" type="button" style="padding:0 20px">DOWNLOAD</button><button class="fb sm" id="rMore" type="button">KEEP EDITING</button><button class="fb sm" id="rCl" type="button">CLOSE</button></div>';
    run.querySelector('video').src='/media/'+d.id;
    run.querySelector('#rDl').onclick=()=>fxDownload(d);
    run.querySelector('#rMore').onclick=()=>{run.className='ed-run'};
    run.querySelector('#rCl').onclick=close;
  }
  async function poll(){
    if(!job)return;
    try{
      const r=await fetch('/api/job/'+job.id,{headers:N.authH(),cache:'no-store'});const j=await r.json();
      if(!r.ok)throw new Error(j.error||'Lost the job');
      const p=Math.floor(j.pct||0);const ring=run.querySelector('#rRing');if(ring){ring.style.setProperty('--p',p+'%');run.querySelector('#rPct').textContent=p+'%';
        run.querySelector('#rTxt').textContent=j.state==='queued'?'Waiting for a free slot…':(j.eta!=null?'About '+Math.max(1,j.eta)+'s left':'Rendering your video…')}
      if(j.state==='done'){job.state='done';addOut(j.result,'EDITED');done('Video ready');showDone(j.result);job=null;return}
      if(j.state==='error'||j.state==='cancel'){run.className='ed-run';toast(j.error||'Cancelled','bad');fail();job=null;return}
    }catch(e){run.className='ed-run';toast(e.message||'Connection lost','bad');fail();job=null;return}
    pollT=setTimeout(poll,700);
  }
  $('edGo').onclick=async()=>{
    if(!changed())return toast('Nothing to change yet. Cut, enhance or adjust something first.','bad');
    ev.pause();showRun();
    const body={id:cur.id,start:S.start,end:S.end,speed:S.speed,rotate:S.rotate,flip_h:S.fh,flip_v:S.fv,brightness:S.bright,contrast:S.contrast,saturation:S.sat,volume:S.vol,mute:S.mute,fade_in:S.fin,fade_out:S.fout,enhance:S.enh,res:S.res,only_enhance:mode==='enhance'&&!!S.enh};
    try{
      const r=await fetch('/api/edit',{method:'POST',headers:Object.assign({'Content-Type':'application/json'},N.authH()),body:JSON.stringify(body)});
      let d={};try{d=await r.json()}catch(e){throw new Error('Server error ('+r.status+')')}
      if(d.auth_required){run.className='ed-run';toast('Sign in first','bad');return}
      if(r.status===501||d.client){      // no ffmpeg on this device: only a plain cut can be made in the page
        run.className='ed-run';
        const onlyCut=!(S.speed!==1||S.rotate||S.fh||S.fv||S.bright||S.contrast!==1||S.sat!==1||S.vol!==1||S.mute||S.fin||S.fout||S.enh||S.res);
        if(onlyCut){close();return N.labTool('clip',{start:S.start,end:S.end})}
        return toast('This device has no ffmpeg, so only plain CUT works here.','bad');
      }
      if(!r.ok)throw new Error(d.error||'Could not start');
      job={id:d.job,state:'run'};poll();
    }catch(e){run.className='ed-run';toast(e.message||'Failed','bad');fail()}
  };
  apply();
}

/* =====================================================================
   3) FULL INFO
   ===================================================================== */
let infoOpen=false;
async function openInfo(){
  const cur=N.cur;if(!cur||infoOpen)return;infoOpen=true;lock(true);
  const m=E('div','fxm');
  m.innerHTML='<div class="fxm-top"><h3>FULL INFO</h3><button class="fxm-x" type="button" aria-label="Close">✕</button></div><div class="fxm-body"><div class="in-load">Reading every detail…</div></div><div class="fxm-foot"><button class="fb" id="inCp" type="button">COPY INFO</button><button class="fb" id="inJs" type="button">EXPORT JSON</button></div>';
  document.body.appendChild(m);
  const close=()=>{m.remove();lock(false);infoOpen=false};
  m.querySelector('.fxm-x').onclick=close;
  const body=m.querySelector('.fxm-body');
  let j={};
  try{const r=await fetch('/api/probe/'+cur.id,{headers:N.authH()});j=await r.json();if(!r.ok)throw new Error(j.error||'Info failed')}
  catch(e){j={error:e.message,meta:cur.meta||{},size:cur.size,duration:cur.duration,title:cur.title}}
  const mt=j.meta||cur.meta||{},v=j.video,a=j.audio;
  const br=n=>n?(n>=1e6?(n/1e6).toFixed(2)+' Mbps':Math.round(n/1000)+' kbps'):'-';
  const num=n=>n==null?'-':new Intl.NumberFormat(undefined,{notation:'compact',maximumFractionDigits:1}).format(n);
  const ratio=(w,h)=>{if(!w||!h)return '-';const gcd=(x,y)=>y?gcd(y,x%y):x,q=gcd(w,h);return (w/q)+':'+(h/q)};
  const title=j.title||cur.title;
  const size=j.size||cur.size,dur=j.duration||cur.duration;
  const rows={
   'SOURCE':[['Website',mt.site||'-'],['Uploader',mt.uploader||'-'],['Channel',mt.channel&&mt.channel!==mt.uploader?mt.channel:''],['Upload date',mt.date||'-'],['Views',mt.views!=null?num(mt.views)+' ('+mt.views.toLocaleString()+')':'-'],['Likes',num(mt.likes)],['Comments',num(mt.comments)],['Video ID',mt.id||'-']],
   'FILE':[['Name',safeName(title)+'.'+(cur.ext||j.container||'mp4')],['Format',(cur.ext||j.container||'-').toUpperCase()],['File size',bytes(size)+(size?' ('+size.toLocaleString()+' bytes)':'')],['Duration',dur?ft(dur):'-'],['Total bitrate',br(j.bitrate)]],
   'VIDEO':v?[['Resolution',(v.width||'?')+' × '+(v.height||'?')+(v.height?' ('+Math.min(v.width,v.height)+'p)':'')],['Aspect ratio',ratio(v.width,v.height)],['Frame rate',v.fps?v.fps+' fps':'-'],['Codec',((v.codec||'-')+(v.profile?' · '+v.profile:'')).toUpperCase()],['Video bitrate',br(v.bitrate)],['Pixel format',v.pix||'-']]:[['Video','none (audio only)']],
   'AUDIO':a?[['Codec',(a.codec||'-').toUpperCase()],['Channels',a.channels?(a.channels===1?'Mono':a.channels===2?'Stereo':a.channels+' ch'):'-'],['Sample rate',a.rate?(a.rate/1000)+' kHz':'-'],['Audio bitrate',br(a.bitrate)]]:[['Audio','no sound track']]
  };
  const sec=(t,r)=>'<div class="in-sec"><h5>'+t+'</h5>'+r.filter(x=>x[1]!=='').map(x=>'<div class="in-r"><i>'+esc(x[0])+'</i><em>'+esc(x[1])+'</em></div>').join('')+'</div>';
  let h='<div class="in-head"><div class="in-th" style="'+(cur.thumbnail?'background-image:url(\''+String(cur.thumbnail).replace(/['"\\]/g,'')+'\')':'')+'"></div><h4>'+esc(title)+'</h4></div>';
  h+=sec('SOURCE',rows.SOURCE);
  if(mt.page&&/^https?:\/\//.test(mt.page))h=h.replace(/(<div class="in-r"><i>Video ID)/,'<div class="in-r"><i>Page</i><em><a href="'+esc(mt.page)+'" target="_blank" rel="noopener noreferrer">open original</a></em></div>$1');
  h+=sec('FILE',rows.FILE)+sec('VIDEO',rows.VIDEO)+sec('AUDIO',rows.AUDIO);
  if(mt.description)h+='<div class="in-sec"><h5>DESCRIPTION</h5><div class="in-desc">'+esc(mt.description)+'</div></div>';
  const tags=(mt.tags||[]).concat(mt.categories||[]);
  if(tags.length)h+='<div class="in-sec"><h5>TAGS</h5><div class="in-tags">'+tags.map(t=>'<span>'+esc(t)+'</span>').join('')+'</div></div>';
  if(j.error)h+='<p class="ed-note">Technical details need ffprobe on the server ('+esc(j.error)+').</p>';
  body.innerHTML=h;
  const plain=()=>Object.entries(rows).map(([k,r])=>k+'\n'+r.filter(x=>x[1]!=='').map(x=>'  '+x[0]+': '+x[1]).join('\n')).join('\n\n')+(mt.description?'\n\nDESCRIPTION\n'+mt.description:'');
  m.querySelector('#inCp').onclick=()=>N.copy(title+'\n\n'+plain());
  m.querySelector('#inJs').onclick=()=>saveBlob(new Blob([JSON.stringify({title,file:{size,duration:dur,container:j.container,bitrate:j.bitrate},video:v,audio:a,source:mt},null,2)],{type:'application/json'}),safeName(title)+' - info.json');
}

N.dl=fxDownload;N.edit=openEditor;N.info=openInfo;
document.addEventListener('keydown',e=>{if(e.key==='Escape'){const x=document.querySelector('.fxm .fxm-x');if(x)x.click()}});
})();
