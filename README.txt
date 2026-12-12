ERROR HUB - V67 CHANGES (on top of V66)
=======================================
* DOWNLOAD SCREEN (after you press Download) fixed:
  - DOWNLOADED shows the REAL megabytes received (2 decimals) and "of <exact file size>"; it ends on the exact size. Before it was only the animation percent times the size.
  - Speed and time left come from the real transfer. The ring / percent follow the real bytes (smooth, never jumps back).
  - No more blinking: fixed-size number boxes (nothing changes width/height), text is only touched when it really changes,
    the canvas is no longer cleared when the phone's address bar slides in/out, colours are read once, lighter canvas, no filter on the spinning ring.
  - If anything goes wrong the screen closes itself and the normal download starts (it can no longer get stuck so that the next click does nothing).
  - If the browser tab is in the background when the transfer ends, the file is saved immediately.

ERROR HUB - V66 CHANGES (on top of V65)
=======================================
* SETTINGS are now a tab of the bottom bar ("SETTINGS", last icon). The floating round gear button (bottom right) is gone.
  The tab shows the same options as before (look, transparency, blur, theme, language, backup, account / sign out, shortcuts...).
  The command palette entry "Open settings" opens this tab too.
* REMOVED: the round X panic button (bottom left) and the calculator screen behind it, including its switch in the 18+ settings.
  PIN lock, private mode and the 18+ checks are unchanged.

ERROR HUB - V65 FIXES (on top of V64, nothing removed)
======================================================
* 18+ SIGN-IN: on the public web server an 18+ link now first asks "Sign in to download 18+ videos" (Google or e-mail code), then the
  "Are you 18+?" tick. Needs Google (GOOGLE_CLIENT_ID) or the e-mail Worker. Turn off with ADULT_NEED_SIGNIN=0.
  Not applied in the Windows EXE / Android APK (your own device) and never when no sign-in method exists. Content with minors stays blocked everywhere.
* SIGN-IN AFTER LOADING: when the opening screen is gone the sign-in window is offered once per visit (not in the phone app).
* QUALITY: the yt-dlp format list now takes a separate best video + best audio (full 1080p) BEFORE ready-made single files
  (on YouTube those are only 360p/720p). Before, some videos fell back to 360p/720p although 1080p existed.
* FASTER SAVE: "Enhance to 1080p" is now OFF by default (it re-renders the video with ffmpeg and takes minutes). Tick it only when you want it.
  The download screen no longer waits a fixed 10 seconds: the file is saved when the real transfer is finished (short animation only).
* SECURITY: the "I am 18+" flag was stored per worker thread and could stay switched on for the next request of ANOTHER visitor. It is reset on every request now.
* ANDROID: AndroidBridge.exit() was missing (LEAVE button of the 18+ screen); added.
* PC GOOGLE SIGN-IN: Google only accepts the exact addresses listed in Google Cloud > Credentials > your Web client > Authorized JavaScript origins.
  Add ALL of these:  http://localhost:47821  http://localhost:47822  http://localhost:47823  http://localhost:47824  http://localhost:47825  http://localhost:47826  http://localhost:47827  http://localhost:47828
  (use localhost, NOT 127.0.0.1) and your site address your own site address (only if you ever host it) . Changes can take a few minutes to start working.
  Until then the e-mail code login works on PC (needs the Worker, see admin-worker/EMAIL-SETUP.txt).

ERROR HUB DOWNLODER - public-ready version
=======================================

WHAT IT DOES
Paste a video link -> the video appears and plays -> Download button saves it.
Works with most sites (TikTok, Twitter/X (x.com and twitter.com links), embed players, direct .mp4/.m3u8 links ...).
Instagram videos/reels work (add cookies, see below). Facebook, Instagram, TikTok and X work. Reddit is blocked.
18+ : in the Windows EXE and the Android APK adult sites work with no pop-up (ONE app, no separate 18+ build). On a public web server adult links still ask 'Are you 18+?' (set ADULT_OPEN=1 to turn that off).
Content that involves minors is refused everywhere, always.

