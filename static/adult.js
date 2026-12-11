/* ===== Universal 18+ Downloader edition: age gate, PIN lock, panic screen, private mode =====
   Only does something when the server says edition = "adult" (the separate 18+ phone app). */
(function(){
'use strict';
const g=id=>document.getElementById(id);
const get=(k,d)=>{try{const v=localStorage.getItem(k);return v==null?d:v}catch(e){return d}},set=(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}},del=k=>{try{localStorage.removeItem(k)}catch(e){}};
const E=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e};
async function sha(t){const b=await crypto.subtle.digest('SHA-256',new TextEncoder().encode('ad18|'+t));return Array.from(new Uint8Array(b)).map(x=>x.toString(16).padStart(2,'0')).join('')}
fetch('/api/status').then(r=>r.json()).then(j=>{if(j.edition==='adult')boot()}).catch(()=>{});

function brand(){
  document.documentElement.classList.add('adult-ed');
  document.title='Universal 18+ Downloader';
  const a=document.querySelector('.brand .a'),b=document.querySelector('.brand .b');if(a)a.textContent='18+ HUB';if(b)b.textContent='UNIVERSAL DOWNLOADER';
  const sp=document.querySelector('.sp-title');if(sp)sp.textContent='18+ HUB';
  const ey=document.querySelector('.hero .eyebrow');if(ey)ey.innerHTML='<i></i>18+ ONLY · PRIVATE · SAVES TO YOUR PHONE';
  const hp=document.querySelector('.hero p');if(hp)hp.textContent='Any video link from any website: adult sites, direct files, .m3u8 streams, Terabox, social media. Saved in Downloads/18+ Downloader on this phone.';
  const s=document.querySelector('.sites');if(s)s.innerHTML='<span class="ad-s">Any website</span><span class="ad-s">Direct .mp4</span><span class="ad-s">.m3u8 stream</span><span class="ad-s">Terabox</span><span class="ad-s">YouTube</span><span class="ad-s">X</span><span class="ad-s">Telegram links</span>';
  const r=g('rule');if(r)r.textContent='For adults (18+) only. Download only what you are allowed to save.';
  const n=document.querySelector('p.note');if(n)n.innerHTML='<span id="rule">For adults (18+) only. Download only what you are allowed to save.</span> Content that involves minors is always blocked. Videos are deleted from the server after a short time.<span id="contact"></span>';
  if(!get('nxTheme','')){set('nxTheme','crimson');document.documentElement.setAttribute('data-nx','crimson')}
  if(get('nxPriv','')==='')set('nxPriv','1');
  const m=document.querySelector('meta[name=theme-color]');if(m)m.content='#0a0310';
}

function overlay(){const o=E('div','ad-ov');document.body.appendChild(o);return o}
function gate(){
  return new Promise(res=>{
    if(get('ad18ok','')==='1')return res();
    const o=overlay();o.innerHTML='<div class="ad-badge">18+</div><h2>ADULTS ONLY</h2><p>This app downloads videos from any website, including adult sites. By entering you confirm that you are <b>18 years or older</b> and that adult content is legal where you live.</p>';
    const y=E('button','ad-btn','I AM 18 OR OLDER · ENTER');y.type='button';y.onclick=()=>{set('ad18ok','1');o.remove();res()};
    const n=E('button','ad-btn ghost','LEAVE');n.type='button';n.onclick=()=>{try{if(window.AndroidBridge&&AndroidBridge.exit)AndroidBridge.exit()}catch(e){}window.location.href='about:blank'};
    o.append(y,n);
  });
}
/* PIN keypad: resolves with the typed digits (4 to 8) or null */
function keypad(title,sub,cancel){
  return new Promise(res=>{
    const o=overlay();let v='';
    o.innerHTML='<div class="ad-badge" style="width:64px;height:64px;font-size:24px">🔒</div><h2 style="font-size:22px">'+title+'</h2><p>'+(sub||'')+'</p><div class="ad-dots"></div><div class="ad-err"></div>';
    const dots=o.querySelector('.ad-dots'),err=o.querySelector('.ad-err');
    const draw=()=>{dots.innerHTML='';for(let i=0;i<Math.max(4,v.length);i++)dots.appendChild(E('i',i<v.length?'on':''))};draw();
    const pad=E('div','ad-pad');
    ['1','2','3','4','5','6','7','8','9','⌫','0','OK'].forEach(k=>{const b=E('button',null,k);b.type='button';b.onclick=()=>{
      if(k==='⌫')v=v.slice(0,-1);else if(k==='OK'){if(v.length<4){err.textContent='Use at least 4 digits';return}o.remove();res(v);return}else if(v.length<8)v+=k;draw();err.textContent=''};pad.appendChild(b)});
    o.appendChild(pad);
    if(cancel){const c=E('button','ad-btn ghost','CANCEL');c.type='button';c.style.minWidth='160px';c.style.height='44px';c.onclick=()=>{o.remove();res(null)};o.appendChild(c)}
  });
}
let unlocked=false;
async function lock(force){
  const h=get('ad18pin','');if(!h)return;
  if(unlocked&&!force)return;unlocked=false;
  for(;;){const p=await keypad('ENTER PIN','',false);if(p&&await sha(p)===h){unlocked=true;return}
    const e=document.querySelector('.ad-err');if(e)e.textContent=''; await new Promise(r=>setTimeout(r,400))}
}
async function setPin(){
  const a=await keypad('NEW PIN','4 to 8 digits',true);if(!a)return;
  const b=await keypad('REPEAT PIN','Type the same PIN again',true);if(!b)return;
  if(a!==b){alert('The two PINs are different. Nothing was changed.');return}
  set('ad18pin',await sha(a));unlocked=true;refreshPanel();
}

