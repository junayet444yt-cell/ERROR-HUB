/* ===================== AURORA layer: dock, ripple, look & language, backup ===================== */
(function(){
'use strict';
const g=id=>document.getElementById(id);
const E=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e};
const ST=(k,d)=>{try{const v=localStorage.getItem(k);return v==null?d:v}catch(e){return d}},SS=(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}};

/* ---------- floating dock built from the mode bar ---------- */
const bar=document.querySelector('.nx-modes');
if(bar){
  const IC={single:'<path d="M3 11l9-8 9 8v9a2 2 0 0 1-2 2h-4v-6H9v6H5a2 2 0 0 1-2-2z"/>',batch:'<path d="M12 3 2 8l10 5 10-5z"/><path d="m2 13 10 5 10-5"/>',hist:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    prof:'<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',lib:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',hud:'<path d="M3 12h4l3-8 4 16 3-8h4"/>',set:'<path d="M4 6h9M19 6h1M4 12h3M13 12h7M4 18h11M21 18h-1"/><circle cx="16" cy="6" r="2.4"/><circle cx="10" cy="12" r="2.4"/><circle cx="17.5" cy="18" r="2.4"/>'};
  const LB={single:'HOME',batch:'BATCH',hist:'HISTORY',prof:'PROFILE',lib:'FILES',hud:'SYSTEM',set:'SETTINGS'};
  const dock=E('nav','dock');dock.setAttribute('aria-label','Pages');
  bar.querySelectorAll('button[data-m]').forEach(ob=>{
    const k=ob.dataset.m,b=E('button',null,'<svg viewBox="0 0 24 24" aria-hidden="true">'+(IC[k]||IC.single)+'</svg><span>'+(LB[k]||k.toUpperCase())+'</span>');
    b.type='button';b.dataset.m=k;b.onclick=()=>{ob.click();if(navigator.vibrate&&ST('nxHap','1')==='1')try{navigator.vibrate(8)}catch(e){}};dock.appendChild(b);
  });
  document.body.appendChild(dock);
  const sync=()=>dock.querySelectorAll('button').forEach(b=>{const o=bar.querySelector('[data-m="'+b.dataset.m+'"]');b.classList.toggle('on',!!(o&&o.classList.contains('on')))});
  new MutationObserver(sync).observe(bar,{subtree:true,attributes:true,attributeFilter:['class']});sync();
}
document.addEventListener('focusin',e=>{if(/^(INPUT|TEXTAREA)$/.test(e.target.tagName)&&e.target.type!=='checkbox'&&e.target.type!=='range')document.body.classList.add('kb')});
document.addEventListener('focusout',()=>document.body.classList.remove('kb'));

/* ---------- tap ripple ---------- */
document.addEventListener('pointerdown',e=>{
  const t=e.target.closest&&e.target.closest('.go,.dl,.ghost,.dock button');if(!t)return;
  const r=t.getBoundingClientRect(),s=Math.max(r.width,r.height)*2,d=E('span','rip');
  d.style.cssText='width:'+s+'px;height:'+s+'px;left:'+(e.clientX-r.left-s/2)+'px;top:'+(e.clientY-r.top-s/2)+'px';
  t.appendChild(d);setTimeout(()=>d.remove(),600);
},{passive:true});

/* ---------- background style ---------- */
const setBg=k=>{if(k==='aurora')document.documentElement.removeAttribute('data-bgs');else document.documentElement.setAttribute('data-bgs',k);SS('aurBg',k)};
setBg(ST('aurBg','aurora'));

/* ---------- Bengali ---------- */
const BN={
"Clear link":"লিংক মুছুন","Command palette (Ctrl+K)":"কমান্ড প্যালেট (Ctrl+K)","Default quality":"ডিফল্ট কোয়ালিটি","Display name":"প্রদর্শন নাম","Enter password":"পাসওয়ার্ড দিন","Follow us on Facebook":"Facebook-এ ফলো করুন","Full screen":"ফুল স্ক্রিন","Guest":"অতিথি","Join our Discord server":"আমাদের Discord-এ যোগ দিন","Links":"লিংক","Mode":"মোড","Mute":"মিউট","Paste from clipboard":"ক্লিপবোর্ড থেকে পেস্ট","Paste many links here, one per line (up to 20)…":"এখানে অনেক লিংক পেস্ট করুন, প্রতি লাইনে একটি (সর্বোচ্চ ২০টি)…","Paste video link here":"এখানে ভিডিওর লিংক পেস্ট করুন","Play":"চালান","Play or pause":"চালান / থামান","Search history":"হিস্ট্রি খুঁজুন","Search your history…":"আপনার হিস্ট্রি খুঁজুন…","Search files…":"ফাইল খুঁজুন…","Seek":"সিক","Settings":"সেটিংস","Speed":"স্পিড","Supported sites":"সমর্থিত সাইট","Video link":"ভিডিও লিংক","Video quality":"ভিডিও কোয়ালিটি","Your name":"আপনার নাম","6-digit code":"৬ সংখ্যার কোড",
"crimson theme":"ক্রিমসন থিম","cyan theme":"সায়ান থিম","gold theme":"গোল্ড থিম","matrix theme":"ম্যাট্রিক্স থিম","violet theme":"ভায়োলেট থিম",
"A-B LOOP":"A-B লুপ","ACTIVITY · LAST 14 DAYS":"অ্যাক্টিভিটি · গত ১৪ দিন","Add background":"ব্যাকগ্রাউন্ড যোগ করুন","Adult content warning":"প্রাপ্তবয়স্ক কনটেন্ট সতর্কতা","Are you 18 years or older?":"আপনার বয়স কি ১৮ বছর বা তার বেশি?",
"Anonymous usage counts (site name only, never your links or personal data) are sent to the app owner.":"নামহীন ব্যবহারের হিসাব (শুধু সাইটের নাম, কখনও আপনার লিংক বা ব্যক্তিগত তথ্য নয়) অ্যাপের মালিকের কাছে যায়।",
"BATCH":"ব্যাচ","Background opacity":"ব্যাকগ্রাউন্ড স্বচ্ছতা","Background video sound":"ব্যাকগ্রাউন্ড ভিডিওর শব্দ","Batch queue":"ব্যাচ কিউ","Best":"সেরা","Blur":"ঝাপসা","CANCEL":"বাতিল","CLEAR":"মুছুন","CLEAR ALL":"সব মুছুন","CPU cores":"CPU কোর","Change email":"ইমেইল বদলান","Close":"বন্ধ","Command palette":"কমান্ড প্যালেট",
"Continue only if you are 18 or older and it is legal where you live.":"শুধু তখনই এগোন যদি আপনার বয়স ১৮+ হয় এবং আপনার এলাকায় এটা বৈধ হয়।","Darkness":"অন্ধকার","Detect copied links":"কপি করা লিংক শনাক্ত করুন","Download":"ডাউনলোড","Downloads":"ডাউনলোড","EDIT VIDEO":"ভিডিও এডিট","ENGINE":"ইঞ্জিন","ENHANCE HD":"HD উন্নত করুন","EXPORT":"এক্সপোর্ট","EXPORT MY DATA":"আমার ডেটা এক্সপোর্ট","Engines on this device: ffmpeg":"এই ডিভাইসের ইঞ্জিন: ffmpeg","Enhance to 1080p":"১০৮০p-তে উন্নত করুন","Enter":"প্রবেশ",
"Enter your email address. We send you a 6-digit code.":"আপনার ইমেইল দিন। আমরা ৬ সংখ্যার কোড পাঠাব।","FILES ON SERVER":"সার্ভারের ফাইল","FLOAT":"ভাসমান","FULL INFO":"পূর্ণ তথ্য","Fetch at once when a link is shared to the app":"অ্যাপে লিংক শেয়ার করলে সাথে সাথে ফেচ করুন","Find":"খুঁজুন","Finding your video…":"আপনার ভিডিও খোঁজা হচ্ছে…","Floating shadow sparks":"ভাসমান স্ফুলিঙ্গ","Get Video":"ভিডিও আনুন","HISTORY":"হিস্ট্রি","Haptic vibration":"ভাইব্রেশন","History":"হিস্ট্রি","LATENCY":"ল্যাটেন্সি","LATENCY GRAPH":"ল্যাটেন্সি গ্রাফ","LINK SCAN:":"লিংক স্ক্যান:","Lab":"ল্যাব",
"Log in once inside the app, then press Done. The login stays on this phone only.":"অ্যাপের ভেতরে একবার লগইন করুন, তারপর Done চাপুন। লগইন শুধু এই ফোনেই থাকে।","Login (fixes blocked or login-only videos)":"লগইন (ব্লক বা লগইন-লাগা ভিডিও ঠিক করে)","MARK IN":"শুরু চিহ্ন","MARK OUT":"শেষ চিহ্ন","MY HISTORY":"আমার হিস্ট্রি","Member since":"সদস্য হয়েছেন","Model":"মডেল","NETWORK":"নেটওয়ার্ক","NEXUS CORE · NEXT-GEN DOWNLOADER":"NEXUS CORE · নেক্সট-জেন ডাউনলোডার",
"No":"না","No downloads yet. Your fetched videos appear here.":"এখনও কোনো ডাউনলোড নেই। আপনার আনা ভিডিও এখানে দেখা যাবে।","No saved videos yet.":"এখনও কোনো সেভ করা ভিডিও নেই।","Not signed in":"সাইন ইন করা নেই","Notify when ready (tab hidden)":"রেডি হলে জানান (ট্যাব লুকানো থাকলে)","OFF":"বন্ধ","IN":"শুরু","OUT":"শেষ",
"Only download videos you own or have permission to save.":"শুধু সেই ভিডিও নামান যা আপনার নিজের বা সেভ করার অনুমতি আছে।","PASSWORD":"পাসওয়ার্ড","PASTE":"পেস্ট","PAUSE":"থামান","PHONE / PC DETAILS":"ফোন / PC-র তথ্য","PROFILE":"প্রোফাইল","Paste.":"পেস্ট।","Watch.":"দেখুন।","Save.":"সেভ।",
"Player: swipe up/down on the left = brightness, on the right = volume, swipe sideways = seek, hold = 2x speed, double-tap = 10 s.":"প্লেয়ার: বামে উপর-নিচে সোয়াইপ = ব্রাইটনেস, ডানে = ভলিউম, পাশে সোয়াইপ = সিক, চেপে ধরলে = ২x স্পিড, ডাবল-ট্যাপ = ১০ সেকেন্ড।",
"Plus":"প্লাস","Prepare":"প্রস্তুত করুন","Processor":"প্রসেসর","Profile":"প্রোফাইল","QUALITY":"কোয়ালিটি","QUICK CUT":"দ্রুত কাট","Quality":"কোয়ালিটি","Quality follows the chips on the SINGLE page.":"কোয়ালিটি হোম পেজের চিপ অনুযায়ী হয়।","READY":"রেডি","REMOVE SOUND":"শব্দ সরান","RUN QUEUE":"কিউ চালান","Ready":"রেডি",
"Reddit is not supported. Adult links ask for an age check. Videos are deleted after a short time.":"Reddit সমর্থিত নয়। প্রাপ্তবয়স্ক লিংকে বয়স যাচাই চায়। ভিডিও অল্প সময় পরে মুছে যায়।","Remove":"সরান","Reset":"রিসেট","SAVE ALL":"সব সেভ","SAVED (TURBO)":"সেভ (টার্বো)","SCREENSHOT":"স্ক্রিনশট","SERVER STORAGE":"সার্ভার স্টোরেজ","SERVER UPTIME":"সার্ভার চালু","SESSION":"সেশন","SHARE LINK":"লিংক শেয়ার","SIGN IN":"সাইন ইন","SIGN IN WITH GOOGLE":"Google দিয়ে সাইন ইন","SIGN OUT":"সাইন আউট","SINGLE":"হোম","SLEEP TIMER":"স্লিপ টাইমার","STOP":"বন্ধ","SYSTEM":"সিস্টেম",
"Save":"সেভ","Saved":"সেভ হয়েছে","Saved only in this browser. Videos stay on the server for a short time, so RE-FETCH gets a fresh copy.":"শুধু এই ব্রাউজারে সেভ থাকে। ভিডিও সার্ভারে অল্প সময় থাকে, তাই RE-FETCH নতুন কপি আনে।","Send code":"কোড পাঠান","Send code again":"আবার কোড পাঠান","Shortcuts":"শর্টকাট","Sign in to keep your name and picture here.":"আপনার নাম ও ছবি এখানে রাখতে সাইন ইন করুন।","Sign out":"সাইন আউট",
"Smart quality (follows your network)":"স্মার্ট কোয়ালিটি (নেট অনুযায়ী)","Sound effects":"সাউন্ড ইফেক্ট","Storage":"স্টোরেজ","Switch":"বদলান","System":"সিস্টেম","TO GIF":"GIF করুন","TO MP3":"MP3 করুন","This link looks like adult (18+) content.":"এই লিংকটি প্রাপ্তবয়স্ক (১৮+) কনটেন্ট মনে হচ্ছে।","Top quality":"সেরা কোয়ালিটি","Turbo download (parallel, with graph)":"টার্বো ডাউনলোড (সমান্তরাল, গ্রাফসহ)",
"Turbo download, batch queue, clip & GIF lab, media intel and more. Any link from YouTube, Instagram, TikTok, X and more.":"টার্বো ডাউনলোড, ব্যাচ কিউ, ক্লিপ ও GIF ল্যাব, মিডিয়া তথ্য আরও অনেক কিছু। YouTube, Instagram, TikTok, X সহ যেকোনো লিংক।","Verify your email":"ইমেইল যাচাই করুন","WAITING FOR A LINK":"লিংকের অপেক্ষায়","Working…":"কাজ চলছে…","Yes, I am 18+":"হ্যাঁ, আমি ১৮+","Your profile is saved only in this browser.":"আপনার প্রোফাইল শুধু এই ব্রাউজারে সেভ থাকে।","Your queue is empty.":"আপনার কিউ খালি।",
"server ping":"সার্ভার পিং","videos fetched":"ভিডিও আনা হয়েছে","videos fetched in 14 days":"১৪ দিনে আনা ভিডিও","videos fetched, all time":"মোট আনা ভিডিও","yes":"হ্যাঁ","or":"অথবা","file":"ফাইল",
"SNAP":"স্ন্যাপ","CLIP":"ক্লিপ","NO SOUND":"শব্দ বন্ধ","POP-OUT":"পপ-আউট","SHARE":"শেয়ার","INFO":"তথ্য","HOME":"হোম","FILES":"ফাইল","RE-FETCH":"আবার আনুন","COPY":"কপি","PLAY":"চালান","SAVE":"সেভ","OPEN":"খুলুন","RETRY":"আবার চেষ্টা","LIBRARY":"ফাইল",
"Files on this phone":"এই ফোনের ফাইল","Look & language":"চেহারা ও ভাষা","Language":"ভাষা","Background":"ব্যাকগ্রাউন্ড","Backup":"ব্যাকআপ","Restore":"রিস্টোর","Aurora":"অরোরা","Midnight":"মিডনাইট","AMOLED":"AMOLED"
};
const lang=ST('aurLang',(navigator.language||'').toLowerCase().startsWith('bn')?'bn':'en');
function tr(s){const k=s.trim();if(!k)return s;const r=BN[k];return r?s.replace(k,r):s}
const ATT=['placeholder','aria-label','title'];
function trTree(root){
  if(root.nodeType===3){const p=root.parentElement;if(p&&!/^(SCRIPT|STYLE|TEXTAREA)$/.test(p.tagName)){const v=tr(root.nodeValue);if(v!==root.nodeValue)root.nodeValue=v}return}
  if(root.nodeType!==1)return;
  if(/^(SCRIPT|STYLE)$/.test(root.tagName))return;
  ATT.forEach(a=>{const v=root.getAttribute&&root.getAttribute(a);if(v&&BN[v.trim()])root.setAttribute(a,BN[v.trim()])});
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT);let n=w.nextNode();
  while(n){if(n.nodeType===3){const p=n.parentElement;if(p&&!/^(SCRIPT|STYLE|TEXTAREA)$/.test(p.tagName)){const v=tr(n.nodeValue);if(v!==n.nodeValue)n.nodeValue=v}}
    else ATT.forEach(a=>{const v=n.getAttribute(a);if(v&&BN[v.trim()])n.setAttribute(a,BN[v.trim()])});n=w.nextNode()}
}
function startBn(){
  document.documentElement.lang='bn';trTree(document.body);
  new MutationObserver(ms=>{for(const m of ms){
    if(m.type==='characterData')trTree(m.target);
    else if(m.type==='attributes'){const v=m.target.getAttribute(m.attributeName);if(v&&BN[v.trim()])m.target.setAttribute(m.attributeName,BN[v.trim()])}
    else m.addedNodes.forEach(trTree)}}).observe(document.body,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:ATT});
}