FIND FILES IN A LINK (APK, ZIP, PDF ...)
Button 'Find files in link' under Get Video. The app opens the link, follows redirects / short links / countdown pages / 'Download' buttons /
hidden ?url=... targets and saves the real file. If several files are found you get a list (apps first). A link that already ends in .apk/.zip/... is saved directly.
It cannot pass captchas, paywalls or logins by itself: for those use your own cookies (below).

LOGIN AND PRIVATE SESSION DATA
Android Settings > Login supports the listed social-site logins and TeraBox. TeraBox opens its official sign-in page; any Google sign-in is completed by TeraBox itself. ERROR HUB never asks for your Gmail password. TeraBox cookies are stored locally on the phone and are used only for matching TeraBox domains.
Do NOT commit cookies.txt, terabox.txt, .env files, signing keys or account session data. The source bundle intentionally contains no personal cookies or Android signing keystore. For a private server, configure any required session data using private deployment secrets; never publish an APK/EXE containing your personal login cookies.
TeraBox can still reject a share because it is private, expired, region-restricted, over quota, or blocked from the server IP. The app does not bypass DRM, CAPTCHA, paywalls, private-share permissions or access controls. ERROR HUB Google sign-in and TeraBox account sign-in are separate.

SETTINGS
The settings panel provides download-card and progress-bar transparency, blur, darkness and visual effects. The old background photo/video picker is removed; no photo or video is uploaded as a background.

NEW: FUTURISTIC DOWNLOAD + VIDEO STUDIO
- DOWNLOAD button: a full-screen futuristic transfer screen (about 10 seconds: secure link, packing, verifying, saving), then the file is saved and a success animation plays.
- EDIT VIDEO (under the video, Lab section): studio with a draggable timeline (cut/trim the start and end), speed 0.5x-3x, rotate/flip, brightness/contrast/colour, volume, mute, fade in/out. EXPORT renders it with ffmpeg with a live progress ring.
- ENHANCE HD: removes noise, sharpens, lifts colour, evens out sound and upscales low-quality videos to 1080p (or choose 720/1080/1440/2160). Also available inside the studio (ENHANCE tab).
- FULL INFO: website, uploader, date, views, likes, comments, description, tags, resolution, fps, codecs, bitrates, file size. Copy it or export it as JSON.
- Needs ffmpeg on the server (the Dockerfile already installs it).

HOW THIS PROJECT IS USED
Push this folder to GitHub, run the workflow (.github/workflows/build-apps.yml) and download the Windows EXE and the Android APK. Nothing is hosted on a server.