/* panic screen: looks like a plain calculator, hold the number display for 1.5 s to come back */
function panic(){
  if(document.querySelector('.ad-calc'))return;
  const c=E('div','ad-calc','<div class="h">Calculator</div><div class="d">0</div><div class="k"></div>');document.body.appendChild(c);
  const d=c.querySelector('.d'),k=c.querySelector('.k');let a=null,op=null,cur='0',fresh=true;
  const fmt=n=>String(Math.round(n*1e9)/1e9);
  const calc=(x,y,o)=>o==='+'?x+y:o==='−'?x-y:o==='×'?x*y:o==='÷'?(y?x/y:0):y;
  const keys=['C','±','%','÷','7','8','9','×','4','5','6','−','1','2','3','+','0','.','⌫','='];
  keys.forEach(t=>{const b=E('button',/[÷×−+=]/.test(t)?'o':/[C±%]/.test(t)?'f':'',t);b.type='button';b.onclick=()=>{
    if(/\d/.test(t)){cur=fresh?t:(cur==='0'?t:cur+t);fresh=false}
    else if(t==='.'){if(fresh){cur='0.';fresh=false}else if(!cur.includes('.'))cur+='.'}
    else if(t==='C'){a=null;op=null;cur='0';fresh=true}
    else if(t==='⌫'){cur=cur.length>1?cur.slice(0,-1):'0'}
    else if(t==='±'){cur=fmt(-parseFloat(cur))}
    else if(t==='%'){cur=fmt(parseFloat(cur)/100)}
    else{const v=parseFloat(cur);if(a!==null&&op&&!fresh)cur=fmt(calc(a,v,op));a=parseFloat(cur);op=t==='='?null:t;fresh=true}
    d.textContent=cur;d.style.fontSize=cur.length>9?'40px':'64px'};k.appendChild(b)});
  let timer=0;const start=()=>{timer=setTimeout(async()=>{c.remove();unlocked=false;await lock(true)},1500)},stop=()=>clearTimeout(timer);
  d.addEventListener('pointerdown',start);['pointerup','pointerleave','pointercancel'].forEach(e=>d.addEventListener(e,stop));
}
function panicBtn(){
  let b=g('adPanic');const on=get('adPanic','1')==='1';
  if(!on){if(b)b.remove();return}
  if(b)return;b=E('button',null,'✕');b.id='adPanic';b.type='button';b.setAttribute('aria-label','Hide the screen');b.onclick=panic;document.body.appendChild(b);
}

let rows=null;
function refreshPanel(){if(!rows)return;rows.querySelector('#adPinS').textContent=get('ad18pin','')?'PIN is ON':'PIN is OFF'}
function settings(){
  const p=document.querySelector('#panel .in');if(!p||g('adSet'))return;
  rows=E('div');rows.id='adSet';
  rows.innerHTML='<p class="cap" style="margin-top:20px">18+ privacy</p>'+
   '<div class="row"><span>Private mode (no history is kept)</span><input id="adPriv" type="checkbox"></div>'+
   '<div class="row"><span>Panic button (hides the screen)</span><input id="adPan" type="checkbox"></div>'+
   '<div class="row"><span id="adPinS">PIN is OFF</span></div>'+
   '<div class="btns" style="margin-top:12px"><button class="pbtn" id="adSetPin" type="button">Set / change PIN</button><button class="pbtn" id="adNoPin" type="button">Remove PIN</button><button class="pbtn" id="adLockNow" type="button">Lock now</button></div>'+
   '<p class="hint" style="margin-top:10px">Videos are saved in Downloads/18+ Downloader on this phone. The app hides itself in the recent-apps list and blocks screenshots.</p>';
  p.appendChild(rows);
  const pv=rows.querySelector('#adPriv');pv.checked=get('nxPriv','1')==='1';pv.onchange=()=>set('nxPriv',pv.checked?'1':'0');
  const pn=rows.querySelector('#adPan');pn.checked=get('adPanic','1')==='1';pn.onchange=()=>{set('adPanic',pn.checked?'1':'0');panicBtn()};
  rows.querySelector('#adSetPin').onclick=setPin;
  rows.querySelector('#adNoPin').onclick=async()=>{const h=get('ad18pin','');if(!h)return;const o=await keypad('CURRENT PIN','Enter it to remove the lock',true);if(o&&await sha(o)===h){del('ad18pin');refreshPanel()}else if(o)alert('Wrong PIN.')};
  rows.querySelector('#adLockNow').onclick=async()=>{if(!get('ad18pin','')){alert('Set a PIN first.');return}await lock(true)};
  refreshPanel();
}
async function boot(){
  brand();
  await gate();
  if(!get('ad18pin','')&&get('ad18asked','')!=='1'){set('ad18asked','1')}
  await lock(true);
  settings();panicBtn();
  let hiddenAt=0;
  document.addEventListener('visibilitychange',()=>{if(document.hidden)hiddenAt=Date.now();else if(get('ad18pin','')&&hiddenAt&&Date.now()-hiddenAt>30000){unlocked=false;lock(true)}});
}
})();