/* ---------- settings: look, language, backup ---------- */
const box=E('div');
box.innerHTML='<p class="cap" style="margin-top:20px">Look &amp; language</p>'+
 '<p class="hint" style="margin:6px 0 0">Language</p><div class="au-seg" id="auL"><button type="button" data-v="en">English</button><button type="button" data-v="bn">বাংলা</button></div>'+
 '<p class="hint" style="margin:12px 0 0">Background</p><div class="au-seg" id="auB"><button type="button" data-v="aurora">Aurora</button><button type="button" data-v="midnight">Midnight</button><button type="button" data-v="amoled">AMOLED</button></div>'+
 '<div class="au-seg" style="margin-top:14px"><button type="button" id="auEx">Backup</button><button type="button" id="auIm">Restore</button></div><input id="auFile" type="file" accept="application/json" style="display:none">';
const pn=document.querySelector('#panel .in');if(pn)pn.appendChild(box);
const mark=(id,v)=>g(id).querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.v===v));
mark('auL',lang);mark('auB',ST('aurBg','aurora'));
g('auL').onclick=e=>{const b=e.target.closest('button');if(!b||b.dataset.v===lang)return;SS('aurLang',b.dataset.v);location.reload()};
g('auB').onclick=e=>{const b=e.target.closest('button');if(!b)return;setBg(b.dataset.v);mark('auB',b.dataset.v)};
const KEEP=/^(nx|plus|aur|ev|ad18asked|adPanic)/,SKIP=/^(ad18pin|ad18ok|evAuth)/;
g('auEx').onclick=()=>{
  const o={};try{for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(KEEP.test(k)&&!SKIP.test(k))o[k]=localStorage.getItem(k)}}catch(e){}
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({app:'error-hub',v:1,data:o},null,2)],{type:'application/json'}));a.download='error-hub-backup.json';document.body.appendChild(a);a.click();a.remove();
};
g('auIm').onclick=()=>g('auFile').click();
g('auFile').onchange=async()=>{
  const f=g('auFile').files[0];if(!f)return;
  try{const j=JSON.parse(await f.text());if(j.app!=='error-hub'||!j.data)throw 0;
    Object.keys(j.data).forEach(k=>{if(KEEP.test(k)&&!SKIP.test(k))SS(k,String(j.data[k]))});alert('Restored. The app will reload.');location.reload()}
  catch(e){alert('This is not a valid backup file.')}
};

if(lang==='bn')startBn();
})();