GOOGLE LOGIN (Sign in with Google) - NEW
The Client ID is already built into app.py (env GOOGLE_CLIENT_ID overrides it). You only need step 2 below (add your site address in Google Cloud) and SECRET_KEY.
1. console.cloud.google.com > APIs & Services > Credentials > Create credentials > OAuth client ID > Web application.
2. Authorized JavaScript origins: add your site address, e.g. your own site address (only if you ever host it) (and http://localhost:10000 for testing).
3. Copy the Client ID and add it on environment variables:  GOOGLE_CLIENT_ID = xxxx.apps.googleusercontent.com
4. Also set SECRET_KEY (any long random text) so people stay signed in after the server restarts.
5. Redeploy. The sign-in window now shows the Google button. Google login is optional (it fills the Profile); only the e-mail Worker makes sign-in compulsory.
   Profile tab (PROFILE in the mode bar): name, picture, stats, default quality, export data, sign out.
   Note: Google blocks its login inside the Android WebView app; use the website in Chrome, or the e-mail code login there.

SETTINGS (environment variables, all optional)
ACCESS_PASSWORD  password (empty = public)
MAX_MB           biggest video in MB, default 2048 (2 GB)
MAX_MINUTES      longest video in minutes, default 300
RATE_MAX         requests per visitor per 10 minutes, default 8
KEEP_MINUTES     how long videos stay on the server, default 20
MAX_JOBS         downloads at the same time, default 2
MAX_CACHE_MB     total disk for saved videos, default 4500
CONTACT_EMAIL    shown in the page footer (good for a public site)
GOOGLE_CLIENT_ID  Google OAuth client ID (turns on Sign in with Google)
SECRET_KEY       long random text, keeps sign-ins valid after restart
PROXY_URL        proxy for sites that block the server, e.g. socks5://user:pass@host:port
BLOCKED_SITES   comma list of ADDITIONAL blocked sites (Reddit and adult sites are always blocked)
COOKIES_B64      Instagram login cookies (base64 of cookies.txt) - or upload cookies.txt
TERABOX_COOKIE  Optional private TeraBox session cookie ('ndus') for a self-hosted/private server when TeraBox explicitly requires it. Never publish or commit this value. Android: Settings > Login > TeraBox opens the official TeraBox sign-in page and stores its session on that phone. Windows EXE: use a private terabox.txt beside the EXE only on your own device.
TeraBox sign-in is separate from ERROR HUB / Google sign-in. The Android in-app TeraBox button opens the official TeraBox site and stores the authorized session locally on that phone; it never collects Gmail credentials. A TeraBox account, region, share permission, quota, or server-IP restriction can still prevent a download. Do not bypass DRM, private-share permissions, CAPTCHA or access controls.
KEEPALIVE_URL    optional, only for a hosted web server
USE_COOKIES      set to 1 to use cookies.txt (do NOT use your personal cookies on a public site)

IF A SITE SAYS "403"
Fill the "Embedded on" box with the page where that video is shown. If it still fails,
the site blocks the server's IP: use PROXY_URL, or run this app on your own PC.

RUN ON YOUR OWN PC (no Docker)
pip install -r requirements.txt   (also install ffmpeg)
python app.py    ->  open http://localhost:10000

PUBLIC SITE ADVICE
- You are responsible for what people download through your server. Keep the footer notice,
  set CONTACT_EMAIL, and remove complaints quickly.
- Update yt-dlp now and then (redeploy rebuilds it) because sites change often.

KEEP THE SERVER AWAKE 24 HOURS
The app pings itself every 4 minutes. For a stronger guarantee make a free monitor on uptimerobot.com

INSTALL AS AN APP
Open your site in Chrome (phone or PC). Use the Chrome menu > Install app / Add to Home screen. It then opens like a normal app with its own icon.

COLOURS
All colours drift slowly around the colour wheel by themselves. Gear button > "Auto colour change (RGB)" turns it off.

X (TWITTER) VIDEOS
For x.com / twitter.com links the app first asks FxTwitter, then VxTwitter (no login needed), then yt-dlp. These are third-party services: the tweet link is sent to them and they can change or stop working. If cookies.txt / COOKIES_B64 is present, yt-dlp is tried first and the services second. 18+ posts may still need your own cookies.

YOUTUBE / FACEBOOK
Both are allowed now. YouTube needs a JavaScript runtime (the "deno" package in requirements.txt). YouTube often refuses data-centre servers ("confirm you are not a bot"): then add your cookies (COOKIES_B64) or a proxy (PROXY_URL), or run the app on your own PC/home internet. Facebook: public videos work, private ones need cookies. In environment variables, delete BLOCKED_SITES if it is still set there.

==========================================================
GITHUB-ONLY: WINDOWS .EXE AND ANDROID .APK
==========================================================
1. Upload ALL files of this folder to your GitHub repository (including the hidden folder ".github").
   If ".github" is not accepted by the upload page: GitHub > Add file > Create new file, type the name
   .github/workflows/build-apps.yml and paste the content of that file.
2. GitHub > Actions tab > "Build apps (Windows EXE + Android APK)" > Run workflow (give a name like v1.0.0).
   (If GitHub asks, press "I understand my workflows, go ahead and enable them".)
3. Wait 10-20 minutes. Then open the repository's "Releases" page:
   - ERROR-HUB-DOWNLODER.exe  -> Windows
   - ERROR-HUB-DOWNLODER.apk  -> Android (allow "install unknown apps" once)
   (They are also under the finished run > Artifacts.)

Windows: double-click the exe. Windows may say "unknown publisher": More info > Run anyway.
It opens in its own Edge/Chrome app window; closing the window stops the program. Downloads use your own home internet.
Optional: put your own cookies.txt next to the exe for Instagram/Facebook/X posts that want a login.

Android: runs the downloader inside the phone (Python + yt-dlp). No ffmpeg on the phone, so only ready-made
single-file videos (most Instagram / TikTok / X / Facebook posts) are saved; videos that are stored as separate
video+audio streams may fail. Files are saved into the phone's Downloads folder.

==========================================================
ADMIN PANEL (who uses the app, how many downloads) - optional
==========================================================
Folder admin-worker/ is a tiny free Cloudflare Worker + D1 database. It is NOT part of the exe/apk.
1. Cloudflare (free account) > D1 > create a database called errorhub.
2. Workers & Pages > Create Worker > paste admin-worker/worker.js > Deploy.
3. Worker > Settings > Bindings > add D1 database, variable name DB, pick errorhub.
4. Worker > Settings > Variables and Secrets > add secrets ADMIN_PASSWORD (your password) and INGEST_KEY (any long random text).
5. Open  https://YOUR-WORKER.workers.dev/admin  and log in.
6. GitHub repo > Settings > Secrets and variables > Actions > New repository secret:
     TELEMETRY_URL = https://YOUR-WORKER.workers.dev      TELEMETRY_KEY = the same text as INGEST_KEY
7. Run "Build apps" again. The new exe/apk report anonymous counts (random id, site name, no links, no IP).
On a web server set the environment variables TELEMETRY_URL and TELEMETRY_KEY instead.
Opt-out for a user: environment variable NO_TELEMETRY=1, or an empty file named no-telemetry in the app data folder
(Windows: %LOCALAPPDATA%\ERROR-HUB-DOWNLODER).

==========================================================
WINDOWS: INSTALLER OR PORTABLE (fast start)
==========================================================
The "Build apps" workflow now makes two Windows files (the old single-file .exe unpacked ~400 MB on every start = slow):
  ERROR-HUB-DOWNLODER-Setup.exe       installs once (no admin needed), Start-menu + desktop shortcut, opens fast
  ERROR-HUB-DOWNLODER-portable.zip    unzip anywhere, run ERROR-HUB-DOWNLODER.exe inside the folder
If the Setup step fails in GitHub Actions the portable zip is still built (that step is optional).
The app opens a start screen at once, uses the same address every time (47821) so your saved settings/background stay.

Quality: pick Best / 1080p / 720p / 480p / 360p / 240p / 144p / MP3 before pressing Get Video. Never upscaled.
Own background: settings (gear) > Add background > any photo or video from your device (stored only on that device).

----------------------------------------------------------
v31 notes
----------------------------------------------------------
* Reddit videos (normal and 18+) are supported through yt-dlp: post links, v.redd.it and redd.it links.
  18+/NSFW, private or quarantined posts usually need a login: put your own cookies.txt next to the Windows exe.
* Android app: ffmpeg is now bundled (arm64 phones), so videos that keep sound separately (Reddit, Facebook HD, YouTube)
  can be merged. YouTube on the phone has no JavaScript engine (deno), so the app tries the YouTube client identities that
  need none (android_vr, web_safari, tv, mweb); some YouTube videos may still fail, the Windows exe handles all of them.
* Windows: the release now always contains an .exe: ERROR-HUB-DOWNLODER-Setup.exe (installer) or, if the installer could not
  be made, a single ERROR-HUB-DOWNLODER.exe; the portable zip is always there too.

----------------------------------------------------------
v33 notes
----------------------------------------------------------
* Android app: opens only after you choose a Google account that is on the phone. To allow only certain accounts, set the
  GitHub repository VARIABLE ALLOWED_EMAILS (Settings > Secrets and variables > Actions > Variables), e.g.
  me@gmail.com,brother@gmail.com  (empty = any Google account that is on the phone). Build the apk again after changing it.
* Android app: Settings (gear) > Login: log in to YouTube/Google, Instagram, Facebook, Reddit or X inside the app, press Done.
  The cookies stay in the app folder and are used by the downloader for those sites.
* Windows: put cookies.txt next to the exe, or a file browser.txt containing one word (firefox / edge / chrome / brave) to use
  the logins of that browser. Firefox is the most reliable (Chrome/Edge protect their cookies).
* Admin panel: see admin-worker/ (Cloudflare Worker + D1). Set the GitHub secrets TELEMETRY_URL and TELEMETRY_KEY, then build again.

v36: the Android app now also ships QuickJS (arm64), the small JavaScript engine yt-dlp needs for YouTube, so YouTube can work on the phone like on Windows.

v37: Reddit - a link to a subreddit/profile is refused with a clear message (paste the link of ONE post, it contains /comments/).
If yt-dlp is refused, the app looks at the old.reddit.com page (with the "I am over 18" cookie, no login) for the real video (v.redd.it, RedGIFs, Streamable ...).

v38: new mobile-first design (glass cards, scrolling quality chips, bottom-sheet settings, logo in the top bar).
Facebook share links (facebook.com/share/...) are resolved to the real page and, if needed, the public preview video is used.
Android: ffmpeg is downloaded from GitHub during the build; Settings shows whether ffmpeg / JavaScript work on the device.

v40: new original "shadow aura" logo (app icon, web icon, Windows icon) and a dark aura background (drifting violet/blue smoke,
breathing aura, rising shadow flames, ring + shadow motes where you tap).

v42 - SAFE TO PUBLISH
* Reddit (reddit.com, redd.it, v.redd.it) is blocked.
* Adult (18+) content is always blocked, there is no switch to turn it off:
  1) known adult websites, adult domain endings (.xxx .porn .adult .sex .sexy) and adult words in the link;
  2) yt-dlp results are checked BEFORE downloading: age limit 18, adult words in title/description/tags;
  3) unknown websites: the page is read first (the standard adult "RTA" label, adult rating tag, adult words in title/description);
  4) X/Twitter posts flagged "sensitive" or with adult words; Facebook previews with adult words.
