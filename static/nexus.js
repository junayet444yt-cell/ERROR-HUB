/* ===================== NEXUS layer ===================== */
(function(){
'use strict';
const g=id=>document.getElementById(id);
const E=(tag,cls,html)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(html!=null)e.innerHTML=html;return e};
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const bytes=n=>{n=+n||0;if(n>=1073741824)return (n/1073741824).toFixed(2)+' GB';if(n>=1048576)return (n/1048576).toFixed(1)+' MB';if(n>=1024)return Math.round(n/1024)+' KB';return n+' B'};
const ft=s=>{s=Math.max(0,Math.round(s||0));const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(x).padStart(2,'0')};
const safeName=t=>(String(t||'video').replace(/[\\/:*?"<>|\x00-\x1f]+/g,'').replace(/\s+/g,' ').trim().slice(0,80)||'video');
const ST=(k,d)=>store.get(k,d), SS=(k,v)=>store.set(k,v);
const isApp=!!window.AndroidBridge;
const hasLib=!!(window.AndroidBridge&&window.AndroidBridge.listDownloads);
let cur=null;                      // the video that is on screen
let quiet=false;                   // true while a lab output is previewed (not added to history)

/* ---------- toast, sound, haptics ---------- */
const toastBox=E('div');toastBox.id='nxToast';document.body.appendChild(toastBox);
function toast(text,kind,act,ms){
  const t=E('div','nx-t '+(kind||''));const s=E('span');s.textContent=text;t.appendChild(s);
  if(act){const b=E('button');b.type='button';b.textContent=act.label;b.onclick=()=>{t.remove();act.fn()};t.appendChild(b)}
  toastBox.appendChild(t);setTimeout(()=>t.remove(),ms||(act?9000:3800));
  while(toastBox.children.length>3)toastBox.firstChild.remove();
}
let ac2=null;
function beep(seq){
  if(ST('nxSnd','1')!=='1')return;
  try{ac2=ac2||new (window.AudioContext||window.webkitAudioContext)();const t0=ac2.currentTime;
    seq.forEach((f,i)=>{const o=ac2.createOscillator(),v=ac2.createGain();o.type='sine';o.frequency.value=f;v.gain.setValueAtTime(.0001,t0+i*.11);
      v.gain.exponentialRampToValueAtTime(.07,t0+i*.11+.02);v.gain.exponentialRampToValueAtTime(.0001,t0+i*.11+.16);o.connect(v);v.connect(ac2.destination);o.start(t0+i*.11);o.stop(t0+i*.11+.18)})}catch(e){}
}
const buzz=p=>{if(ST('nxHap','1')==='1'&&navigator.vibrate)try{navigator.vibrate(p)}catch(e){}};
const done=(msg)=>{beep([660,880,1175]);buzz([30,40,30]);
  if(ST('nxNote','0')==='1'&&window.Notification&&Notification.permission==='granted'&&document.hidden)try{new Notification('ERROR HUB',{body:msg,icon:'/icons/icon-192.png'})}catch(e){}};
const fail=()=>{beep([300,220]);buzz(120)};

/* ---------- link scanner ---------- */
const SITES=[['YouTube',/(^|\.)(youtube\.com|youtu\.be|youtube-nocookie\.com)$/],['Instagram',/(^|\.)instagram\.com$/],['TikTok',/(^|\.)tiktok\.com$/],
  ['Facebook',/(^|\.)(facebook\.com|fb\.watch|fb\.me)$/],['X / Twitter',/(^|\.)(x\.com|twitter\.com|fxtwitter\.com|vxtwitter\.com)$/],['Reddit',/(^|\.)(reddit\.com|redd\.it)$/]];
function scanKind(u){
  let p;try{p=new URL(u)}catch(e){return null}
  if(!/^https?:$/.test(p.protocol))return null;
  const h=p.hostname.toLowerCase(),path=p.pathname.toLowerCase();
  for(const [n,re] of SITES)if(re.test(h)){
    let kind='VIDEO';
    if(n==='Instagram')kind=/\/reels?\//.test(path)?'REEL':/\/stories\//.test(path)?'STORY':/\/(p|tv)\//.test(path)?'POST':'LINK';
    else if(n==='YouTube')kind=/\/shorts\//.test(path)?'SHORT':/\/live\//.test(path)?'LIVE':'VIDEO';
    else if(n==='X / Twitter')kind=/\/status\//.test(path)?'POST':'LINK';
    else if(n==='TikTok')kind=/\/video\//.test(path)?'VIDEO':'LINK';
    return {name:n,kind,warn:n==='Reddit'};
  }
  if(/\.(mp4|m3u8|webm|mkv|mov|mp3|m4a|ogg|wav)(\?|$)/i.test(p.pathname+p.search))return {name:h.replace(/^www\./,''),kind:'DIRECT FILE'};
  return {name:h.replace(/^www\./,''),kind:'WEB PAGE'};
}
const QL={best:'BEST',1080:'1080P',720:'720P',480:'480P',360:'360P',240:'240P',144:'144P',audio:'MP3'};
const scan=E('div','nx-scan','<i></i><span>LINK SCAN: <b>WAITING FOR A LINK</b></span><em></em>');
function drawScan(){
  const v=cleanUrl(url.value),k=v?scanKind(v):null;
  scan.className='nx-scan'+(k?(k.warn?' warn':' ok'):'');
  scan.children[1].innerHTML=k?'LINK SCAN: <b>'+esc(k.name.toUpperCase())+' · '+esc(k.kind)+'</b>':'LINK SCAN: <b>'+(v?'NOT A VALID LINK':'WAITING FOR A LINK')+'</b>';
  scan.children[2].textContent=k?(k.warn?'NOT SUPPORTED':'READY · '+(QL[quality]||'')):'';
}
url.parentNode.after(scan);
url.addEventListener('input',drawScan);
const _setUrl=window.setUrl;window.setUrl=function(t){_setUrl(t);drawScan()};
document.addEventListener('click',e=>{if(e.target.closest('#qrow'))setTimeout(drawScan,0)});
drawScan();

/* ---------- modes ---------- */
const modes=E('nav','nx-modes');modes.setAttribute('aria-label','Mode');
const MD=[['single','SINGLE'],['batch','BATCH'],['hist','HISTORY'],['prof','PROFILE'],['hud','SYSTEM']];
if(hasLib)MD.splice(4,0,['lib','FILES']);
MD.push(['sites','SITES']);
MD.push(['set','SETTINGS']);
MD.forEach(([k,l])=>{const b=E('button');b.type='button';b.dataset.m=k;b.textContent=l;b.onclick=()=>setMode(k);modes.appendChild(b)});
const kb=E('button','nx-k');kb.type='button';kb.textContent='⌘K';kb.title='Command palette (Ctrl+K)';kb.onclick=()=>openPal();modes.appendChild(kb);
g('card').before(modes);
['card','res','loadcard'].forEach(i=>g(i)&&g(i).classList.add('nx-hud'));
let mode='single';
function setMode(m){
  mode=m;document.body.className=document.body.className.replace(/\bnx-m-\w+/g,'').trim();document.body.classList.add('nx-m-'+m);
  modes.querySelectorAll('button[data-m]').forEach(b=>b.classList.toggle('on',b.dataset.m===m));
  if(m==='lib')loadLib();if(m==='sites')renderSites();if(m==='hist')renderHist();if(m==='prof')renderProf();if(m==='hud'){hudTick(true)}if(m==='batch')renderBatch();
  window.scrollTo({top:0,behavior:'smooth'});
}

/* ---------- history ---------- */
let H=[];try{H=JSON.parse(ST('nxHist','[]'))||[]}catch(e){H=[]}
let stats={n:0,b:0,t:0};try{stats=Object.assign(stats,JSON.parse(ST('nxStats','{}')))}catch(e){}
const saveH=()=>{SS('nxHist',JSON.stringify(H.slice(0,80)));SS('nxStats',JSON.stringify(stats))};
function addHist(d){
  const u=cleanUrl(url.value);if(!u||!d||!d.id||ST('nxPriv','0')==='1')return;
  if(H.some(h=>h.id===d.id))return;
  H.unshift({id:d.id,u,title:d.title,thumb:d.thumbnail||'',size:d.size,ext:d.ext,audio:!!d.audio,h:d.height||0,dur:d.duration||0,q:quality,ts:Date.now()});
  H=H.slice(0,80);stats.n++;saveH();
}
const hist=E('section','sys nx-pane nx-card');hist.id='nxHist';
hist.innerHTML='<div class="in"><p class="cap">History</p><input class="nx-in" id="nxHq" placeholder="Search your history…" aria-label="Search history"><div class="nx-row"><button class="nx-btn" id="nxHx" type="button">EXPORT</button><button class="nx-btn dng" id="nxHc" type="button">CLEAR ALL</button></div><div class="nx-list" id="nxHl"></div><p class="nx-sub">Saved only in this browser. Videos stay on the server for a short time, so RE-FETCH gets a fresh copy.</p></div>';
g('card').after(hist);
g('card').after(g('panel'));   // the settings panel is a normal page now (tab SETTINGS of the bottom bar)
function renderHist(){
  const q=(g('nxHq').value||'').toLowerCase(),box=g('nxHl');box.textContent='';
  const L=H.filter(h=>!q||(h.title||'').toLowerCase().includes(q)||(h.u||'').toLowerCase().includes(q));
  if(!L.length){box.appendChild(E('div','nx-empty',H.length?'Nothing matches.':'No downloads yet. Your fetched videos appear here.'));return}
  L.forEach(h=>{
    const it=E('div','nx-it');
    const th=E('div','th');if(h.thumb)th.style.backgroundImage='url("'+h.thumb.replace(/"/g,'%22')+'")';else th.textContent=h.audio?'MP3':'VID';
    const tx=E('div','tx');tx.innerHTML='<p class="tt">'+esc(h.title)+'</p><p class="ss">'+(h.audio?'AUDIO':(h.h?h.h+'p':'VIDEO'))+' · '+bytes(h.size)+(h.dur?' · '+ft(h.dur):'')+' · '+new Date(h.ts).toLocaleDateString()+'</p>';
    const ac=E('div','ac');
    const r=E('button','nx-btn nsm pri');r.type='button';r.textContent='RE-FETCH';r.onclick=()=>{setMode('single');setUrl(h.u);run()};
    const c=E('button','nx-btn nsm');c.type='button';c.textContent='COPY';c.onclick=()=>copy(h.u);
    const x=E('button','nx-btn nsm dng');x.type='button';x.textContent='✕';x.setAttribute('aria-label','Remove');x.onclick=()=>{H=H.filter(z=>z!==h);saveH();renderHist()};
    ac.append(r,c,x);it.append(th,tx,ac);box.appendChild(it);
  });
}
g('nxHq').oninput=renderHist;
g('nxHc').onclick=()=>{if(H.length&&confirm('Delete all history?')){H=[];saveH();renderHist()}};
g('nxHx').onclick=()=>{if(!H.length)return toast('Nothing to export','bad');saveBlob(new Blob([JSON.stringify(H,null,2)],{type:'application/json'}),'error-hub-history.json')};

/* ---------- profile ---------- */
const prof=E('section','sys nx-pane nx-card');prof.id='nxProf';
prof.innerHTML='<div class="in"><p class="cap">Profile</p>'+
 '<div class="pf-head"><div class="pf-av" id="pfAv"></div><div class="pf-id"><input class="pf-name" id="pfName" maxlength="40" placeholder="Your name" aria-label="Display name"><p class="pf-mail" id="pfMail"></p><span class="pf-badge" id="pfBadge"></span></div></div>'+
 '<div class="pf-stats"><div><b id="pfN">0</b><span>Downloads</span></div><div><b id="pfB">0</b><span>Saved</span></div><div><b id="pfQ">-</b><span>Top quality</span></div><div><b id="pfD">-</b><span>Member since</span></div></div>'+
 '<p class="nx-sub" style="margin-top:14px">Default quality</p><div class="pf-q" id="pfQs" role="radiogroup" aria-label="Default quality"></div>'+
 '<div class="nx-row"><button class="nx-btn" id="pfH" type="button">MY HISTORY</button><button class="nx-btn" id="pfX" type="button">EXPORT MY DATA</button></div>'+
 '<div class="nx-row"><button class="nx-btn pri" id="pfIn" type="button">SIGN IN</button><button class="nx-btn dng" id="pfOut" type="button">SIGN OUT</button></div>'+
 '<p class="nx-sub" id="pfNote">Your profile is saved only in this browser.</p></div>';
g('card').after(prof);
/* ---------- sites (online downloaders: open the site, or let the app use it as a fallback) ---------- */
const RELAY_LIST=[['SnapGram','Instagram videos / reels','https://www.snapgram.io/instagram-video-downloader/'],['Twitter Video Downloader','X / Twitter videos','https://twittervideodownloader.com/en/'],['FDown','Facebook videos','https://fdown.net'],['SnapTik','TikTok without watermark','https://snaptik.fi/en'],['TeraBox Downloaders','TeraBox share links','https://teraboxdownloaders.com'],['SSYouTube','YouTube videos','https://en.ssyoutube.com/1ab/']];
const sitesP=E('section','sys nx-pane nx-card');sitesP.id='nxSites';
function renderSites(){
  let h='<div class="in"><p class="cap">Sites</p><p class="nx-sub">Open an online downloader, or just paste the link on the SINGLE tab: when the app cannot get the video itself it tries these sites automatically.</p><div class="st-list">';
  RELAY_LIST.forEach(s=>{h+='<div class="st-it"><div class="tx"><p class="tt">'+esc(s[0])+'</p><p class="ss">'+esc(s[1])+'</p></div><a class="nx-btn nsm pri" href="'+esc(s[2])+'" target="_blank" rel="noopener noreferrer">OPEN</a></div>'});
  h+='</div>';
  if(ST('ad18ok','')==='1'){h+='<div class="st-adult"><p class="nx-sub">18+ (adults only)</p><div class="st-list"><div class="st-it"><div class="tx"><p class="tt">Top Porn Sites</p><p class="ss">Directory of adult sites. Paste a video link from any of them on SINGLE. Content with minors is always blocked.</p></div><a class="nx-btn nsm" href="https://toppornsites.com" target="_blank" rel="noopener noreferrer">OPEN</a></div></div></div>'}
  else h+='<div class="st-adult"><button class="nx-btn" id="stAd" type="button">SHOW 18+ SITES (I AM 18 OR OLDER)</button></div>';
  h+='<p class="nx-sub" style="margin-top:12px">These are other people\'s websites. They can change or stop working at any time. 18+ links are never sent to them by the app.</p></div>';
  sitesP.innerHTML=h;const b=g('stAd');if(b)b.onclick=()=>{if(confirm('Are you 18 years or older?')){SS('ad18ok','1');renderSites()}};
}
g('card').after(sitesP);

const GI='<svg class="ic" aria-hidden="true"><use href="#i-g"/></svg>';
function renderProf(){
  const P=(window.evProf&&evProf.get())||{},C=(window.evProf&&evProf.cfg())||{},on=!!P.email;
  const nm=P.name||(P.email?P.email.split('@')[0]:'Guest');
  const av=g('pfAv');av.textContent='';
  if(P.picture&&/^https:\/\//.test(P.picture)){const im=E('img');im.alt='';im.referrerPolicy='no-referrer';im.src=P.picture;im.onerror=()=>{av.textContent=nm.charAt(0).toUpperCase()};av.appendChild(im)}else av.textContent=nm.charAt(0).toUpperCase();
  const ni=g('pfName');if(document.activeElement!==ni)ni.value=P.name||(on?'':'');ni.placeholder=nm;
  g('pfMail').textContent=on?P.email:'Not signed in';
  g('pfBadge').innerHTML=on?(P.via==='google'?GI+' Google account':'Verified email'):'Guest';
  g('pfN').textContent=stats.n;g('pfB').textContent=bytes(stats.b);
  const cnt={};H.forEach(h=>{const k=h.audio?'MP3':(h.q&&h.q!=='best'?h.q+'p':'Best');cnt[k]=(cnt[k]||0)+1});
  const top=Object.keys(cnt).sort((a,b)=>cnt[b]-cnt[a])[0];g('pfQ').textContent=top||'-';
  g('pfD').textContent=P.since?new Date(P.since).toLocaleDateString(undefined,{month:'short',year:'numeric'}):'-';
  const box=g('pfQs');box.textContent='';
  QS.forEach(([v,l])=>{const b=E('button','chip');b.type='button';b.textContent=l;b.setAttribute('role','radio');b.setAttribute('aria-checked',quality===v);b.onclick=()=>{quality=v;store.set('evdQ',v);drawChips();renderProf();toast('Default quality '+l)};box.appendChild(b)});
  g('pfIn').style.display=on?'none':'';g('pfOut').style.display=on?'':'none';
  g('pfIn').innerHTML=(evProf.canGoogle()?GI+' ':'')+(evProf.canGoogle()?'SIGN IN WITH GOOGLE':'SIGN IN');
  g('pfIn').style.display=(!on&&(evProf.canGoogle()||C.email))?'':'none';
  g('pfNote').textContent=on?'Your profile and history are saved only in this browser.':((C.gid||C.email)?'Sign in to keep your name and picture here.':'Sign-in is not set up on this site yet.');
}
g('pfName').onchange=()=>{const P=evProf.get();evProf.set(Object.assign({},P,{name:g('pfName').value.trim().slice(0,40)}));renderProf()};
g('pfIn').onclick=()=>evProf.signIn();
g('pfOut').onclick=()=>{evProf.signOut();toast('Signed out')};
g('pfH').onclick=()=>setMode('hist');
g('pfX').onclick=()=>{const P=evProf.get();saveBlob(new Blob([JSON.stringify({profile:{email:P.email||'',name:P.name||''},stats,history:H},null,2)],{type:'application/json'}),'error-hub-my-data.json')};
document.addEventListener('evprof',()=>{if(mode==='prof')renderProf()});
async function copy(t){try{await navigator.clipboard.writeText(t);toast('Copied','ok')}catch(e){toast('Copy is blocked by the browser','bad')}}
function saveBlob(b,name){const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),20000)}

/* ---------- TURBO download: parallel parts, speed graph, ETA, pause / resume ---------- */
const sheet=E('div');sheet.id='nxDl';
sheet.innerHTML='<div class="nx-dlbox"><div class="nx-dltop"><div class="nx-ring" id="nxRing"><b id="nxPct">0%</b></div><div class="nx-dlt"><h4 id="nxDn">file</h4><p><b id="nxSp">0 MB/s</b> · <span id="nxEt">--</span></p><p id="nxBy">0 / 0</p></div></div><canvas id="nxGr" height="46"></canvas><div class="nx-thr" id="nxTh"></div><div class="nx-row"><button class="nx-btn" id="nxPa" type="button">PAUSE</button><button class="nx-btn dng" id="nxCa" type="button">CANCEL</button></div></div>';
document.body.appendChild(sheet);
let bypass=false;
function nativeSave(d){bypass=true;try{const a=document.createElement('a');a.href='/media/'+d.id+'?dl=1';a.download='';document.body.appendChild(a);a.click();a.remove()}finally{bypass=false}return false}
function drawGraph(cv,arr,col){
  const dpr=Math.min(devicePixelRatio||1,2),w=cv.clientWidth,h=cv.clientHeight;if(!w)return;cv.width=w*dpr;cv.height=h*dpr;
  const c=cv.getContext('2d');c.scale(dpr,dpr);c.clearRect(0,0,w,h);if(arr.length<2)return;
  const mx=Math.max(...arr,1)*1.15,st=w/(arr.length-1);c.beginPath();arr.forEach((v,i)=>{const x=i*st,y=h-(v/mx)*(h-4)-2;i?c.lineTo(x,y):c.moveTo(x,y)});
  const gr=c.createLinearGradient(0,0,0,h);gr.addColorStop(0,col+'88');gr.addColorStop(1,col+'00');c.strokeStyle=col;c.lineWidth=1.8;c.stroke();c.lineTo(w,h);c.lineTo(0,h);c.fillStyle=gr;c.fill();
}
const cssv=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim()||'#22d3ee';
async function turbo(d,opts){
  const hold=!!(opts&&opts.hold);
  if(isApp||ST('nxTurbo','1')!=='1'||!d.size)return hold?{native:true}:nativeSave(d);
  const name=safeName(d.title)+'.'+(d.ext||'mp4'),href='/media/'+d.id,size=d.size;
  let handle=null;
  if(window.showSaveFilePicker&&!hold){
    try{handle=await window.showSaveFilePicker({suggestedName:name})}catch(e){if(e&&e.name==='AbortError')return true;handle=null}
  }
  if(!handle&&size>600*1048576)return hold?{native:true}:nativeSave(d);
  const PART=4*1048576,n=Math.ceil(size/PART),T=size>60e6?6:size>12e6?4:2;
  const ctl=new AbortController();let wr=null;
  try{if(handle)wr=await handle.createWritable()}catch(e){return hold?{native:true}:nativeSave(d)}
  const mem=handle?null:new Array(n);let wq=Promise.resolve();
  let got=0,next=0,paused=false,waiters=[],dead=false,hs=[],last=0,sp=0,t0=Date.now();
  const waitGo=()=>paused?new Promise(r=>waiters.push(r)):null;
  const thr=g('nxTh');thr.textContent='';const tf=[];for(let i=0;i<T;i++){const x=E('i');thr.appendChild(x);tf.push(x)}
  if(!hold){g('nxDn').textContent=name;g('nxPa').textContent='PAUSE';sheet.classList.add('on')}
  const upd=()=>{if(hold){if(opts.onProg)opts.onProg({got,size,sp});return}const p=Math.min(100,got/size*100);g('nxRing').style.setProperty('--p',p+'%');g('nxPct').textContent=Math.floor(p)+'%';
    g('nxSp').textContent=(sp/1048576).toFixed(1)+' MB/s';g('nxEt').textContent=sp>1024?'ETA '+ft((size-got)/sp):'--';g('nxBy').textContent=bytes(got)+' / '+bytes(size);
    drawGraph(g('nxGr'),hs,cssv('--n2'))};
  const iv=setInterval(()=>{if(paused){sp=0}else{const inst=(got-last)*2;sp=sp?sp*.6+inst*.4:inst}last=got;hs.push(sp);if(hs.length>80)hs.shift();upd()},500);
  if(hold&&opts.bind)opts.bind({cancel:()=>{dead=true;ctl.abort();paused=false;waiters.forEach(r=>r());waiters=[]}});
  g('nxPa').onclick=()=>{paused=!paused;g('nxPa').textContent=paused?'RESUME':'PAUSE';if(!paused){waiters.forEach(r=>r());waiters=[]}};
  g('nxCa').onclick=()=>{dead=true;ctl.abort();paused=false;waiters.forEach(r=>r());waiters=[]};
  const hdr=Object.assign({},authH());
  async function worker(t){
    while(!dead){
      const i=next++;if(i>=n)return;
      const a=i*PART,b=Math.min(size-1,a+PART-1);let ok=false,lastErr;
      for(let tr=0;tr<4&&!dead&&!ok;tr++){
        let mine=0;const chunks=[];
        try{
          await waitGo();
          const r=await fetch(href,{headers:Object.assign({Range:'bytes='+a+'-'+b},hdr),signal:ctl.signal,cache:'no-store'});
          if(r.status!==206)throw new Error('range');
          const rd=r.body.getReader();
          for(;;){const x=await rd.read();if(x.done)break;await waitGo();chunks.push(x.value);mine+=x.value.length;got+=x.value.length;tf[t].style.setProperty('--f',Math.min(1,mine/(b-a+1)))}
          if(mine!==b-a+1)throw new Error('short');
          const blob=new Blob(chunks);
          if(wr){wq=wq.then(()=>wr.write({type:'write',position:a,data:blob}))}else mem[i]=blob;
          ok=true;
        }catch(e){got-=mine;lastErr=e;if(dead)return;if(e&&e.message==='range')throw e;await new Promise(r=>setTimeout(r,600*(tr+1)))}
      }
      if(!ok&&!dead)throw lastErr||new Error('part failed');
    }
  }
  try{
    await Promise.all(Array.from({length:T},(_,t)=>worker(t)));
    if(dead)throw new Error('cancel');
    let heldBlob=null;if(wr){await wq;await wr.close();wr=null}else if(hold)heldBlob=new Blob(mem,{type:'application/octet-stream'});else saveBlob(new Blob(mem,{type:'application/octet-stream'}),name);
    clearInterval(iv);got=size;upd();if(!hold)g('nxPct').textContent='✓';
    stats.b+=size;stats.t+=(Date.now()-t0)/1000;saveH();
    if(hold)return {blob:heldBlob,name};
    done('Saved: '+name);toast('Saved: '+name,'ok');setTimeout(()=>sheet.classList.remove('on'),2200);return true;
  }catch(e){
    clearInterval(iv);dead=true;ctl.abort();try{if(wr)await wr.abort()}catch(_){}
    sheet.classList.remove('on');
    if(hold)return {native:true,cancel:!!(e&&e.message==='cancel')};
    if(e&&e.message==='cancel'){toast('Download cancelled');return true}
    toast('Turbo mode could not finish, using the normal download.','bad');fail();return nativeSave(d);
  }
}
const dlFx=d=>(window.NX&&NX.dl)?NX.dl(d):turbo(d);
g('dl').addEventListener('click',e=>{if(bypass||!cur)return;e.preventDefault();dlFx(cur)},true);

/* ---------- result hook (history, lab reset) ---------- */
const _showRes=window.showRes;
window.showRes=function(d){
  _showRes(d);cur=d;mark={a:null,b:null};loop=false;drawRange();labReset();
  if(!quiet){addHist(d);done('Ready: '+(d.title||'video'));}
};

/* ---------- LAB: snapshot, clip, mp3, gif, mute, pip, share, intel ---------- */
const IC={
  snap:'<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',clip:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12"/>',
  mp3:'<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',gif:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M8 10v4M8 12h2M13 10v4M16.5 10H19M16.5 14v-4M16.5 12H18.5"/>',
  mute:'<path d="M11 5 6 9H2v6h4l5 4zM22 9l-6 6M16 9l6 6"/>',pip:'<rect x="3" y="4" width="18" height="14" rx="2"/><rect x="12" y="11" width="7" height="5" rx="1"/>',
  edit:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 9v6M12 9v6M17 9v6M3 12h4M17 12h4"/>',enh:'<path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/>',share:'<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',intel:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>'};
const svg=k=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+IC[k]+'</svg>';
const lab=E('div','nx-lab');
lab.innerHTML='<p class="cap">Lab</p><div class="nx-tools" id="nxTools"></div>'+
 '<div class="nx-range" id="nxRg"><span>IN <b id="nxIn">--:--</b></span><button type="button" id="nxMi">MARK IN</button><span>OUT <b id="nxOut">--:--</b></span><button type="button" id="nxMo">MARK OUT</button><span class="sp"></span><button type="button" id="nxLp">A-B LOOP</button></div>'+
 '<div class="nx-busy" id="nxBz"><span class="spin"></span><span id="nxBt">Working…</span></div><div class="nx-intel" id="nxIntel"></div><div class="nx-outs" id="nxOuts"></div>'+
 '<p class="nx-sub">EDIT VIDEO opens the studio (cut, speed, rotate, colour, sound). ENHANCE HD sharpens and upscales the picture. FULL INFO shows everything about the video. QUICK CUT / TO GIF use MARK IN and MARK OUT (with no marks: 10 s clip or 5 s GIF from where the video is now).</p>';
document.querySelector('#res .in').appendChild(lab);
const TOOLS=[['edit','EDIT VIDEO'],['enh','ENHANCE HD'],['intel','FULL INFO'],['snap','SCREENSHOT'],['clip','QUICK CUT'],['mp3','TO MP3'],['gif','TO GIF'],['mute','REMOVE SOUND'],['pip','FLOAT'],['share','SHARE LINK']];
TOOLS.forEach(([k,l])=>{const b=E('button',null,svg(k)+'<span>'+l+'</span>');b.type='button';b.dataset.t=k;b.onclick=()=>labDo(k);g('nxTools').appendChild(b)});
let mark={a:null,b:null},loop=false,hasFF=true;
fetch('/api/status').then(r=>r.json()).then(j=>{hasFF=j.ffmpeg!==false}).catch(()=>{});
function drawRange(){g('nxIn').textContent=mark.a==null?'--:--':ft(mark.a);g('nxOut').textContent=mark.b==null?'--:--':ft(mark.b);g('nxLp').classList.toggle('on',loop)}
g('nxMi').onclick=()=>{mark.a=vid.currentTime;if(mark.b!=null&&mark.b<=mark.a)mark.b=null;drawRange()};
g('nxMo').onclick=()=>{mark.b=vid.currentTime;if(mark.a!=null&&mark.a>=mark.b)mark.a=null;drawRange()};
g('nxLp').onclick=()=>{if(mark.a==null||mark.b==null||mark.b<=mark.a)return toast('Tap MARK IN and MARK OUT first','bad');loop=!loop;if(loop)vid.currentTime=mark.a;drawRange()};
vid.addEventListener('timeupdate',()=>{if(loop&&mark.b!=null&&vid.currentTime>=mark.b)vid.currentTime=mark.a});
function labReset(){g('nxOuts').textContent='';g('nxIntel').className='nx-intel';g('nxIntel').textContent='';g('nxBz').classList.remove('on');
  const a=!!(cur&&cur.audio);['snap','gif','mute','pip'].forEach(k=>{const b=g('nxTools').querySelector('[data-t='+k+']');if(b)b.disabled=a})}
function addOut(d,note){
  const it=E('div','nx-it');const tx=E('div','tx');tx.innerHTML='<p class="tt">'+esc(d.title)+'</p><p class="ss">'+esc(String(d.ext).toUpperCase())+' · '+bytes(d.size)+(note?' · '+esc(note):'')+'</p>';
  const ac=E('div','ac');
  const sv=E('button','nx-btn nsm pri');sv.type='button';sv.textContent='SAVE';sv.onclick=()=>dlFx(d);
  const pv=E('button','nx-btn nsm');pv.type='button';pv.textContent='PLAY';pv.onclick=()=>{quiet=true;try{showRes(d)}finally{quiet=false}toast('Playing the result. Paste the link again to go back.')};
  ac.append(sv,pv);it.append(tx,ac);g('nxOuts').prepend(it);
}
const busy=t=>{g('nxBz').classList.add('on');g('nxBt').textContent=t};
const unbusy=()=>g('nxBz').classList.remove('on');
/* a file made inside the page: phone app = store it on the app's server, then save it to Downloads; browser = normal download */
async function uploadBlob(b,ext,label){
  const r=await fetch('/api/blob?ext='+ext+'&label='+encodeURIComponent(label)+'&id='+encodeURIComponent(cur.id),{method:'POST',headers:Object.assign({'Content-Type':'application/octet-stream'},authH()),body:b});
  let d={};try{d=await r.json()}catch(e){throw new Error('Server error ('+r.status+')')}
  if(!r.ok)throw new Error(d.error||'Could not store the file');
  return d;
}
async function saveMade(b,ext,label){
  const d=await uploadBlob(b,ext,label);
  addOut(d);
  if(isApp)nativeSave(d);else saveBlob(b,safeName(cur.title)+' - '+label+'.'+ext);
  return d;
}
/* server tool (ffmpeg, or the built-in MP4 tricks when the phone has no ffmpeg). Returns {d} or {err,client} */
async function serverTool(op,extra){
  try{
    const r=await fetch('/api/tool',{method:'POST',headers:Object.assign({'Content-Type':'application/json'},authH()),body:JSON.stringify(Object.assign({id:cur.id,op},extra||{}))});
    let d={};try{d=await r.json()}catch(e){return{err:'Server error ('+r.status+')',client:true}}
    if(d.auth_required){openMail();return{err:'Sign in first',stop:true}}
    if(!r.ok)return{err:d.error||'Tool failed',client:true};
    return{d};
  }catch(e){return{err:e.message||'Network error',client:true}}
}
const seekTo=t=>new Promise(res=>{const f=()=>{vid.removeEventListener('seeked',f);res()};vid.addEventListener('seeked',f);vid.currentTime=t;setTimeout(f,3000)});
/* CLIP without ffmpeg: record the marked part while it plays (real time) */
async function clientClip(a,b){
  const cap=vid.captureStream||vid.mozCaptureStream;
  if(!window.MediaRecorder||!cap)throw new Error('This phone cannot cut clips here');
  const mt=['video/mp4;codecs=avc1','video/mp4','video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm'].find(t=>MediaRecorder.isTypeSupported(t))||'';
  const rec=new MediaRecorder(cap.call(vid),mt?{mimeType:mt,videoBitsPerSecond:6e6}:{});
  const chunks=[];rec.ondataavailable=e=>{if(e.data&&e.data.size)chunks.push(e.data)};
  const stopped=new Promise(r=>rec.onstop=r);
  const wasLoop=loop;loop=false;vid.pause();await seekTo(a);
  rec.start(400);
  try{await vid.play()}catch(e){rec.stop();loop=wasLoop;throw new Error('Tap the video once, then try CLIP again')}
  await new Promise(res=>{const iv=setInterval(()=>{
    g('nxBt').textContent='Recording clip… '+Math.max(0,Math.ceil(b-vid.currentTime))+'s left (keep this screen open)';
    if(vid.currentTime>=b||vid.ended||vid.paused){clearInterval(iv);res()}},150)});
  vid.pause();rec.stop();await stopped;loop=wasLoop;
  const type=(rec.mimeType||mt||'video/webm');
  return{blob:new Blob(chunks,{type}),ext:/mp4/.test(type)?'mp4':'webm'};
}
/* GIF without ffmpeg: grab frames, 256-colour palette + dither, own GIF encoder */
function gifEncode(frames,w,h,delayCs){
  const parts=[];let buf=new Uint8Array(1<<16),n=0;
  const put=v=>{if(n>=buf.length){parts.push(buf);buf=new Uint8Array(1<<16);n=0}buf[n++]=v};
  const p16=v=>{put(v&255);put((v>>8)&255)};
  'GIF89a'.split('').forEach(c=>put(c.charCodeAt(0)));p16(w);p16(h);put(0xF7);put(0);put(0);
  for(let i=0;i<256;i++){put(Math.round(((i>>5)&7)*255/7));put(Math.round(((i>>2)&7)*255/7));put(Math.round((i&3)*255/3))}
  put(0x21);put(0xFF);put(0x0B);'NETSCAPE2.0'.split('').forEach(c=>put(c.charCodeAt(0)));put(3);put(1);p16(0);put(0);
  for(const px of frames){
    put(0x21);put(0xF9);put(4);put(0);p16(delayCs);put(0);put(0);
    put(0x2C);p16(0);p16(0);p16(w);p16(h);put(0);put(8);
    const sub=[];let bits=0,nb=0,cs=9,maxc=511,free=258;const dict=new Map();
    const out=v=>sub.push(v);
    const emit=(code,clr)=>{bits|=code<<nb;nb+=cs;while(nb>=8){out(bits&255);bits>>>=8;nb-=8}
      if(clr){cs=9;maxc=511}else if(free>maxc&&cs<12){cs++;maxc=(1<<cs)-1}};
    emit(256,false);
    let pre=px[0];
    for(let i=1;i<px.length;i++){
      const k=px[i],key=pre*256+k,v=dict.get(key);
      if(v!==undefined){pre=v;continue}
      emit(pre,false);
      if(free<4096)dict.set(key,free++);else{dict.clear();free=258;emit(256,true)}
      pre=k;
    }
    emit(pre,false);emit(257,false);if(nb>0)out(bits&255);
    for(let i=0;i<sub.length;i+=255){const len=Math.min(255,sub.length-i);put(len);for(let j=0;j<len;j++)put(sub[i+j])}
    put(0);
  }
  put(0x3B);parts.push(buf.subarray(0,n));
  return new Blob(parts,{type:'image/gif'});
}
async function clientGif(a,b){
  const len=Math.min(b-a,8),fps=10,N=Math.max(2,Math.round(len*fps)),W=Math.min(360,vid.videoWidth||360),H=Math.round(W*(vid.videoHeight||W)/(vid.videoWidth||W))&~1;
  if(!vid.videoWidth)throw new Error('GIF needs a video picture');
  const c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d',{willReadFrequently:true});
  const BY=[0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5],frames=[];vid.pause();const was=vid.currentTime;
  for(let i=0;i<N;i++){
    g('nxBt').textContent='Making GIF… '+Math.round(i/N*100)+'%';
    await seekTo(a+i/fps);x.drawImage(vid,0,0,W,H);const im=x.getImageData(0,0,W,H).data,px=new Uint8Array(W*H);
    for(let p=0,j=0;p<px.length;p++,j+=4){
      const t=(BY[((p%W)&3)+(((p/W)|0)&3)*4]-7.5)*3.2;
      const r=Math.max(0,Math.min(255,im[j]+t)),gg=Math.max(0,Math.min(255,im[j+1]+t)),bl=Math.max(0,Math.min(255,im[j+2]+t*1.5));
      px[p]=((r*7/255+.5)|0)<<5|((gg*7/255+.5)|0)<<2|((bl*3/255+.5)|0);
    }
    frames.push(px);
  }
  vid.currentTime=was;
  return gifEncode(frames,W,H,Math.round(100/fps));
}
async function labTool(op,extra){
  if(!cur)return;
  busy('Processing '+op.toUpperCase()+'…');
  try{
    const r=await serverTool(op,extra);
    if(r.stop)return;
    if(r.d){addOut(r.d,r.d.note==='m4a'?'sound only (M4A)':'');done(op.toUpperCase()+' ready');return}
    // the server could not do it (no ffmpeg on the phone): do it inside the page
    if(op==='clip'){const o=await clientClip(extra.start,extra.end);await saveMade(o.blob,o.ext,'Clip');done('CLIP ready');return}
    if(op==='gif'){const b=await clientGif(extra.start,extra.end);await saveMade(b,'gif','GIF');done('GIF ready');return}
    throw new Error(r.err||'Tool failed');
  }catch(e){toast(e.message,'bad');fail()}
  finally{unbusy()}
}
async function labDo(k){
  if(!cur)return;
  if(k==='edit'){if(window.NX&&NX.edit)NX.edit('edit');else toast('Editor is loading, try again','bad');return}
  if(k==='enh'){if(window.NX&&NX.edit)NX.edit('enhance');else toast('Editor is loading, try again','bad');return}
  if(k==='snap')return snap();
  if(k==='pip'){try{if(document.pictureInPictureElement)await document.exitPictureInPicture();else await vid.requestPictureInPicture()}catch(e){toast('Pop-out is not supported here','bad')}return}
  if(k==='share'){const u=location.origin+'/media/'+cur.id;
    if(navigator.share)try{await navigator.share({title:cur.title,url:u});return}catch(e){if(e&&e.name==='AbortError')return}
    return copy(u).then(()=>toast('Link copied. It works while the video is still on the server.','ok'))}
  if(k==='intel'){if(window.NX&&NX.info)return NX.info();return intel()}
  const ok=mark.a!=null&&mark.b!=null&&mark.b>mark.a;
  if(k==='clip'||k==='gif'){
    if(ok)return labTool(k,{start:mark.a,end:mark.b});
    // no marks set: take a piece starting where the video is now (10 s clip / 5 s GIF), no need to know about marks
    const dur=vid.duration||0,len=k==='gif'?5:10,a=Math.min(vid.currentTime,Math.max(0,dur-1)),b=dur?Math.min(dur,a+len):a+len;
    if(b-a<0.5)return toast('Move the video back a little, there is nothing left to cut here','bad');
    toast((k==='gif'?'GIF':'CLIP')+' from '+ft(a)+' to '+ft(b)+'. To choose the part yourself, tap MARK IN and MARK OUT first.');
    return labTool(k,{start:a,end:b});
  }
  if(k==='mp3')return labTool('mp3',ok?{start:mark.a,end:mark.b}:{});
  if(k==='mute')return labTool('mute');
}
async function snap(){
  if(!vid.videoWidth)return toast('Snapshot needs a video picture','bad');
  const c=document.createElement('canvas');c.width=vid.videoWidth;c.height=vid.videoHeight;
  try{
    c.getContext('2d').drawImage(vid,0,0);
    const b=await new Promise(r=>c.toBlob(r,'image/png'));if(!b)throw 0;
    await saveMade(b,'png','Snapshot '+ft(vid.currentTime).replace(':','m')+'s');toast('Snapshot saved','ok');buzz(20);
  }catch(e){toast('Snapshot failed','bad')}
}
async function intel(){
  const box=g('nxIntel');if(box.classList.contains('on')){box.classList.remove('on');return}
  try{const r=await fetch('/api/probe/'+cur.id,{headers:authH()});const j=await r.json();if(!r.ok)throw new Error(j.error||'Info failed');
    const v=j.video,a=j.audio,br=n=>n?Math.round(n/1000)+' kbps':'-';
    const F=[['CONTAINER',(j.container||'-').toUpperCase()],['DURATION',j.duration?ft(j.duration):'-'],['SIZE',bytes(j.size)],['TOTAL BITRATE',br(j.bitrate)],
      ['VIDEO',v?(v.codec||'').toUpperCase()+' '+(v.width||'?')+'×'+(v.height||'?')+(v.fps?' @'+v.fps:''):'none'],['VIDEO BITRATE',v?br(v.bitrate):'-'],
      ['AUDIO',a?(a.codec||'').toUpperCase()+' '+(a.channels||'?')+'ch '+(a.rate?Math.round(a.rate/1000)+'kHz':''):'none'],['PIXEL FORMAT',v?(v.pix||'-'):'-']];
    box.innerHTML=F.map(f=>'<div><small>'+f[0]+'</small><span>'+esc(f[1])+'</span></div>').join('');box.classList.add('on');
  }catch(e){toast(e.message,'bad')}
}

/* ---------- player extras: shortcuts, double-tap seek, spectrum ---------- */
const player=g('player');
const tapL=E('i','nx-tap l','−10s'),tapR=E('i','nx-tap r','+10s');player.append(tapL,tapR);
const flash=el=>{el.classList.remove('go');void el.offsetWidth;el.classList.add('go')};
let lt=0,ls=0;
player.addEventListener('pointerup',e=>{
  if(e.target.closest('.pctl,.pbig'))return;
  const r=player.getBoundingClientRect(),side=(e.clientX-r.left)<r.width/2?-1:1,now=Date.now();
  if(now-lt<320&&side===ls){vid.currentTime=Math.max(0,Math.min(vid.duration||1e9,vid.currentTime+10*side));flash(side<0?tapL:tapR);lt=0}else{lt=now;ls=side}
});
const spec=E('canvas','nx-spec');player.prepend(spec);
let actx,ana,sraf=0;
function specLoop(){
  if(!player.classList.contains('audio')||vid.paused){sraf=0;return}
  const dpr=Math.min(devicePixelRatio||1,2),w=spec.clientWidth,h=spec.clientHeight;if(spec.width!==w*dpr){spec.width=w*dpr;spec.height=h*dpr}
  const c=spec.getContext('2d');c.setTransform(dpr,0,0,dpr,0,0);c.clearRect(0,0,w,h);
  const buf=new Uint8Array(ana.frequencyBinCount);ana.getByteFrequencyData(buf);const n=36,bw=w/n,c1=cssv('--n1'),c2=cssv('--n2');
  for(let i=0;i<n;i++){const v=buf[Math.floor(i*buf.length*.7/n)]/255,bh=Math.max(3,v*h*.8),gr=c.createLinearGradient(0,h,0,h-bh);gr.addColorStop(0,c1);gr.addColorStop(1,c2);c.fillStyle=gr;c.fillRect(i*bw+2,h-bh,bw-4,bh)}
  sraf=requestAnimationFrame(specLoop);
}
vid.addEventListener('play',()=>{
  if(!player.classList.contains('audio')||sraf)return;
  try{if(!actx){actx=new (window.AudioContext||window.webkitAudioContext)();const s=actx.createMediaElementSource(vid);ana=actx.createAnalyser();ana.fftSize=128;s.connect(ana);ana.connect(actx.destination)}
    if(actx.state==='suspended')actx.resume();sraf=requestAnimationFrame(specLoop)}catch(e){}
});
const SP=[.5,.75,1,1.25,1.5,2,3,4];
document.addEventListener('keydown',e=>{
  const t=e.target,typing=t&&(/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)||t.isContentEditable);
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();openPal();return}
  if(typing||e.ctrlKey||e.metaKey||e.altKey)return;
  if(e.key==='Escape'){closeOv();return}
  if(e.key==='?'){openHelp();return}
  if(g('res').style.display!=='block'||mode!=='single')return;
  const k=e.key,seek=s=>{vid.currentTime=Math.max(0,Math.min(vid.duration||1e9,vid.currentTime+s))};let used=true;
  if(k===' '||k==='k'||k==='K')vid.paused?vid.play():vid.pause();
  else if(k==='ArrowLeft')seek(-5);else if(k==='ArrowRight')seek(5);
  else if(k==='j'||k==='J'){seek(-10);flash(tapL)}else if(k==='l'||k==='L'){seek(10);flash(tapR)}
  else if(k===','){vid.pause();seek(-1/30)}else if(k==='.'){vid.pause();seek(1/30)}
  else if(k==='ArrowUp')vid.volume=Math.min(1,vid.volume+.1);else if(k==='ArrowDown')vid.volume=Math.max(0,vid.volume-.1);
  else if(k==='m'||k==='M')vid.muted=!vid.muted;
  else if(k==='f'||k==='F')g('pfull').click();
  else if(k==='p'||k==='P')labDo('pip');else if(k==='s'||k==='S')snap();
  else if(k==='i'||k==='I')g('nxMi').click();else if(k==='o'||k==='O')g('nxMo').click();
  else if(k==='['||k===']'){let i=SP.indexOf(vid.playbackRate);if(i<0)i=2;i=Math.max(0,Math.min(SP.length-1,i+(k===']'?1:-1)));vid.playbackRate=SP[i];toast('Speed '+SP[i]+'x',null,null,1200)}
  else used=false;
  if(used)e.preventDefault();
});

/* ---------- batch queue ---------- */
const bat=E('section','sys nx-pane nx-card');bat.id='nxBatch';
bat.innerHTML='<div class="in"><p class="cap">Batch queue</p><textarea class="nx-ta" id="nxBt2" placeholder="Paste many links here, one per line (up to 20)…" aria-label="Links"></textarea><div class="nx-row"><button class="nx-btn pri" id="nxBr" type="button">RUN QUEUE</button><button class="nx-btn" id="nxBs" type="button">STOP</button><button class="nx-btn" id="nxBa" type="button">SAVE ALL</button><button class="nx-btn dng" id="nxBc" type="button">CLEAR</button></div><p class="nx-sub" id="nxBi"></p><div class="nx-list" id="nxBl"></div></div>';
g('card').after(bat);
const B={items:[],run:false,stop:false};
function parseLinks(t){
  const out=[],seen=new Set();
  (t.match(/https?:\/\/[^\s<>"']+/gi)||[]).concat(t.split(/\n/).filter(l=>!/https?:\/\//i.test(l)).map(l=>cleanUrl(l)).filter(l=>/^https?:\/\//.test(l))).forEach(u=>{u=u.replace(/[)\].,;!?]+$/,'');if(!seen.has(u)){seen.add(u);out.push(u)}});
  return out.slice(0,20);
}
function renderBatch(){
  const box=g('nxBl');box.textContent='';
  const ok=B.items.filter(i=>i.s==='ok').length;
  g('nxBi').textContent=B.items.length?ok+' of '+B.items.length+' ready · quality '+(QL[quality]||quality)+'. Free servers allow a few fetches per 10 minutes, the queue waits automatically.':'Quality follows the chips on the SINGLE page.';
  if(!B.items.length){box.appendChild(E('div','nx-empty','Your queue is empty.'));return}
  B.items.forEach(it=>{
    const row=E('div','nx-it '+(it.s==='run'?'run':''));
    const th=E('div','th');if(it.d&&it.d.thumbnail)th.style.backgroundImage='url("'+it.d.thumbnail.replace(/"/g,'%22')+'")';else th.textContent=String(B.items.indexOf(it)+1);
    const k=scanKind(it.u),lbl={q:'QUEUED',run:'WORKING',ok:'READY',bad:'FAILED'}[it.s];
    const tx=E('div','tx');tx.innerHTML='<p class="tt">'+esc(it.d?it.d.title:(k?k.name+' · '+k.kind:it.u))+'</p><p class="ss"><span class="nx-st '+(it.s==='ok'?'ok':it.s==='bad'?'bad':it.s==='run'?'run':'')+'">'+lbl+'</span>'+esc(it.note||(it.d?bytes(it.d.size)+(it.d.height?' · '+it.d.height+'p':''):it.err||''))+'</p>';
    const ac=E('div','ac');
    if(it.s==='ok'){const o=E('button','nx-btn nsm');o.type='button';o.textContent='OPEN';o.onclick=()=>{setMode('single');quiet=true;try{showRes(it.d)}finally{quiet=false}g('res').scrollIntoView({behavior:'smooth'})};
      const s=E('button','nx-btn nsm pri');s.type='button';s.textContent='SAVE';s.onclick=()=>dlFx(it.d);ac.append(o,s)}
    if(it.s==='bad'){const r=E('button','nx-btn nsm');r.type='button';r.textContent='RETRY';r.onclick=()=>{it.s='q';it.err='';it.note='';renderBatch();if(!B.run)runQueue()};ac.appendChild(r)}
    if(it.s!=='run'){const x=E('button','nx-btn nsm dng');x.type='button';x.textContent='✕';x.setAttribute('aria-label','Remove');x.onclick=()=>{B.items=B.items.filter(z=>z!==it);renderBatch()};ac.appendChild(x)}
    row.append(th,tx,ac);box.appendChild(row);
  });
}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function fetchOne(it){
  it.s='run';it.note='';renderBatch();
  let ok18=false;try{ok18=sessionStorage.getItem('age18')==='1'}catch(e){}
  for(let a=0;a<5&&!B.stop;a++){
    let r,d;
    try{r=await fetch('/api/fetch',{method:'POST',headers:Object.assign({'Content-Type':'application/json'},authH()),body:JSON.stringify({url:it.u,quality,adult_ok:ok18})});
      try{d=await r.json()}catch(e){d={error:'Server error ('+r.status+')'}}}
    catch(e){it.s='bad';it.err='No connection';return}
    if(r.status===401){g('lock').style.display='grid';it.s='bad';it.err='Password needed';B.stop=true;return}
    if(d.auth_required){openMail();it.s='q';B.stop=true;return}
    if(d.adult_required){it.s='bad';it.err=d.signin_required?'Sign in to download 18+ videos (use the SINGLE page to sign in)':'Needs the 18+ check: use the SINGLE page for this link';return}
    if(r.status===429||(r.status===503&&/busy|storage/i.test(d.error||''))){
      const w=r.status===429?45:20;for(let s=w;s>0&&!B.stop;s--){it.note='Waiting '+s+'s (server limit)…';renderBatch();await sleep(1000)}it.note='';continue}
    if(!r.ok){it.s='bad';it.err=d.error||'Failed';return}
    it.s='ok';it.d=d;it.note='';return;
  }
  if(it.s==='run'){it.s=B.stop?'q':'bad';it.err=B.stop?'':'Server stayed busy'}
}
async function runQueue(){
  if(B.run)return;B.run=true;B.stop=false;g('nxBr').disabled=true;
  try{for(const it of B.items){if(B.stop)break;if(it.s==='q')await fetchOne(it);renderBatch()}}
  finally{B.run=false;g('nxBr').disabled=false;renderBatch();const n=B.items.filter(i=>i.s==='ok').length;if(n){done('Queue finished: '+n+' ready');toast('Queue finished: '+n+' ready','ok')}}
}
g('nxBr').onclick=()=>{
  const L=parseLinks(g('nxBt2').value);
  if(L.length){L.forEach(u=>{if(!B.items.some(i=>i.u===u))B.items.push({u,s:'q'})});g('nxBt2').value=''}
  if(!B.items.some(i=>i.s==='q'))return toast(L.length?'Those links are already in the queue':'Paste some links first','bad');
  runQueue();
};
g('nxBs').onclick=()=>{B.stop=true;toast('Stopping after the current item…')};
g('nxBc').onclick=()=>{if(B.run)return toast('Stop the queue first','bad');B.items=[];renderBatch()};
g('nxBa').onclick=async()=>{const R=B.items.filter(i=>i.s==='ok');if(!R.length)return toast('Nothing ready to save yet','bad');toast('Saving '+R.length+' file(s)…');for(const it of R){nativeSave(it.d);await sleep(900)}};
if(window.Notification&&0)Notification.requestPermission();

/* ---------- files saved on the phone (Android app only) ---------- */
const lib=E('section','sys nx-pane nx-card');lib.id='nxLib';
lib.innerHTML='<div class="in"><p class="cap">Files on this phone</p><input class="nx-in" id="nxLq" placeholder="Search files…" aria-label="Search files"><div class="nx-list" id="nxLl"></div><p class="nx-sub">These are the videos this app saved to your Downloads folder. PLAY opens your phone video player.</p></div>';
g('card').after(lib);
let LIB=[];
function loadLib(){try{LIB=JSON.parse(window.AndroidBridge.listDownloads()||'[]')}catch(e){LIB=[]}renderLib()}
function renderLib(){
  const q=(g('nxLq').value||'').toLowerCase(),box=g('nxLl');box.textContent='';
  const L=LIB.filter(f=>!q||(f.name||'').toLowerCase().includes(q));
  if(!L.length){box.appendChild(E('div','nx-empty',LIB.length?'Nothing matches.':'No saved videos yet.'));return}
  L.forEach(f=>{
    const it=E('div','nx-it'),th=E('div','th',esc((f.name||'').split('.').pop().slice(0,4).toUpperCase()||'FILE'));
    const tx=E('div','tx');tx.innerHTML='<p class="tt">'+esc(f.name)+'</p><p class="ss">'+bytes(f.size)+' · '+new Date((f.date||0)*1000).toLocaleDateString()+'</p>';
    const ac=E('div','ac');
    const pl=E('button','nx-btn nsm pri');pl.type='button';pl.textContent='PLAY';pl.onclick=()=>window.AndroidBridge.openDownload(f.id,f.mime);
    const sh=E('button','nx-btn nsm');sh.type='button';sh.textContent='SHARE';sh.onclick=()=>window.AndroidBridge.shareDownload(f.id,f.mime);
    const x=E('button','nx-btn nsm dng');x.type='button';x.textContent='✕';x.setAttribute('aria-label','Delete');x.onclick=()=>{if(confirm('Delete this file from your phone?\n'+f.name)){window.AndroidBridge.deleteDownload(f.id);loadLib()}};
    ac.append(pl,sh,x);it.append(th,tx,ac);box.appendChild(it);
  });
}
g('nxLq').oninput=renderLib;

/* ---------- system HUD ---------- */
const hud=E('section','sys nx-pane nx-card');hud.id='nxHud';
hud.innerHTML='<div class="in"><p class="cap">System</p><div class="nx-grid">'+
 '<div class="nx-stat"><small>LATENCY</small><b id="hL">--</b><span id="hLs">server ping</span></div>'+
 '<div class="nx-stat"><small>NETWORK</small><b id="hN">--</b><span id="hNs"></span></div>'+
 '<div class="nx-stat wide"><small>LATENCY GRAPH</small><canvas id="hG" height="42"></canvas></div>'+
 '<div class="nx-stat"><small>SERVER UPTIME</small><b id="hU">--</b><span id="hUs"></span></div>'+
 '<div class="nx-stat"><small>FILES ON SERVER</small><b id="hF">--</b><span id="hFs"></span></div>'+
 '<div class="nx-stat wide"><small>SERVER STORAGE</small><b id="hC">--</b><div class="nx-meter"><i id="hCm"></i></div></div>'+
 '<div class="nx-stat"><small>SESSION</small><b id="hS">0</b><span>videos fetched, all time</span></div>'+
 '<div class="nx-stat"><small>SAVED (TURBO)</small><b id="hB">0 B</b><span id="hBs"></span></div>'+
 '<div class="nx-stat"><small>ENGINE</small><b id="hE">--</b><span id="hEs"></span></div>'+
 '<div class="nx-stat wide"><small>PHONE / PC DETAILS</small><div id="hDet" class="nx-det"></div></div>'+
 '</div></div>';
g('card').after(hud);
/* device details: only model, processor, cores, RAM and storage - built once, updated only when something changed */
const fmtMB=v=>v==null?'-':(v>=1024?(v/1024).toFixed(1)+' GB':Math.round(v)+' MB');
let webDev={model:'',storage:null};
try{const u=navigator.userAgentData;if(u&&u.getHighEntropyValues)u.getHighEntropyValues(['model']).then(h=>{webDev.model=h.model||''}).catch(()=>{})}catch(e){}
try{if(navigator.storage&&navigator.storage.estimate)navigator.storage.estimate().then(e=>{webDev.storage=e.quota?e.quota/1048576:null}).catch(()=>{})}catch(e){}
let detKey='',lastDev={};
function drawDetails(d){
  const box=g('hDet');if(!box)return;
  d=d||{};const own=d.platform==='apk'||d.platform==='exe';
  const n=navigator;
  const rows=own?[
    [d.platform==='apk'?'Phone model':'PC model',d.model||'-'],
    ['Processor',d.cpu||'-'],
    ['CPU cores',d.cores||n.hardwareConcurrency||'-'],
    ['RAM',d.ram_total!=null?fmtMB(d.ram_total)+' ('+fmtMB(d.ram_free)+' free)':'-'],
    ['Storage',d.disk_total!=null?fmtMB(d.disk_total)+' ('+fmtMB(d.disk_free)+' free)':'-']
  ]:[   // opened in a normal browser: the page can only see what the browser tells it
    ['Model',webDev.model||(/Android/.test(n.userAgent)?'Android phone':/Windows/.test(n.userAgent)?'Windows PC':'-')],
    ['Processor','- (not visible in a browser)'],
    ['CPU cores',n.hardwareConcurrency||'-'],
    ['RAM',n.deviceMemory?'about '+n.deviceMemory+' GB':'-'],
    ['Storage',webDev.storage?'browser quota '+fmtMB(webDev.storage):'-']
  ];
  const key=JSON.stringify(rows);if(key===detKey)return;detKey=key;
  box.textContent='';
  rows.forEach(r=>{const row=document.createElement('div');row.className='nx-dr';const a=document.createElement('i');a.textContent=r[0];const b=document.createElement('em');b.textContent=String(r[1]);row.append(a,b);box.appendChild(row)});
}
const lat=[];let hudT=0;
async function hudTick(first){
  clearTimeout(hudT);
  if(mode!=='hud')return;
  hudT=setTimeout(hudTick,document.hidden?2000:4000);   // schedule first: an error below can never stop the refresh
  if(document.hidden)return;
  const t0=performance.now();let ms=null;try{await fetch('/api/ping',{cache:'no-store'});ms=Math.round(performance.now()-t0)}catch(e){}
  if(ms!=null){lat.push(ms);if(lat.length>60)lat.shift()}
  g('hL').textContent=ms==null?'OFFLINE':ms+' ms';g('hLs').textContent=lat.length>2?'avg '+Math.round(lat.reduce((a,b)=>a+b,0)/lat.length)+' ms':'server ping';
  drawGraph(g('hG'),lat,cssv('--n2'));
  const c=navigator.connection||{};g('hN').textContent=navigator.onLine?(c.effectiveType||'ONLINE').toUpperCase():'OFFLINE';
  g('hNs').textContent=(c.downlink?c.downlink+' Mbps':'')+(c.saveData?' · data saver':'');
  g('hS').textContent=stats.n;g('hB').textContent=bytes(stats.b);g('hBs').textContent=stats.t>1?'avg '+((stats.b/stats.t)/1048576).toFixed(1)+' MB/s':'';
  drawDetails(lastDev);
  try{const r=await fetch('/api/sys',{headers:authH(),cache:'no-store'});if(r.ok){const j=await r.json();
    const u=j.uptime;g('hU').textContent=u>=3600?Math.floor(u/3600)+'h '+Math.floor(u%3600/60)+'m':Math.floor(u/60)+'m '+(u%60)+'s';g('hUs').textContent='keeps videos '+j.keep_min+' min';
    g('hF').textContent=j.files;g('hFs').textContent=j.jobs+' parallel jobs';g('hC').textContent=j.cache_max?(j.cache_mb+' / '+j.cache_max+' MB'):(j.cache_mb+' MB used · UNLIMITED');g('hCm').style.width=(j.cache_max?Math.min(100,j.cache_mb/j.cache_max*100):Math.min(100,(j.cache_mb+j.free_mb)?j.cache_mb/(j.cache_mb+j.free_mb)*100:0))+'%';
    lastDev=j.device||{};drawDetails(lastDev);
    g('hE').textContent=j.engine||'READY';g('hEs').textContent='ffmpeg '+(j.ffmpeg?'ON':'OFF')}}catch(e){}
}

/* ---------- settings additions ---------- */
const sp=E('div');
sp.innerHTML='<p class="cap" style="margin-top:20px">Nexus</p><div class="nx-sw" id="nxSw"></div>'+
 '<div class="row"><span>Turbo download (parallel, with graph)</span><input id="nxT" type="checkbox"></div>'+
 '<div class="row"><span>Sound effects</span><input id="nxS" type="checkbox"></div>'+
 '<div class="row"><span>Haptic vibration</span><input id="nxH" type="checkbox"></div>'+
 '<div class="row"><span>Detect copied links</span><input id="nxC" type="checkbox"></div>'+
 '<div class="row"><span>Notify when ready (tab hidden)</span><input id="nxN" type="checkbox"></div>'+
 '<div class="btns" style="margin-top:14px"><button class="pbtn" id="nxK" type="button">Shortcuts</button><button class="pbtn" id="nxP" type="button">Command palette</button></div>';
document.querySelector('#panel .in').appendChild(sp);
const TH=[['violet','#7c3aed'],['cyan','#22d3ee'],['matrix','#34d399'],['crimson','#fb7185'],['gold','#fbbf24']];
function setTheme(k){if(k==='violet')document.documentElement.removeAttribute('data-nx');else document.documentElement.setAttribute('data-nx',k);SS('nxTheme',k);
  g('nxSw').querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.k===k));const m=document.querySelector('meta[name=theme-color]');if(m)m.content='#06030d'}
TH.forEach(([k,c])=>{const b=E('button');b.type='button';b.dataset.k=k;b.style.background=c;b.style.setProperty('--c',c);b.setAttribute('aria-label',k+' theme');b.onclick=()=>setTheme(k);g('nxSw').appendChild(b)});
setTheme(ST('nxTheme','violet'));
const bind=(id,key,def,fn)=>{const c=g(id);c.checked=ST(key,def)==='1';c.onchange=()=>{SS(key,c.checked?'1':'0');if(fn)fn(c.checked)}};
bind('nxT','nxTurbo','1');bind('nxS','nxSnd','1',on=>{if(on)beep([660,880])});bind('nxH','nxHap','1',on=>{if(on)buzz(40)});
bind('nxC','nxClip','0',on=>{if(on)peek(true)});
bind('nxN','nxNote','0',on=>{if(on&&window.Notification&&Notification.permission==='default')Notification.requestPermission()});
g('nxK').onclick=()=>{panelShow(false);openHelp()};g('nxP').onclick=()=>{panelShow(false);openPal()};

/* ---------- clipboard link detector ---------- */
let lastClip='';
async function peek(force){
  if(ST('nxClip','0')!=='1'||document.hidden)return;
  try{
    const raw=(window.AndroidBridge&&AndroidBridge.paste)?AndroidBridge.paste():await navigator.clipboard.readText();
    const u=cleanUrl(raw||'');if(!/^https?:\/\//.test(u))return;
    const k=scanKind(u);if(!k||k.warn||u===lastClip||u===cleanUrl(url.value))return;
    lastClip=u;toast('Link found: '+k.name+' · '+k.kind,'ok',{label:'FETCH',fn:()=>{setMode('single');setUrl(u);run()}});
  }catch(e){}
}
window.addEventListener('focus',()=>peek());document.addEventListener('visibilitychange',()=>peek());
window.addEventListener('offline',()=>toast('You are offline','bad'));window.addEventListener('online',()=>toast('Back online','ok'));

/* ---------- command palette + shortcut help ---------- */
const ov=E('div','nx-ov');ov.id='nxOv';document.body.appendChild(ov);
function closeOv(){ov.classList.remove('on');ov.textContent=''}
ov.addEventListener('pointerdown',e=>{if(e.target===ov)closeOv()});
function cmds(){
  const c=[
    ['Paste link and fetch','ENTER',async()=>{try{const t=cleanUrl((window.AndroidBridge&&AndroidBridge.paste)?AndroidBridge.paste():await navigator.clipboard.readText());if(t){setMode('single');setUrl(t);run()}else toast('Clipboard is empty','bad')}catch(e){toast('Clipboard is blocked. Paste into the box.','bad');setMode('single');url.focus()}}],
    ['Focus the link box','FIND',()=>{setMode('single');url.focus()}],
    ['Single mode','MODE',()=>setMode('single')],['Batch queue','MODE',()=>setMode('batch')],['History','MODE',()=>setMode('hist')],['System HUD','MODE',()=>setMode('hud')],
    ['Run the batch queue','BATCH',()=>{setMode('batch');g('nxBr').click()}],
    ['Export history (JSON)','DATA',()=>g('nxHx').click()],['Clear history','DATA',()=>{setMode('hist');g('nxHc').click()}],
    ['Keyboard shortcuts','HELP',()=>setTimeout(openHelp,30)],['Open settings','APP',()=>panelShow(true)],
    ['Toggle sound effects','FX',()=>{const c=g('nxS');c.checked=!c.checked;c.onchange();toast('Sound '+(c.checked?'on':'off'))}],
    ['Toggle turbo download','FX',()=>{const c=g('nxT');c.checked=!c.checked;c.onchange();toast('Turbo '+(c.checked?'on':'off'))}]];
  QS.forEach(([v,l])=>c.push(['Quality: '+l,'QUALITY',()=>{quality=v;store.set('evdQ',v);drawChips();drawScan();toast('Quality '+l)}]));
  TH.forEach(([k])=>c.push(['Theme: '+k,'THEME',()=>setTheme(k)]));
  if(cur)c.push(['Snapshot current frame','LAB',snap],['Show media info','LAB',intel],['Make MP3 from this video','LAB',()=>labDo('mp3')]);
  return c;
}
function openPal(){
  closeOv();const all=cmds();let sel=0,list=all;
  const box=E('div','nx-pal'),inp=E('input');inp.placeholder='Type a command…';inp.setAttribute('aria-label','Command');const pl=E('div','nx-pl');box.append(inp,pl);ov.appendChild(box);ov.classList.add('on');
  const draw=()=>{pl.textContent='';list.slice(0,40).forEach((c,i)=>{const b=E('button',i===sel?'on':'');b.type='button';b.innerHTML='<span>'+esc(c[0])+'</span><small>'+c[1]+'</small>';b.onclick=()=>{closeOv();c[2]()};pl.appendChild(b)});if(!list.length)pl.appendChild(E('div','nx-empty','No command found'))};
  inp.oninput=()=>{const q=inp.value.toLowerCase().trim();list=all.filter(c=>c[0].toLowerCase().includes(q));sel=0;draw()};
  inp.onkeydown=e=>{if(e.key==='ArrowDown'){sel=Math.min(list.length-1,sel+1);draw();e.preventDefault()}else if(e.key==='ArrowUp'){sel=Math.max(0,sel-1);draw();e.preventDefault()}
    else if(e.key==='Enter'&&list[sel]){const f=list[sel][2];closeOv();f()}else if(e.key==='Escape')closeOv()};
  draw();setTimeout(()=>inp.focus(),30);
}
function openHelp(){
  closeOv();const box=E('div','nx-pal nx-help');
  const R=[['Command palette','Ctrl K'],['Play / pause','Space · K'],['Seek 5s','← →'],['Seek 10s','J · L'],['Frame step',', · .'],['Volume','↑ ↓'],['Speed down / up','[ · ]'],['Mute','M'],['Full screen','F'],['Pop-out player','P'],['Snapshot','S'],['Mark IN / OUT','I · O'],['Double-tap video','±10s']];
  box.innerHTML='<h4>SHORTCUTS</h4>'+R.map(r=>'<div><span>'+r[0]+'</span><kbd>'+r[1]+'</kbd></div>').join('')+'<p class="nx-sub" style="padding-bottom:12px">Press Esc to close.</p>';
  ov.appendChild(box);ov.classList.add('on');
}

/* error sound when the message box shows an error */
new MutationObserver(()=>{if(msg.classList.contains('err'))fail()}).observe(msg,{attributes:true,attributeFilter:['class']});
try{const L=JSON.parse(ST('evdLast','')||'null');if(L&&L.id&&g('res').style.display==='block')cur=L}catch(e){}
window.NX={g,E,esc,bytes,ft,toast,done,fail,safeName,saveBlob,nativeSave,addOut,authH:()=>authH(),svg,copy,labTool,isApp,get cur(){return cur},get vid(){return vid},turbo,serverTool};
setMode('single');
})();