* Limit: a filter cannot see inside a video. Adult videos on normal sites that carry no flag and no adult words can still pass.

v43
* Adult (18+) links are no longer refused: the page asks "Are you 18 years or older?" (Yes / No). After "Yes" the download goes on.
  "Yes" is remembered until the page/app is closed. Detection: adult websites and words in the link, 18 age limit, adult page labels/words,
  sensitive X posts. Reddit stays blocked. This is only a self-declaration, not a real age check.
* The saved file now has the real title of the video / audio, in any language. (Android: the app reads the UTF-8 name.)
* Links can be pasted in any form: with or without https://, inside a sentence, direct .mp4/.mp3/.m3u8 links.
* Nothing on the page can be selected or copied (also not by long press); the link box and the player still work.
* Flicker fixes: no live blur behind moving layers, no repainting animations, calmer background.
* 16 parallel parts per download (was 4).

v44 - EMAIL VERIFICATION
* The apps (web, Windows, Android) ask for an email address, send a 6-digit code (valid 10 minutes) and unlock for 30 days.
* It needs the Cloudflare Worker + Brevo/Resend: see admin-worker/EMAIL-SETUP.txt. Without that setup there is no email screen.
* Limits: 1 code per 45 s per email, 6 per hour per email, 12 per hour per IP, 5 wrong tries per code.
* Settings (gear) shows the verified email and a Sign out button.

v45 - PREMIUM LOOK
* New logo (gradient ring + download arrow) for the app icons, the website icon and the Windows icon.
* Opening screen: logo, 10 second loading bar, then a "Slide to open" slider at the bottom. Shown once each time the app is opened.
* Smaller sizes on phones (text, buttons, fields), champagne/violet premium styling.
* Loading card while a video is being found (steps Find / Prepare / Save, seconds counter, skeleton preview).
* Premium player: big play button, seek bar, time, speed (0.75x-2x), mute, full screen; audio files get an equaliser look.

NEXUS FEATURES (v46)
====================
SINGLE / BATCH / HISTORY / SYSTEM tabs at the top, and a command palette (Ctrl+K or the key at the right of the tabs).
- Link scanner: shows the site and kind (Reel, Short, Post ...) while you type.
- TURBO download: saves in parallel parts with a live speed graph, ETA, pause / resume and cancel.
  On Chrome / Edge it streams straight to the file you choose. Elsewhere it builds the file in memory (up to 600 MB), bigger ones use the normal download. The Android app keeps its own native download.
- BATCH queue: paste up to 20 links, one per line. Waits automatically when the server rate limit is reached. SAVE ALL downloads every ready file.
- HISTORY: searchable list kept only in this browser, RE-FETCH, copy link, export JSON.
- LAB under every video: SNAP (PNG of the current frame), CLIP (cut IN to OUT), MP3 (whole video or the marked part), GIF (up to 15 s), NO SOUND, POP-OUT (picture in picture), SHARE, INFO (codec, resolution, fps, bitrate).
  CLIP / MP3 / GIF / NO SOUND need ffmpeg on the server (the Dockerfile already installs it). Uses the same limits as normal fetches (RATE_MAX per 10 minutes for tools).
- Player: double-tap left / right = 10 s, keyboard shortcuts (press ? to see them), frame step, speed up to 4x, A-B loop, audio spectrum for MP3.
- SYSTEM HUD: live latency graph, network type, server uptime, files and storage, engine version, device info.
- Settings (gear): 5 colour themes, turbo on/off, sound effects, vibration, detect copied links, notify when ready.
New server endpoints: /api/sys, /api/probe/<id>, /api/tool. New files: static/nexus.js, static/nexus.css.

==========================================================
NEW IN v53
==========================================================
ENHANCE TO 1080p: a tick box under "Quality" (on by default). If the downloaded video is lower than 1080p, the server re-renders it
  as Full HD (Lanczos upscale + gentle de-noise + sharpening, ffmpeg). Vertical clips become 1080x1920. It makes the picture bigger and
  cleaner; it is NOT a real AI model (that cannot run on a phone). Longest video enhanced: ENHANCE_MAX_MIN (default 30).
  Needs ffmpeg (the Windows EXE has it; the Android app only if its ffmpeg is OK, otherwise the video is kept as it is).
UNLIMITED STORAGE: MAX_CACHE_MB now defaults to 0 = no limit. The app only stops when the real disk has less than MIN_FREE_MB (300) free.
  Videos still expire after KEEP_MINUTES to keep the disk from filling.
NO WHITE SCREEN: dark first frame in the Android app (WebView + window), in the Windows start screen and in the web page; the opening
  screen is now short (about 2 s) and shows first.
SYSTEM TAB: new "Device details" list (phone/PC: OS, browser, screen, CPU, RAM, storage, battery, network) + the machine the app runs on.
PC LOGIN (Google): the Windows app now opens at http://localhost:47821 (Google does not accept a raw IP like 127.0.0.1 as an origin) and the
  server no longer sends Referrer-Policy: no-referrer (it makes Google sign-in fail). In Google Cloud > Credentials > your Web client > Authorized
  JavaScript origins add:  http://localhost:47821  (and http://localhost:47822 ... 47828 if that port is taken). The login window prints the
  exact address to add if there is a mismatch. The e-mail code login works without Google.

==========================================================
NEW IN v54: LAB TOOLS WORK ON THE PHONE (also without ffmpeg)
==========================================================
All buttons are now enabled (SNAP, CLIP, MP3, GIF, NO SOUND, POP-OUT, SHARE, INFO, MARK IN/OUT, A-B LOOP).
- SNAP: picture of the current frame; in the phone app it is stored by the app and saved to Downloads.
- CLIP: with ffmpeg = exact cut. Without ffmpeg (phone) = the marked part is recorded while it plays (real time, keep the screen open),
  saved as MP4 or WEBM.
- GIF: with ffmpeg = normal. Without ffmpeg = made inside the page (up to 8 s, 10 fps, 360 px wide, 256 colours).
- NO SOUND: with ffmpeg = normal. Without ffmpeg = the sound track of the MP4 is switched off inside the file (instant, same size).
- MP3: with ffmpeg = real MP3. Without ffmpeg = the sound is saved as M4A (AAC) - plays everywhere; the whole sound, not only the marked part.
- Videos that are not MP4 (e.g. WEBM) need ffmpeg for NO SOUND / MP3.

NEW IN v55
- CLIP / GIF with no marks set no longer show an error: they cut 10 s / 5 s from where the video is now. MARK IN / MARK OUT still choose the part.
- SYSTEM tab: no more blinking / freezing (the refresh loop could stop after the tab was hidden, and the details list was redrawn every 4 s).
- PHONE / PC DETAILS now shows only: model, processor, CPU cores, RAM, storage (phone app = the phone, Windows app = the PC).

UNIVERSAL 18+ DOWNLOADER (separate Android app, NEW)
====================================================
The GitHub build now makes TWO apks in the release:
  ERROR-HUB-DOWNLODER.apk            normal app, adult content blocked (as before)
  Universal-18plus-Downloader.apk    18+ app (own icon name "18+ Downloader", installs next to the normal app)
Run Actions > "Build apps" as usual. Nothing else to set up.

18+ app:
- Works with any link: adult sites, direct .mp4 / .m3u8 links, Terabox, social media, any page that holds a video.
- First start: "I am 18 or older" screen. Everything runs on the phone itself (no server needed).
- Saves to the phone: Downloads/18+ Downloader.
- PIN lock (Settings gear > 18+ privacy), asked at every start and after the app was in the background for 30 s.
- (The round X panic button and its calculator screen were removed in V66.)
- Private mode (on by default): no download history is kept. Screenshots are blocked and the app is hidden in the recent-apps list.
- ALWAYS blocked, in every edition: anything that involves minors (words and ages in the link, title, description, tags or page) and rape / incest / non-consent words.
- On a server or PC you can get the same edition with the setting ERRORHUB_EDITION = adult (only do this for a private site).
- Google sign-in is not set up for the 18+ app (it has its own app id), it is optional anyway.

PLUS FEATURES (v60)
===================
- SHARE TO THE APP: in YouTube, the browser, Telegram, Chrome ... tap Share > pick this app. The link is cleaned (utm_, fbclid, igsh, si ... removed), put in the box and fetched at once. Also works as an installed web app (share_target) and with links like https://YOUR-SITE/?url=LINK
- SMART QUALITY (Settings gear > Plus): the quality follows your network (2G/3G/data saver = lower, slow 4G = 720p).
- PLAYER GESTURES: swipe up/down on the left = brightness, on the right = volume, swipe sideways = seek, hold = 2x speed, double-tap = 10 s.
- ACTIVITY (SYSTEM tab): chart of the last 14 days and your top sites. Only counts, kept on this device, and nothing is counted in private mode.
- SLEEP TIMER (Lab, under the video): the video pauses after 15 / 30 / 60 minutes.
New files: static/plus.js, static/plus.css. Android: the share sheet entry is in AndroidManifest.xml + MainActivity.kt.

AURORA (v61): new design + more features
========================================
- NEW DESIGN: calm moving colour mesh, glass cards, floating bottom dock (HOME / BATCH / HISTORY / PROFILE / FILES / SYSTEM) with tap ripples and a little vibration.
- BENGALI: Settings (gear) > Look & language > বাংলা. All menus, buttons and hints switch to Bengali (the phone's language is used automatically when it is Bengali). Messages that come from the server stay English.
- BACKGROUND STYLE: Aurora, Midnight or AMOLED (pure black, saves battery on OLED phones).
- BACKUP / RESTORE: Settings > Backup saves your settings, theme, profile name and history as one file; Restore puts them back (also on a new phone). The PIN and sign-in are never put into the file.
- FILES (Android app only): shows every video this app saved to your phone. PLAY opens your video player, SHARE sends the file, the cross deletes it.
- FIXED: the small buttons in History / Batch (RE-FETCH, COPY ...) were stretched outside the screen by an old style clash.
New files: static/aurora.css, static/aurora.js. Android: new bridge functions in MainActivity.kt (listDownloads, openDownload, shareDownload, deleteDownload).

ERROR HUB - V68 CHANGES (on top of V67)
=======================================
* NEW "SITES" tab in the bottom bar: opens SnapGram, Twitter Video Downloader, FDown, SnapTik, TeraBox Downloaders and SSYouTube. After an "I am 18+" confirmation it also shows the 18+ directory (toppornsites.com).
* NEW FALLBACK: when yt-dlp and the built-in readers fail, the app sends the link to the matching downloader website (Instagram -> SnapGram, X -> TwitterVideoDownloader, Facebook -> FDown,
  TikTok -> SnapTik, TeraBox -> TeraBoxDownloaders, YouTube -> SSYouTube). It opens the site's page, fills its own form, reads the answer and saves the first real video file.
  Best effort only: these are other people's websites (tokens, captchas, layout changes can stop it). 18+ links are never sent to them. RELAY_FALLBACK=0 turns it off.
* Minor-content blocking, the 18+ confirmation and sign-in rules are unchanged.
* REMOVED everything for Render: render.yaml, Dockerfile, .dockerignore, start.sh and the Render texts. The project is GitHub-only (APK + EXE build).
* X / Twitter: now takes EVERY video and gif of a post (and of a quoted post), also /i/web/status/ and /i/status/ links, and HLS videos (amplify_video .m3u8, separate picture + sound) through yt-dlp/ffmpeg. The other videos of the post show up as "other videos found" to pick.
* 18+: about 60 more adult site addresses (from the toppornsites.com list) are recognised by the 18+ check. The video itself is still fetched by yt-dlp / the page reader. Content with minors stays blocked.
* NEW extra engine: gallery-dl (in requirements.txt, the APK build and the EXE build). Order when a link fails: yt-dlp -> page reader -> gallery-dl -> downloader websites (SnapGram etc.).
* REMOVED the SITES tab (the buttons that opened the downloader websites). The websites are only used silently as a fallback.

V68 Link Bypass integration
---------------------------
On Android, open the FILES tab to find the new LINK BYPASS panel. Paste a public
webpage or redirect link and tap FIND FILES FROM LINK. The app uses the existing
FILE HUNT backend to follow ordinary HTTP redirects and inspect public page links
for downloadable files. Found downloads are saved through the existing download
flow and then appear under FILES ON THIS PHONE.

This does not solve CAPTCHA, login, paywall, DRM, anti-bot checks, or private links.
Some sites require a user to complete their own access steps in a browser first.
