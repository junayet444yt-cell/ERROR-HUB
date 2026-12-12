"""
ERROR HUB DOWNLODER - public-ready version.
Paste a video link -> the server fetches it -> the video plays in the page and can be downloaded.
"""
import os, re, json, glob, shutil, subprocess, tempfile, time, uuid, base64, socket, secrets, hmac, hashlib, ipaddress, mimetypes, threading
from functools import wraps
from urllib.parse import urlparse, urljoin, unquote, parse_qs
from concurrent.futures import ThreadPoolExecutor

from flask import Flask, request, jsonify, send_file, session, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

_yt = None
_cffi_mod = False


def ytdlp():
    """yt-dlp is big: import it on first use (and in a background thread at start) so the app opens fast."""
    global _yt
    if _yt is None:
        import yt_dlp as m
        _yt = m
    return _yt


def get_cffi():
    global _cffi_mod
    if _cffi_mod is False:
        try:
            from curl_cffi import requests as m
            _cffi_mod = m
        except Exception:
            _cffi_mod = None
    return _cffi_mod

# ---------- settings (all can be changed with environment variables) ----------
PASSWORD = os.environ.get("ACCESS_PASSWORD", "")            # empty = public, set = private
MAX_MB = int(os.environ.get("MAX_MB", "2048"))                # biggest single video
MAX_MINUTES = int(os.environ.get("MAX_MINUTES", "300"))       # longest video
TTL = int(os.environ.get("KEEP_MINUTES", "20")) * 60         # how long files stay on the server
MAX_CACHE_MB = int(os.environ.get("MAX_CACHE_MB", "0"))      # total disk used by saved videos (0 = unlimited)
MIN_FREE_MB = int(os.environ.get("MIN_FREE_MB", "300"))      # unlimited still keeps this much of the real disk free
ENHANCE_MAX_MIN = int(os.environ.get("ENHANCE_MAX_MIN", "30"))  # longest video (minutes) that is enhanced to 1080p
MAX_JOBS = int(os.environ.get("MAX_JOBS", "2"))              # downloads running at the same time
RATE_MAX = int(os.environ.get("RATE_MAX", "8"))              # requests per person...
RATE_WINDOW = int(os.environ.get("RATE_WINDOW_MIN", "10")) * 60  # ...per this many minutes
PROXY = os.environ.get("PROXY_URL", "")                      # optional proxy for blocked sites
USE_COOKIES = os.environ.get("USE_COOKIES", "") == "1"       # off by default on a public site
CONTACT = os.environ.get("CONTACT_EMAIL", "")                # shown in the page footer
COOKIES = os.environ.get("COOKIES_FILE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.txt")
CACHE = os.environ.get("VCACHE") or os.path.join(tempfile.gettempdir(), "vcache")  # works on Linux, Windows and Android
os.makedirs(CACHE, exist_ok=True)
ANDROID = os.environ.get("ERRORHUB_ANDROID") == "1"

# Reddit is blocked. To block more sites set BLOCKED_SITES (comma separated).
# Adult (18+) content is ALWAYS blocked, see the adult filter below.
_default_block = "reddit.com,redd.it"
_raw_block = (os.environ.get("BLOCKED_SITES", "") + "," + _default_block).strip().lower()
BLOCKED = tuple(d.strip() for d in _raw_block.split(",") if d.strip() and d.strip() != "none")
BLOCKED_EXTRACTORS = tuple(sorted({d.split(".")[0] for d in BLOCKED})) or ("\0",)
_LABELS = {"reddit": "Reddit", "redd": "Reddit", "youtube": "YouTube", "youtu": "YouTube", "youtube-nocookie": "YouTube", "facebook": "Facebook",
           "fb": "Facebook", "instagram": "Instagram"}
BLOCKED_NAMES = list(dict.fromkeys(_LABELS.get(d.split(".")[0], d.split(".")[0].title()) for d in BLOCKED))
BLOCK_MSG = (" and ".join([", ".join(BLOCKED_NAMES[:-1]), BLOCKED_NAMES[-1]]) if len(BLOCKED_NAMES) > 1
             else (BLOCKED_NAMES[0] if BLOCKED_NAMES else "")) + " links are not supported on this site."

# Cookies: either upload cookies.txt next to app.py, or put the file text (base64) in the COOKIES_B64 setting.
if os.environ.get("COOKIES_B64"):
    try:
        COOKIES = os.path.join(tempfile.gettempdir(), "cookies.txt")
        with open(COOKIES, "wb") as _f:
            _f.write(base64.b64decode(os.environ["COOKIES_B64"]))
    except Exception:
        pass

app = Flask(__name__, static_folder=os.environ.get("STATIC_DIR") or "static", static_url_path="/static")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
# Stable secret: logins survive a restart / sleep (a random key would log everybody out each time).
app.secret_key = os.environ.get("SECRET_KEY") or (
    hashlib.sha256(("evd|" + PASSWORD).encode()).hexdigest() if PASSWORD else secrets.token_hex(32))
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=False,
                  PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30)

mimetypes.add_type("application/vnd.android.package-archive", ".apk")
mimetypes.add_type("application/octet-stream", ".xapk")
mimetypes.add_type("application/octet-stream", ".apks")
mimetypes.add_type("application/octet-stream", ".apkm")
files = {}
hits = {}
lock = threading.Lock()
slots = threading.BoundedSemaphore(MAX_JOBS)


@app.before_request
def reset_request_flags():
    """_ctx is thread-local and gunicorn re-uses threads: without this reset an 'I am 18+' tick from ONE visitor could leak into the
    next request handled by the same thread (e.g. /api/alt)."""
    _ctx.adult_ok = False


@app.after_request
def security_headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    if request.path in ("/", "/api/status", "/sw.js", "/manifest.webmanifest"):
        r.headers["Cache-Control"] = "no-cache"
    r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"   # "no-referrer" makes Google sign-in fail with origin_mismatch
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/client; "
        "style-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/style; font-src 'self' data:; "
        "img-src 'self' data: blob: https:; media-src 'self' blob:; connect-src 'self' https://accounts.google.com/gsi/; "
        "frame-src https://accounts.google.com/gsi/; worker-src 'self'; manifest-src 'self'; frame-ancestors 'none'")
    return r


def need_auth(f):
    @wraps(f)
    def w(*a, **k):
        if PASSWORD and not session.get("ok"):
            return jsonify(error="Login required"), 401
        return f(*a, **k)
    return w


def rate_ok(bucket):
    """Simple per-visitor limit so one person cannot overload a public server."""
    key = bucket + ":" + (request.remote_addr or "?")
    now = time.time()
    with lock:
        recent = [t for t in hits.get(key, []) if now - t < RATE_WINDOW]
        if len(recent) >= RATE_MAX:
            hits[key] = recent
            return False
        recent.append(now)
        hits[key] = recent
        if len(hits) > 5000:
            for k in [k for k, v in hits.items() if not v or now - v[-1] > RATE_WINDOW]:
                hits.pop(k, None)
    return True


# =====================  adult (18+) filter - always on, so the app can be published safely  =====================
class AdultBlocked(BaseException):
    """BaseException on purpose: no 'except Exception' fallback anywhere can swallow it and carry on downloading."""


ADULT_MSG = "This link looks like adult (18+) content."
_ctx = threading.local()
# 18+ EDITION (separate phone app "Universal 18+ Downloader"): ERRORHUB_EDITION=adult turns the adult filter off.
# What stays on ALWAYS, also in that edition: content that involves minors is refused (MinorBlocked below).
ADULT_EDITION = os.environ.get("ERRORHUB_EDITION", "").strip().lower() == "adult"
# The Windows EXE and the Android APK run on YOUR OWN device, so 18+ sites work there with no pop-up and no filter.
# A public web server keeps the filter + age pop-up unless you set ADULT_OPEN=1. Content with minors is refused EVERYWHERE.
ADULT_OPEN = ADULT_EDITION or os.environ.get("ADULT_OPEN", "") == "1" or os.environ.get("ERRORHUB_PLATFORM", "") in ("exe", "apk")


class MinorBlocked(BaseException):
    """Never downloaded, in any edition."""


MINOR_MSG = "Blocked: this looks like content that involves minors. That is never allowed."
MINOR_RE = re.compile(r"\b(?:loli\w*|shota\w*|lolicon|pedo\w*|paedo\w*|jailbait|preteen\w*|pre teen\w*|underage\w*|under age|child\s*(?:porn\w*|sex\w*|abuse|nude\w*)|kid\s*(?:porn\w*|sex\w*)|cp\s*(?:video|vid|link|pack)s?|(?:1[0-7]|[5-9])\s*(?:yo|y o|yr old|yrs old|year old|years old|yearold)|(?:little|young)\s*(?:girl|boy)\s*(?:sex|porn|nude|naked)\w*|minor\s*(?:sex|porn|nude)\w*|incest\w*|rape\w*|forced sex|non ?consensual)\b", re.I)


def minor_text(t):
    return bool(t) and bool(MINOR_RE.search(re.sub(r"[^a-z0-9]+", " ", str(t).lower())))


def minor_info(info):
    if not isinstance(info, dict):
        return False
    parts = [info.get("title"), str(info.get("description") or "")[:800], info.get("uploader"), info.get("channel"), info.get("webpage_url"),
             " ".join(str(x) for x in (info.get("tags") or [])[:40]), " ".join(str(x) for x in (info.get("categories") or [])[:20])]
    return minor_text(" ".join(str(x) for x in parts if x))


# On the PUBLIC web server, 18+ downloads also need a signed-in account (Google or e-mail code). ADULT_NEED_SIGNIN=0 turns this off.
# It is never applied on your own device (Windows EXE / Android APK / 18+ edition) or when no sign-in method is set up at all.
ADULT_NEED_SIGNIN = os.environ.get("ADULT_NEED_SIGNIN", "1") != "0"
ADULT_SIGNIN_MSG = "Sign in to download 18+ videos"


def adult_signin_needed():
    """True when this request is for 18+ content, sign-in is required for it, and the person is not signed in yet."""
    try:
        return bool(ADULT_NEED_SIGNIN and not ADULT_OPEN and (GOOGLE_ON or EMAIL_ON) and not auth_email())
    except Exception:
        return False


def adult_reply():
    """The answer for an 18+ link that is not allowed (yet): asks for sign-in first, then for the 'I am 18+' tick."""
    need = adult_signin_needed()
    return jsonify(error=ADULT_SIGNIN_MSG if need else ADULT_MSG, adult_required=True, signin_required=need), 403


def adult_allowed():
    """True when the person has confirmed in the pop-up that they are 18 or older (sent as adult_ok)."""
    return ADULT_OPEN or bool(getattr(_ctx, "adult_ok", False))
ADULT_DOMAINS = (
    "pornhub.com", "xvideos.com", "xnxx.com", "xhamster.com", "redtube.com", "youporn.com", "spankbang.com", "eporner.com",
    "tube8.com", "tnaflix.com", "beeg.com", "motherless.com", "thisvid.com", "hqporner.com", "porn.com", "sex.com", "pornone.com",
    "chaturbate.com", "stripchat.com", "bongacams.com", "cam4.com", "livejasmin.com", "camsoda.com", "myfreecams.com",
    "onlyfans.com", "fansly.com", "manyvids.com", "clips4sale.com", "brazzers.com", "bangbros.com", "naughtyamerica.com",
    "realitykings.com", "rule34.xxx", "rule34.xyz", "e621.net", "nhentai.net", "hanime.tv", "hentaihaven.xxx", "hentai2read.com",
    "redgifs.com", "erome.com", "fapello.com", "xtube.com", "pornpics.com", "4tube.com", "drtuber.com", "txxx.com", "hclips.com",
    "porntrex.com", "fuq.com", "sunporno.com", "nuvid.com", "pornhd.com", "lovehomeporn.com", "tubegalore.com", "ixxx.com",
    "daftsex.com", "xmovies8.com", "javhd.com", "jav.guru", "missav.com", "supjav.com", "iwara.tv", "fapality.com", "desitales2.com",
    "desixnxx.com", "mmsbaba.com", "kamababa.com", "indianpornvideos.com", "hotscope.tv", "eroprofile.com", "camwhores.tv",
    "justforfans.com", "patreon.com/adult", "bellesa.co", "cumlouder.com", "mydirtyhobby.com", "pornktube.com", "pornzog.com",
    "mofos.com", "pornhat.com", "perfectgirls.net", "xxxbunker.com", "3movs.com", "alohatube.com", "porndoe.com", "xgroovy.com", "sxyprn.com", "zbporn.com", "xbabe.com", "porn300.com", "okxxx.com", "superporn.com", "vipwank.com", "megatube.com", "faphouse.com", "adulttime.com", "digitalplayground.com", "teamskeet.com", "21sextury.com", "elegantangel.com", "spizoo.com", "hotporntubes.com", "lobstertube.com", "handjobhub.com", "maturetube.com", "tiava.com", "pornid.xxx", "shameless.com", "bigporn.com", "sexvid.xxx", "tube8.net", "tube81.com", "letsporn.com", "justporn.com", "colliderporn.com", "hqporn.com", "qorno.com", "melonstube.com", "xcafe.com", "zzztube.com", "bustybus.com", "jennymovies.com", "dinotube.com", "pussyspace.com", "ratxxx.com", "xtease.com", "tubev.sex", "xhamster.desi", "xhamster2.com", "xvideos2.com", "xvideos.es", "xnxx.tv", "youporn.xxx", "pornhub.org", "flirt4free.com", "jerkmate.com", "imlive.com",
)
ADULT_TLDS = (".xxx", ".porn", ".adult", ".sex", ".sexy")
ADULT_HOST_PARTS = ("porn", "xxx", "xvideo", "xnxx", "xhamster", "hentai", "nsfw", "erotic", "nudes", "onlyfans", "fansly",
                    "redtube", "youporn", "spankbang", "brazzers", "chaturbate", "stripchat", "bongacams", "camgirl", "fuckin", "fucked")
_ADULT_WORDS = (r"porn\w*|xxx|nsfw|hentai|erotic\w*|nude\w*|naked|fuck\w*|blowjob\w*|handjob\w*|cumshot\w*|orgasm\w*|milf|onlyfans|"
                r"camgirl\w*|sex|sexy|sexual\w*|sexting|sextape|sexvideo|bluefilm|blue film|mms scandal|scandal video|chudai|chodai|"
                r"boobs|tits|pussy|creampie|gangbang\w*|threesome|slut\w*|whore\w*|stripper\w*|bdsm|fetish\w*|anal|masturbat\w*|"
                r"r18|18 plus|adult only|adults only|cuckold\w*|incest\w*|dildo\w*|escort girl\w*|hardcore sex")
ADULT_RE = re.compile(r"\b(?:" + _ADULT_WORDS + r")\b", re.I)


def adult_text(t):
    """True if ordinary text (title, description, link words) is adult."""
    return bool(t) and bool(ADULT_RE.search(re.sub(r"[^a-z0-9]+", " ", str(t).lower())))


def adult_url(url):
    p = urlparse(url or "")
    host = (p.hostname or "").lower()
    if host.endswith(ADULT_TLDS) or any(host == d or host.endswith("." + d) for d in ADULT_DOMAINS):
        return True
    if any(w in host for w in ADULT_HOST_PARTS) or any(t in ("sex", "sexy", "sexo", "nude", "nudes", "milf", "fetish", "escort", "escorts") for t in re.split(r"[^a-z0-9]+", host)):
        return True
    return adult_text(p.path + " " + p.query)


def adult_reason(info):
    """Why a yt-dlp result is adult, or None."""
    if not isinstance(info, dict):
        return None
    try:
        if int(info.get("age_limit") or 0) >= 18:
            return "age limit 18"
    except Exception:
        pass
    for k in ("webpage_url", "original_url", "url"):
        v = info.get(k)
        if isinstance(v, str) and v.startswith("http") and adult_url(v):
            return "adult link"
    parts = [info.get("title"), str(info.get("description") or "")[:800], info.get("uploader"), info.get("channel"),
             " ".join(str(x) for x in (info.get("tags") or [])[:40]), " ".join(str(x) for x in (info.get("categories") or [])[:20])]
    if adult_text(" ".join(str(x) for x in parts if x)):
        return "adult words"
    return None


_TRUSTED_HOSTS = ("youtube.com", "youtu.be", "instagram.com", "tiktok.com", "facebook.com", "fb.watch", "x.com", "twitter.com", "twimg.com")


def page_check(url):
    """Unknown websites have no clean metadata: read the page itself (title, description and the standard
    'RTA' adult label that adult sites are required to carry) before anything is downloaded."""
    host = (urlparse(url).hostname or "").lower()
    if any(host == d or host.endswith("." + d) for d in _TRUSTED_HOSTS):
        return
    try:
        code, text = page_get(url)
    except Exception:
        return
    head = (text or "")[:300000]
    if adult_allowed():   # 18+ is allowed here: only the minors check still runs
        bits = re.findall(r"<title[^>]*>([^<]{0,300})", head, re.I)
        bits += re.findall(r'<meta[^>]+(?:name|property)=["\'](?:description|keywords|og:title|og:description|twitter:title)["\'][^>]*content=["\']([^"\']{0,400})', head, re.I)
        if minor_text(" ".join(bits)):
            raise MinorBlocked("page words")
        return
    if "RTA-5042-1996-1400-1577-RTA" in head:
        raise AdultBlocked("RTA label")
    if re.search(r'name=["\']rating["\'][^>]*content=["\'](?:adult|mature|rta)', head, re.I) or \
       re.search(r'content=["\'](?:adult|mature)["\'][^>]*name=["\']rating["\']', head, re.I):
        raise AdultBlocked("rating meta")
    bits = re.findall(r"<title[^>]*>([^<]{0,300})", head, re.I)
    bits += re.findall(r'<meta[^>]+(?:name|property)=["\'](?:description|keywords|og:title|og:description|twitter:title)["\'][^>]*content=["\']([^"\']{0,400})', head, re.I)
    if adult_text(" ".join(bits)):
        raise AdultBlocked("page words")


def is_blocked(url):
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in BLOCKED)


def url_is_safe(u):
    """Only public internet addresses - never the server's own network."""
    p = urlparse(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        for info in socket.getaddrinfo(p.hostname, None):
            if not ipaddress.ip_address(info[4][0]).is_global:
                return False
    except Exception:
        return False
    return True


def drop(vid):
    for f in glob.glob(os.path.join(CACHE, vid + ".*")):
        try: os.remove(f)
        except OSError: pass
    files.pop(vid, None)


def cache_size_mb():
    total = 0
    for f in glob.glob(os.path.join(CACHE, "*")):
        try:
            if os.path.isfile(f):
                total += os.path.getsize(f)
        except OSError:
            pass
    return total / 1048576


def free_disk_mb():
    try:
        return shutil.disk_usage(CACHE).free / 1048576
    except Exception:
        return 10 ** 9


def cache_full():
    """True only when there is really no room: the optional MAX_CACHE_MB limit (0 = none) or the disk itself is nearly full."""
    if MAX_CACHE_MB and cache_size_mb() > MAX_CACHE_MB:
        return True
    return free_disk_mb() < MIN_FREE_MB


def cleanup():
    now = time.time()
    with lock:
        for k in [k for k, v in files.items() if now - v["ts"] > TTL]:
            drop(k)
        for f in glob.glob(os.path.join(CACHE, "*")):          # leftovers from failed downloads
            try:
                if now - os.path.getmtime(f) > TTL + 600:
                    os.remove(f)
            except OSError:
                pass
        while cache_full() and files:        # disk full: remove the oldest first
            drop(min(files, key=lambda k: files[k]["ts"]))


def cleaner():
    while True:
        time.sleep(60)
        try: cleanup()
        except Exception: pass


threading.Thread(target=cleaner, daemon=True).start()


# ---------- keep-alive ping (only used when KEEPALIVE_URL is set) ----------
SELF_URL = (os.environ.get("KEEPALIVE_URL") or "").rstrip("/")


def keepalive():
    import urllib.request
    while True:
        time.sleep(240)  # every 4 minutes
        try:
            urllib.request.urlopen(urllib.request.Request(SELF_URL + "/health", headers={"User-Agent": "keepalive"}),
                                   timeout=25).read()
        except Exception:
            pass


if SELF_URL:
    threading.Thread(target=keepalive, daemon=True).start()


# ---------- optional anonymous usage stats (for YOUR admin panel; see admin-worker/) ----------
# Sends only: random install id, platform (exe/apk/web), app version, event name, site name (e.g. youtube.com), error kind.
# Never sends video links, IP addresses or personal data. Off unless TELEMETRY_URL is set. User opt-out: NO_TELEMETRY=1
# or an empty file called "no-telemetry" inside the app data folder.
APP_VERSION = os.environ.get("ERRORHUB_VERSION", "55")
PLATFORM = os.environ.get("ERRORHUB_PLATFORM", "web")          # exe / apk / web
DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(tempfile.gettempdir(), "errorhub-data")
os.makedirs(DATA_DIR, exist_ok=True)


def _tel_conf():
    url, key = os.environ.get("TELEMETRY_URL", ""), os.environ.get("TELEMETRY_KEY", "")
    if not url:
        try:
            with open(os.path.join(app.static_folder, "telemetry.json"), encoding="utf-8") as f:
                c = json.load(f)
            url, key = str(c.get("url", "")), str(c.get("key", ""))
        except Exception:
            pass
    if os.environ.get("NO_TELEMETRY") or os.path.exists(os.path.join(DATA_DIR, "no-telemetry")):
        return "", ""
    url = url.strip().rstrip("/")
    return (url, key.strip()) if url.startswith(("https://", "http://127.0.0.1")) and key.strip() else ("", "")


TEL_URL, TEL_KEY = _tel_conf()


def _worker_conf():
    """Address + key of the ERROR HUB Worker (same settings as the stats). E-mail verification uses it to send the code,
    it does NOT depend on the stats opt-out."""
    url, key = os.environ.get("TELEMETRY_URL", ""), os.environ.get("TELEMETRY_KEY", "")
    if not url:
        try:
            with open(os.path.join(app.static_folder, "telemetry.json"), encoding="utf-8") as f:
                c = json.load(f)
            url, key = str(c.get("url", "")), str(c.get("key", ""))
        except Exception:
            pass
    url = url.strip().rstrip("/")
    return (url, key.strip()) if url.startswith(("https://", "http://127.0.0.1")) and key.strip() else ("", "")


AUTH_URL, AUTH_KEY = _worker_conf()
EMAIL_ON = bool(AUTH_URL and AUTH_KEY) and os.environ.get("EMAIL_VERIFY", "1") != "0"   # e-mail code login (needs the Worker)
GOOGLE_CLIENT_ID = (os.environ.get("GOOGLE_CLIENT_ID") or "121876961588-grelpccf8ekdcegd376j9manas9tg202.apps.googleusercontent.com").strip()                           # "Sign in with Google" (see README)
GOOGLE_ANDROID_ID = os.environ.get("GOOGLE_ANDROID_CLIENT_ID") or "121876961588-2kvudm77p7ra164nmi69ov1ik829t78f.apps.googleusercontent.com"   # Android client of the same project
GOOGLE_ON = bool(GOOGLE_CLIENT_ID) and os.environ.get("GOOGLE_LOGIN", "1") != "0"
AUTH_ON = EMAIL_ON   # the login gate needs the e-mail Worker; Google login is an optional extra (profile) and never locks anybody out
# Key that signs the tokens we issue ourselves after a Google login (set SECRET_KEY so logins survive a restart).
LOCAL_KEY = os.environ.get("SECRET_KEY") or AUTH_KEY or secrets.token_hex(32)


def _sign(key, email, exp):
    return hmac.new(key.encode(), (str(email) + "|" + str(exp)).encode(), hashlib.sha256).hexdigest()


def auth_email():
    """The verified e-mail of this request (from the signed token the page sends), or None."""
    tok = request.headers.get("X-Auth", "")
    try:
        email, exp, sig = tok.rsplit("|", 2)
        if int(exp) < time.time() * 1000:
            return None
        for key in {k for k in (AUTH_KEY, LOCAL_KEY) if k}:
            if hmac.compare_digest(_sign(key, email, exp), sig):
                return email
        return None
    except Exception:
        return None


def auth_ok():
    return (not AUTH_ON) or bool(auth_email())


def _worker_post(path, payload):
    import urllib.request, urllib.error
    payload = dict(payload, k=AUTH_KEY)
    req = urllib.request.Request(AUTH_URL + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "errorhub"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "{}")
        except Exception:
            return e.code, {"error": "The verification server answered with an error (%d)." % e.code}
    except Exception:
        return 502, {"error": "Could not reach the verification server. Check your internet and try again."}


def _install_id():
    p = os.path.join(DATA_DIR, "install_id")
    try:
        with open(p) as f:
            v = f.read().strip()
        if re.fullmatch(r"[a-f0-9]{16,64}", v):
            return v
    except OSError:
        pass
    v = uuid.uuid4().hex
    try:
        with open(p, "w") as f:
            f.write(v)
    except OSError:
        pass
    return v


INSTALL_ID = _install_id() if PLATFORM != "web" else ""


def track(ev, host="", err=""):
    """Fire-and-forget: never slows or breaks a download."""
    if not TEL_URL:
        return
    try:
        uid = INSTALL_ID or hashlib.sha256(("%s|%s|%s" % (time.strftime("%Y-%m-%d"), request.remote_addr, app.secret_key)).encode()).hexdigest()[:16]
        body = json.dumps({"k": TEL_KEY, "id": uid, "ev": ev, "p": PLATFORM, "v": APP_VERSION, "h": host, "e": err}).encode()
    except Exception:
        return

    def send():
        try:
            import urllib.request
            urllib.request.urlopen(urllib.request.Request(TEL_URL + "/t", data=body, headers={"Content-Type": "application/json", "User-Agent": "errorhub"}), timeout=8).read()
        except Exception:
            pass
    threading.Thread(target=send, daemon=True).start()


def site_of(url):
    h = (urlparse(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def err_kind(msg, url):
    m = (msg or "").lower()
    yt = re.search(r"youtu(\.be|be\.com)", url.lower())
    if "does not pass filter" in m or "duration" in m or "live" in m:
        return "too_long_or_live"
    if yt and ANDROID:
        return "youtube_on_android"
    if yt and not shutil.which("deno"):
        return "no_deno"
    if re.search(r"sign in|not a bot|429|too many|login|log in|cookie|private|members|age|forbidden|403|blocked", m):
        return "blocked_or_login"
    if re.search(r"unsupported url|no video", m):
        return "unsupported"
    return "other"


if TEL_URL and PLATFORM != "web":
    def _beat():
        track("open")
        while True:
            time.sleep(600)
            track("hb")
    threading.Thread(target=_beat, daemon=True).start()


UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
PACKED = re.compile(r"\}\('((?:[^'\\]|\\.)*)',(\d+),(\d+),'((?:[^'\\]|\\.)*)'\.split\('\|'\)")
MEDIA = re.compile(r"https?:(?:\\?/){2}[^\s\"'<>]+?\.(?:m3u8|mp4|webm|mov)(?:\?[^\s\"'<>]*)?", re.I)
# player settings such as  video_url: '...'   "file":"..."   contentUrl   hlsUrl   <source src=...>
KEYED = re.compile(r"(?:video_url|video_alt_url\d*|contentUrl|content_url|hlsUrl|hls|mp4|file|src|source|stream|url)[\"']?\s*[:=]\s*[\"']((?:function/\d+/)?https?://[^\"'\s<>]+)", re.I)
SRC_TAG = re.compile(r"<(?:source|video)\b[^>]*?\bsrc=[\"']([^\"']+)", re.I)
OG_VIDEO = re.compile(r"<meta[^>]+(?:property|name)=[\"'](?:og:video(?::secure_url|:url)?|twitter:player:stream)[\"'][^>]*content=[\"']([^\"']+)"
                      r"|<meta[^>]+content=[\"']([^\"']+)[\"'][^>]+(?:property|name)=[\"']og:video(?::secure_url|:url)?[\"']", re.I)
EMBED_KEY = re.compile(r"(?:embedUrl|embed_url|embedURL|iframe_url|player_url)[\"']?\s*[:=]\s*[\"'](https?:(?:\\?/){2}[^\"'\s<>]+)", re.I)
BAD_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".js", ".css", ".vtt", ".srt", ".json", ".html", ".php", ".ico", ".woff", ".woff2")


def unpack(src):
    """Decode p.a.c.k.e.d JavaScript that many embed players use to hide the video link."""
    out = []
    for m in PACKED.finditer(src):
        try:
            payload, radix, words = m.group(1).replace("\\'", "'"), int(m.group(2)), m.group(4).split("|")
            def dec(w):
                n = 0
                for ch in w:
                    n = n * radix + DIGITS.index(ch)
                return n
            def rep(mm):
                w = mm.group(0)
                try:
                    i = dec(w)
                    return words[i] if i < len(words) and words[i] else w
                except Exception:
                    return w
            out.append(re.sub(r"\b\w+\b", rep, payload))
        except Exception:
            continue
    return "\n".join(out)


_COOKIE_SITES = ("instagram.com", "twitter.com", "x.com", "youtube.com", "youtu.be", "facebook.com", "fb.watch", "reddit.com", "redd.it", "terabox.com", "terabox.app", "1024terabox.com", "1024tera.com", "teraboxapp.com")
_cj = {"k": None, "rows": []}


def use_cookies_for(host):
    """Same rule everywhere: the EXE/APK (your own device) use the cookie file for every site; a public server only for the login sites."""
    host = (host or "").lower()
    return os.path.exists(COOKIES) and (USE_COOKIES or ADULT_OPEN or any(d in host for d in _COOKIE_SITES))


def _cookie_rows():
    try:
        st = os.stat(COOKIES)
        key = (COOKIES, st.st_mtime, st.st_size)
    except OSError:
        return []
    if _cj["k"] != key:
        rows = []
        try:
            with open(COOKIES, encoding="utf-8", errors="ignore") as f:
                for ln in f:
                    ln = ln.rstrip("\r\n")
                    if ln.startswith("#HttpOnly_"):
                        ln = ln[10:]
                    elif not ln.strip() or ln.startswith("#"):
                        continue
                    p = ln.split("\t")
                    if len(p) >= 7:
                        try:
                            exp = int(p[4] or 0)
                        except ValueError:
                            exp = 0
                        rows.append((p[0].lower(), p[2] or "/", p[3].upper() == "TRUE", exp, p[5], p[6]))
        except Exception:
            rows = []
        _cj["k"], _cj["rows"] = key, rows
    return _cj["rows"]


def cookie_header(url):
    """Cookie header for this exact address (only cookies whose domain and path match - nothing is sent to other sites)."""
    p = urlparse(url or "")
    host = (p.hostname or "").lower()
    if not host or not use_cookies_for(host):
        return ""
    now, path, out = time.time(), p.path or "/", []
    for dom, cpath, secure, exp, name, val in _cookie_rows():
        d = dom.lstrip(".")
        if not (host == d or host.endswith("." + d)):
            continue
        if secure and p.scheme != "https":
            continue
        if exp and exp < now:
            continue
        if not path.startswith(cpath.rstrip("/") or "/"):
            continue
        out.append("%s=%s" % (name, val))
    return "; ".join(out)[:7000]


def page_get(url, referer=None):
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    if referer:
        h["Referer"] = referer
    ck = cookie_header(url)
    if ck:
        h["Cookie"] = ck
    cffi = get_cffi()
    if cffi:
        kw = {"proxies": {"http": PROXY, "https": PROXY}} if PROXY else {}
        r = cffi.get(url, headers=h, impersonate="chrome", timeout=30, **kw)
        return r.status_code, r.text
    import urllib.request, urllib.error
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30)
        return r.status, r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""


def expand(html):
    """Return the page text plus every hidden layer: packed JS, base64 strings, escaped characters."""
    text = html + "\n" + unpack(html)
    for b in re.findall(r"atob\(\s*[\"']([A-Za-z0-9+/=]{20,})[\"']", text):
        try:
            text += "\n" + base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "ignore")
        except Exception:
            pass
    text = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), text)
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)
    return text.replace("&amp;", "&").replace("\\/", "/")


def find_media(url, referer=None, depth=0, seen=None):
    """Fallback: open the embed page like a browser and collect real video links hidden inside it."""
    seen = seen if seen is not None else set()
    if url in seen or depth > 3:
        return []
    seen.add(url)
    status, html = page_get(url, referer)
    if status >= 400 and depth == 0:
        raise RuntimeError("the site blocked the server (HTTP %d)" % status)
    text = expand(html)
    found = [u for u in MEDIA.findall(text)]
    for m in SRC_TAG.findall(html) + [a or b for a, b in OG_VIDEO.findall(html)]:
        m = urljoin(url, m.replace("&amp;", "&"))
        if m.startswith("http") and not urlparse(m).path.lower().endswith(BAD_EXT):
            found.append(m)
    for rel in re.findall(r"[\"'(]([^\"'()\s]+\.(?:m3u8|mp4)(?:\?[^\"'()\s]*)?)[\"')]", text, re.I):
        if not rel.lower().startswith("http"):
            found.append(urljoin(url, rel))
    for k in KEYED.findall(text):
        k = re.sub(r"^function/\d+/", "", k).rstrip("/")
        path = urlparse(k).path.lower()
        if not path.endswith(BAD_EXT) and re.search(r"\.(?:mp4|m3u8|webm|mov)|get_file|/video|/stream|/media", k, re.I):
            found.append(k)
    found = [u for u in dict.fromkeys(found) if url_is_safe(u)]
    found.sort(key=lambda u: 0 if ".m3u8" in u.lower() else (1 if ".mp4" in u.lower() else 2))
    if found:
        return [(u, url) for u in found[:4]]
    for src in (re.findall(r"<iframe[^>]+(?:data-src|src)=[\"']([^\"']+)", html, re.I) + [e.replace("\\/", "/") for e in EMBED_KEY.findall(text)])[:6]:
        src = urljoin(url, src)
        if src.startswith("http") and url_is_safe(src):
            try:
                r = find_media(src, url, depth + 1, seen)
                if r:
                    return r
            except Exception:
                pass
    return []


# ---------- X (Twitter): ask FxTwitter, then VxTwitter (no login needed), then yt-dlp ----------
# These are third-party services: the tweet link is sent to them. They can change or stop working at any time.
X_TWEET = re.compile(r"(?:^|\.)(?:x|twitter)\.com/(?:i/web|i|[^/?#]+)/status(?:es)?/(\d+)", re.I)
X_USER = re.compile(r"(?:^|\.)(?:x|twitter)\.com/([^/?#]+)/status", re.I)


def is_x(url):
    host = (urlparse(url).hostname or "").lower()
    return host in ("x.com", "twitter.com") or host.endswith((".x.com", ".twitter.com"))


def x_all(url):
    """Every video / gif of a post (and of the post it quotes): list of (video_url, title, thumbnail, duration). mp4 first, HLS (.m3u8) after."""
    m = X_TWEET.search((urlparse(url).hostname or "") + urlparse(url).path)
    if not m:
        raise RuntimeError("not a tweet link")
    tid = m.group(1)
    mu = X_USER.search((urlparse(url).hostname or "") + urlparse(url).path)
    user = mu.group(1) if mu and mu.group(1) not in ("i", "web") else "i"
    last = "no lookup service answered"
    for api in ("https://api.fxtwitter.com/%s/status/%s", "https://api.vxtwitter.com/%s/status/%s"):
        try:
            code, text = page_get(api % (user, tid))
            if code >= 400 or not text:
                last = "lookup service answered HTTP %s" % code
                continue
            data = json.loads(text)
        except Exception as e:
            last = str(e)[:100]
            continue
        cands = []
        tw = data.get("tweet") or {}
        if (data.get("possibly_sensitive") or tw.get("possibly_sensitive") or adult_text((tw.get("text") or "") + " " + (data.get("text") or ""))) and not adult_allowed():
            raise AdultBlocked("sensitive post")
        if tw:  # FxTwitter
            for t in (tw, tw.get("quote") or {}):
                med = t.get("media") or {}
                for v in (med.get("videos") or []):
                    cands.append((v.get("url"), (t.get("text") or "")[:90], v.get("thumbnail_url"), v.get("duration")))
                    for f in (v.get("formats") or []):
                        if isinstance(f, dict) and f.get("url"):
                            cands.append((f.get("url"), (t.get("text") or "")[:90], v.get("thumbnail_url"), v.get("duration")))
                for v in (med.get("all") or []):
                    if v.get("type") in ("video", "gif"):
                        cands.append((v.get("url"), (t.get("text") or "")[:90], v.get("thumbnail_url"), v.get("duration")))
        else:  # VxTwitter
            for v in (data.get("media_extended") or []):
                if v.get("type") in ("video", "gif"):
                    cands.append((v.get("url"), (data.get("text") or "")[:90], v.get("thumbnail_url"), (v.get("duration_millis") or 0) / 1000 or None))
        out, seen = [], set()
        for u, title, thumb, dur in cands:
            if u and u not in seen and urlparse(u).hostname and urlparse(u).hostname.endswith("twimg.com"):   # only Twitter's own video servers
                seen.add(u)
                out.append((u, title or "X video", thumb, dur))
        out.sort(key=lambda c: 1 if ".m3u8" in c[0].lower() else 0)
        if out:
            return out
        last = "this post has no video (or X hides it from the lookup services)"
    raise RuntimeError(last)


def x_lookup(url):
    """Return (video_url, title, thumbnail, duration) for the first video of a tweet, or raise."""
    return x_all(url)[0]


def download_direct(url, vid, referer="https://x.com/"):
    import urllib.request
    handlers = [urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})] if PROXY else []
    h = {"User-Agent": UA, "Referer": referer}
    ck = cookie_header(url)
    if ck:
        h["Cookie"] = ck
    p = urlparse(referer)
    if p.scheme and p.netloc:
        h["Origin"] = p.scheme + "://" + p.netloc
    r = urllib.request.build_opener(*handlers).open(urllib.request.Request(url, headers=h), timeout=30)
    if not url_is_safe(r.geturl()):
        raise RuntimeError("blocked redirect")
    ctype = (r.headers.get_content_type() or "").lower()
    if not (ctype.startswith("video/") or ctype in ("application/octet-stream", "application/mp4", "binary/octet-stream")):
        raise RuntimeError("link is not a video file (%s)" % ctype)
    path = os.path.join(CACHE, vid + ".mp4")
    total, limit = 0, MAX_MB * 1024 * 1024
    try:
        with open(path, "wb") as f:
            while True:
                chunk = r.read(512 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    raise RuntimeError("video is bigger than the %d MB limit" % MAX_MB)
                f.write(chunk)
    except Exception:
        if os.path.exists(path):
            os.remove(path)
        raise
    return path


def x_download(url, vid):
    """Saves the first video that works. Plain mp4 files are fetched directly; HLS playlists (amplify_video ... .m3u8: separate picture + sound) go through yt-dlp/ffmpeg."""
    cands = x_all(url)
    err = None
    for i, (u, title, thumb, dur) in enumerate(cands):
        drop(vid)
        try:
            if ".m3u8" in u.lower():
                run_ydl(u, vid, {"Referer": "https://x.com/", "Origin": "https://x.com"})
            else:
                download_direct(u, vid)
        except (AdultBlocked, MinorBlocked):
            raise
        except Exception as e:
            err = e
            continue
        rest = [(c[0], "https://x.com/", c[3]) for j, c in enumerate(cands) if j != i][:5]
        return {"title": title, "thumbnail": thumb, "duration": dur, "extractor_key": "Twitter", "_alts": rest}
    raise err or RuntimeError("no video could be saved")


AD_WORDS = re.compile(r"preview|trailer|teaser|promo|banner|sample|advert|/ads?/|[._/-]ads?[._/-]|vast|pre-?roll|intro|thumb|loop|short", re.I)


def probe_duration(src, referer=None):
    """Length in seconds of a video file or link (needs ffprobe), or None when it cannot be measured."""
    exe = shutil.which("ffprobe")
    if not exe:
        return None
    cmd = [exe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0"]
    if src.startswith("http"):
        cmd += ["-protocol_whitelist", "http,https,tcp,tls,crypto", "-headers",
                "User-Agent: %s\r\n%s" % (UA, ("Referer: %s\r\n" % referer) if referer else "")]
    try:
        out = subprocess.run(cmd + [src], capture_output=True, text=True, timeout=25,
                             creationflags=0x08000000 if os.name == "nt" else 0).stdout.strip().splitlines()
        return float(out[0]) if out and out[0] not in ("", "N/A") else None
    except Exception:
        return None


def rank_candidates(cands, with_dur=False):
    """A page often holds an ad, a preview or a trailer next to the real video. Longest video first,
    and links that look like ads/previews go last."""
    cands = [c for c in cands if not (BLOCKED and is_blocked(c[0]))][:6]
    if not cands:
        return []
    with ThreadPoolExecutor(max_workers=len(cands)) as ex:
        durs = list(ex.map(lambda c: probe_duration(c[0], c[1]), cands))
    scored = [(c, d) for c, d in zip(cands, durs)]
    scored.sort(key=lambda cd: (-(cd[1] or 0), 1 if AD_WORDS.search(cd[0][0]) else 0))
    return [(c, d) for c, d in scored] if with_dur else [c for c, d in scored]


def grab_candidate(direct, ref, vid):
    p = urlparse(ref)
    if ".m3u8" not in direct.lower():
        try:
            download_direct(direct, vid, ref)
            return {"title": (urlparse(ref).path.strip("/").split("/")[-1] or "video").replace("-", " ")[:80],
                    "thumbnail": None, "duration": None, "extractor_key": "Direct"}
        except Exception:
            drop(vid)
    return run_ydl(direct, vid, {"Referer": ref, "Origin": p.scheme + "://" + p.netloc})


# =====================  Fallback: third-party downloader websites (best effort)  =====================
# When yt-dlp and the built-in readers fail, the link is sent to a public downloader website that handles that platform
# (SnapGram, TwitterVideoDownloader, FDown, SnapTik, TeraBoxDownloaders, SSYouTube). The app opens the site's page like a
# browser, fills in its own form, reads the result page and saves the first real video file it finds.
# These are other people's websites: they can change, add captchas or stop working at any time. Nothing here is guaranteed.
# 18+ links are never sent to them. Turn the whole fallback off with RELAY_FALLBACK=0.
RELAY_ON = os.environ.get("RELAY_FALLBACK", "1") != "0"
RELAY_SITES = (
    {"name": "SnapGram", "page": "https://www.snapgram.io/instagram-video-downloader/", "hosts": ("instagram.com", "instagr.am")},
    {"name": "TwitterVideoDownloader", "page": "https://twittervideodownloader.com/en/", "hosts": ("twitter.com", "x.com")},
    {"name": "FDown", "page": "https://fdown.net/", "hosts": ("facebook.com", "fb.watch", "fb.com", "fb.me")},
    {"name": "SnapTik", "page": "https://snaptik.fi/en", "hosts": ("tiktok.com",)},
    {"name": "TeraBoxDownloaders", "page": "https://teraboxdownloaders.com/", "hosts": ("terabox.com", "terabox.app", "1024terabox.com", "1024tera.com", "teraboxapp.com", "teraboxlink.com", "terafileshare.com")},
    {"name": "SSYouTube", "page": "https://en.ssyoutube.com/1ab/", "hosts": ("youtube.com", "youtu.be")},
)
_FORM_RE = re.compile(r"<form\b([^>]*)>(.*?)</form>", re.I | re.S)
_INPUT_RE = re.compile(r"<input\b([^>]*)>", re.I | re.S)
_ATTR_RE = re.compile(r"([\w:-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))")
_URL_FIELDS = ("url", "urlz", "link", "q", "id", "video", "videourl", "video_url", "u", "query", "input", "text")
_A_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.I | re.S)


def _attrs(s):
    return {m.group(1).lower(): (m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4) or "")) for m in _ATTR_RE.finditer(s)}


def _relay_http():
    """Returns (get, post) functions that keep cookies between calls: (status, text, final_url)."""
    h0 = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9", "Accept": "text/html,application/json,*/*;q=0.8"}
    cffi = get_cffi()
    if cffi:
        s = cffi.Session(impersonate="chrome")
        kw = {"proxies": {"http": PROXY, "https": PROXY}} if PROXY else {}

        def get(u, ref=None):
            r = s.get(u, headers=dict(h0, **({"Referer": ref, "Origin": "{0.scheme}://{0.netloc}".format(urlparse(ref))} if ref else {})), timeout=25, **kw)
            return r.status_code, r.text, str(r.url)

        def post(u, data, ref=None):
            r = s.post(u, data=data, headers=dict(h0, **({"Referer": ref, "Origin": "{0.scheme}://{0.netloc}".format(urlparse(ref))} if ref else {})), timeout=25, **kw)
            return r.status_code, r.text, str(r.url)
        return get, post
    import urllib.request, urllib.parse, urllib.error, http.cookiejar
    handlers = [urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())] + ([urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})] if PROXY else [])
    op = urllib.request.build_opener(*handlers)

    def _do(req):
        try:
            r = op.open(req, timeout=25)
            return r.status, r.read(1500000).decode("utf-8", "ignore"), r.geturl()
        except urllib.error.HTTPError as e:
            return e.code, "", req.full_url

    def get(u, ref=None):
        return _do(urllib.request.Request(u, headers=dict(h0, **({"Referer": ref} if ref else {}))))

    def post(u, data, ref=None):
        return _do(urllib.request.Request(u, data=urllib.parse.urlencode(data).encode(), headers=dict(h0, **({"Referer": ref} if ref else {}))))
    return get, post


def _relay_form(html, page_url, target):
    """(method, action, fields) of the form on the page that takes a link, with the link already filled in. None if no such form."""
    best = None
    for fm in _FORM_RE.finditer(html):
        fa = _attrs(fm.group(1))
        fields, slot = {}, None
        for im in _INPUT_RE.finditer(fm.group(2)):
            a = _attrs(im.group(1))
            name, typ = a.get("name"), (a.get("type") or "text").lower()
            if not name or typ in ("submit", "button", "image", "file", "radio"):
                continue
            if typ in ("text", "url", "search") or name.lower() in _URL_FIELDS:
                if slot is None or name.lower() in _URL_FIELDS:
                    slot = name
                fields[name] = ""
            else:
                fields[name] = a.get("value", "")
        if slot:
            fields[slot] = target
            action = urljoin(page_url, (fa.get("action") or "").replace("&amp;", "&") or page_url)
            cand = ((fa.get("method") or "post").upper(), action, fields)
            if best is None or slot.lower() in _URL_FIELDS:
                best = cand
                if slot.lower() in _URL_FIELDS:
                    break
    return best


def _relay_links(text, base):
    """Video file links found in a result page / JSON answer, most likely first."""
    text = expand(text)
    cands = [u for u in MEDIA.findall(text)]
    for am in _A_RE.finditer(text):
        a = _attrs(am.group(1))
        href = (a.get("href") or "").replace("&amp;", "&")
        label = re.sub(r"<[^>]+>", " ", am.group(2)).lower() + " " + (a.get("class") or "").lower() + " " + (a.get("download") or "")
        if href and not href.startswith(("#", "javascript:", "mailto:")) and re.search(r"download|\.mp4|hd|sd|video|dl\b", label + " " + href.lower()):
            cands.append(urljoin(base, href))
    out = []
    for u in dict.fromkeys(u.replace("\\/", "/") for u in cands):
        path = urlparse(u).path.lower()
        if not u.startswith("http") or path.endswith(BAD_EXT) or AD_WORDS.search(u) and ".mp4" not in u.lower():
            continue
        if urlparse(u).hostname == urlparse(base).hostname and not re.search(r"\.(mp4|mov|webm|m4v)|download|dl", u, re.I):
            continue
        out.append(u)
    out.sort(key=lambda u: (0 if re.search(r"\.mp4", u, re.I) else 1, 0 if re.search(r"hd|1080|720", u, re.I) else 1))
    return out[:6]


def gallery_fetch(url, vid):
    """Extra engine: gallery-dl (many sites yt-dlp does not know: image/video boards, social sites, galleries). Saves the biggest video file it gets, or returns None."""
    try:
        import gallery_dl.config as gc, gallery_dl.job as gj
    except Exception:
        return None
    tmp = tempfile.mkdtemp(prefix="gdl", dir=CACHE)
    box = {}

    def work():
        try:
            gc.clear()
            gc.set((), "base-directory", tmp)
            gc.set((), "directory", [])
            gc.set((), "filename", "{id|filename}.{extension}")
            gc.set(("extractor",), "timeout", 25.0)
            gc.set(("downloader",), "timeout", 30.0)
            gc.set(("downloader",), "filesize-max", MAX_MB * 1024 * 1024)
            if PROXY:
                gc.set(("extractor",), "proxy", PROXY)
            if os.path.exists(COOKIES) and use_cookies_for((urlparse(url).hostname or "").lower()):
                gc.set(("extractor",), "cookies", COOKIES)
            gj.DownloadJob(url).run()
        except BaseException as e:
            box["err"] = e
    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(90)
    try:
        if t.is_alive():
            return None
        found = [f for f in glob.glob(os.path.join(tmp, "**", "*"), recursive=True)
                 if os.path.isfile(f) and f.lower().rsplit(".", 1)[-1] in ("mp4", "webm", "mkv", "mov", "m4v", "m4a", "mp3")]
        if not found:
            return None
        best = max(found, key=os.path.getsize)
        if os.path.getsize(best) > MAX_MB * 1024 * 1024:
            return None
        name = os.path.splitext(os.path.basename(best))[0]
        if minor_text(name):
            raise MinorBlocked()
        shutil.move(best, os.path.join(CACHE, vid + "." + best.lower().rsplit(".", 1)[-1]))
        return {"title": name[:80] or "video", "thumbnail": None, "duration": None, "extractor_key": "GalleryDL"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def snapgram_api(url, vid):
    """Instagram: the same request the SnapGram website makes (api.sssgram.com). Returns an info dict or None."""
    import urllib.parse, random, string
    if adult_url(url):
        return None
    sid = "common_%s_%d" % ("".join(random.choices(string.ascii_letters, k=10)), int(time.time() * 1000))
    api = "https://api.sssgram.com/st-tik/ins/dl?" + urllib.parse.urlencode({"url": url, "sessionid": sid, "hostname": "www.snapgram.io"})
    get, _post = _relay_http()
    st, txt, _fin = get(api, "https://www.snapgram.io/")
    if st >= 400 or not txt:
        return None
    for link in _relay_links(txt, "https://www.snapgram.io/")[:5]:
        if not url_is_safe(link):
            continue
        drop(vid)
        try:
            download_direct(link, vid, "https://www.snapgram.io/")
        except Exception:
            drop(vid)
            continue
        return {"title": (urlparse(url).path.strip("/").split("/")[-1] or "instagram").replace("-", " ")[:80],
                "thumbnail": None, "duration": None, "extractor_key": "Relay-SnapGram"}
    return None


def relay_fetch(url, vid):
    """Try every downloader website that handles this platform. Returns an info dict (file saved as CACHE/vid.*) or None."""
    host = (urlparse(url).hostname or "").lower()
    sites = [s for s in RELAY_SITES if any(host == d or host.endswith("." + d) for d in s["hosts"])]
    if not (RELAY_ON and sites) or adult_url(url):
        return None
    deadline = time.time() + 75
    get, post = _relay_http()
    for site in sites:
        if time.time() > deadline:
            break
        try:
            st, html, final = get(site["page"])
            if st >= 400 or not html:
                continue
            form = _relay_form(html, final, url)
            texts = []
            if form:
                method, action, fields = form
                if not action.startswith("https://") or not url_is_safe(action):
                    continue
                if method == "GET":
                    import urllib.parse
                    st2, t2, fin2 = get(action + ("&" if "?" in action else "?") + urllib.parse.urlencode(fields), final)
                else:
                    st2, t2, fin2 = post(action, fields, final)
                texts.append((t2, fin2))
            for t, base in texts:
                for link in _relay_links(t, base):
                    if not url_is_safe(link) or (BLOCKED and is_blocked(link)):
                        continue
                    drop(vid)
                    try:
                        if ".m3u8" in link.lower():
                            run_ydl(link, vid, {"Referer": site["page"]})
                        else:
                            download_direct(link, vid, site["page"])
                    except Exception:
                        drop(vid)
                        continue
                    tm = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
                    return {"title": (urlparse(url).path.strip("/").split("/")[-1] or "video").replace("-", " ")[:80],
                            "thumbnail": None, "duration": None, "extractor_key": "Relay-" + site["name"]}
        except (AdultBlocked, MinorBlocked):
            raise
        except Exception:
            drop(vid)
            continue
    return None


QUALITIES = ("best", "2160", "1440", "1080", "720", "480", "360", "240", "144", "audio")


def pick_quality(q):
    q = str(q or "").strip().lower()
    return q if q in QUALITIES else "1080"


def build_format(q, has_ffmpeg):
    """yt-dlp format string for the quality the user chose (a height limit; it never upscales)."""
    q = pick_quality(q)
    if q == "audio":
        return "ba[ext=m4a]/ba/b"
    h = "" if q == "best" else "[height<=%s]" % q
    if not has_ffmpeg:  # no ffmpeg (Android): only ready-made single files
        return "b%s[ext=mp4]/b%s/b[ext=mp4]/b" % (h, h)
    if q == "best":     # true best (4K needs VP9/AV1, so do not force mp4 here)
        return "bv*+ba/b"
    if int(q) > 1080:   # 1440p / 4K only exist as VP9/AV1 (not mp4)
        return "bv*[height<=%s]+ba/b[height<=%s]/bv*+ba/b" % (q, q)
    # Order matters: a separate best video + best audio (full 1080p) comes BEFORE any ready-made single file, because on YouTube
    # the ready-made mp4 files are only 360p / 720p. mp4/m4a is preferred (plays everywhere), then any codec (VP9 / AV1) at the same height.
    return ("bv*%(h)s[ext=mp4]+ba[ext=m4a]/bv*%(h)s+ba/b%(h)s[ext=mp4]/b%(h)s/"
            "bv*+ba/b") % {"h": h}


def _ydl(url, vid, headers=None, yt_clients=None, quality="1080", fmt=None):
    base_filter = ytdlp().utils.match_filter_func("!is_live & duration<=?%d" % (MAX_MINUTES * 60))

    def mf(info, *, incomplete=False):
        if minor_info(info):
            raise MinorBlocked("info")
        why = adult_reason(info)
        if why and not adult_allowed():
            raise AdultBlocked(why)
        return base_filter(info, incomplete=incomplete)

    opts = {
        "outtmpl": os.path.join(CACHE, vid + ".%(ext)s"),
        "format": build_format(quality, bool(shutil.which("ffmpeg"))),
        "merge_output_format": "mp4",
        "noplaylist": True,
        "playlistend": 1,  # a page with several videos: never download them all
        "match_filter": mf,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 30,
        "retries": 3,
        "concurrent_fragment_downloads": 16,
        "max_filesize": MAX_MB * 1024 * 1024,
        "http_headers": {"User-Agent": UA, **(headers or {})},
    }
    if get_cffi():  # look like a real Chrome browser so Cloudflare lets us in
        try:
            from yt_dlp.networking.impersonate import ImpersonateTarget
            opts["impersonate"] = ImpersonateTarget("chrome")
        except Exception:
            pass
        opts["extractor_args"] = {"generic": {"impersonate": [""]}}
    if PROXY:
        opts["proxy"] = PROXY
    # YouTube needs a JavaScript runtime (deno) to solve its "n challenge", otherwise: "Requested format is not available"
    _deno = shutil.which("deno")
    if _deno:
        opts["js_runtimes"] = {"deno": {"path": _deno}}
    opts["remote_components"] = ["ejs:github"]  # fallback: fetch the challenge solver if the bundled one is missing/outdated
    if not shutil.which("ffmpeg"):  # no ffmpeg (Android build): nothing to merge
        opts.pop("merge_output_format", None)
    elif pick_quality(quality) == "audio":  # audio only: make an MP3
        opts.pop("merge_output_format", None)
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    host = (urlparse(url).hostname or "").lower()
    if yt_clients:  # YouTube: ask through a different "app" identity (some are not blocked on server IPs)
        opts.setdefault("extractor_args", {})["youtube"] = {"player_client": yt_clients}
    if use_cookies_for(host):  # EXE/APK: your cookies for every site (yt-dlp only sends each cookie to its own site); server: login sites only
        opts["cookiefile"] = COOKIES
    if os.environ.get("QJS_PATH"):  # phone: no deno, use the bundled QuickJS to solve YouTube's JavaScript puzzle
        opts["js_runtimes"] = {"quickjs": {"path": os.environ["QJS_PATH"]}}
    if fmt:  # last-resort format (any ready-made file)
        opts["format"] = fmt
        opts.pop("postprocessors", None)
    br = os.environ.get("COOKIES_BROWSER", "").strip().lower()  # Windows: use the login of Firefox / Edge / Chrome (file browser.txt)
    if br and "cookiefile" not in opts and any(d in host for d in ("instagram.com", "twitter.com", "x.com", "youtube.com", "youtu.be", "facebook.com", "fb.watch", "reddit.com", "redd.it")):
        opts["cookiesfrombrowser"] = (br,)
    with ytdlp().YoutubeDL(opts) as y:
        return y.extract_info(url, download=True)


YT_BLOCKED = re.compile(r"429|too many requests|sign in|not a bot|confirm you|forbidden|403|unavailable|blocked|po.?token|format|reload|page needs|unable to extract|player|challenge|nsig|signature|javascript|runtime", re.I)


def run_ydl(url, vid, headers=None, quality="1080"):
    host = (urlparse(url).hostname or "").lower()
    if not any(d in host for d in ("youtube.com", "youtu.be", "youtube-nocookie.com")):
        return _ydl(url, vid, headers, None, quality)
    url = re.sub(r"([?&])si=[^&#]*&?", r"\1", url).rstrip("?&")  # drop the share-tracking part
    last = None
    # on a phone there is no JavaScript engine (deno): start with the client identities that do not need one
    order = ([None, ["android_vr"], ["web_safari"], ["tv"], ["mweb"]] if (ANDROID and os.environ.get("QJS_PATH")) else
             [["android_vr"], ["web_safari"], ["tv"], ["mweb"], None] if ANDROID
             else [None, ["tv", "web_safari"], ["android_vr"], ["web_embedded", "mweb"]])
    for clients in order:
        try:
            try:
                return _ydl(url, vid, headers, clients, quality)
            except Exception as e0:
                if re.search(r"format is not available|requested format|no video formats", str(e0), re.I) and pick_quality(quality) != "audio":
                    drop(vid)
                    return _ydl(url, vid, headers, clients, quality, fmt=("b/bv*+ba/best" if shutil.which("ffmpeg") else "b[ext=mp4]/b"))  # any ready-made file, any quality
                raise
        except Exception as e:
            last = e
            drop(vid)
            if not (ANDROID or YT_BLOCKED.search(str(e))):
                break  # a different problem (deleted video, too long ...): other identities will not help
    raise last


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/manifest.webmanifest")
def manifest():
    return send_from_directory(app.static_folder, "manifest.webmanifest", mimetype="application/manifest+json")


@app.route("/sw.js")
def service_worker():
    r = send_from_directory(app.static_folder, "sw.js", mimetype="application/javascript")
    r.headers["Service-Worker-Allowed"] = "/"
    return r


@app.route("/icons/<path:name>")
def icons(name):
    r = send_from_directory(os.path.join(app.static_folder, "icons"), name)
    r.headers["Cache-Control"] = "public, max-age=86400"
    return r


# ---------- desktop app: close the server when nobody uses it any more ----------
LAST_PING = [0.0]


@app.route("/api/ping")
def ping():
    LAST_PING[0] = time.time()
    return "ok"


def _watchdog(idle):
    start = time.time()
    while True:
        time.sleep(10)
        lp = LAST_PING[0] or start
        if time.time() - lp > idle:
            os._exit(0)


if os.environ.get("DESKTOP_IDLE_EXIT"):
    threading.Thread(target=_watchdog, args=(int(os.environ["DESKTOP_IDLE_EXIT"]),), daemon=True).start()


@app.route("/health")
def health():
    return "ok"


@app.route("/api/diag")
def diag():
    return jsonify(yt_dlp=ytdlp().version.__version__, deno=bool(shutil.which("deno")),
                   ffmpeg=bool(shutil.which("ffmpeg")), cookies=os.path.exists(COOKIES), android=ANDROID)


@app.errorhandler(Exception)
def on_error(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return e
    app.logger.exception("unhandled error")
    return jsonify(error="Server error: " + re.sub(r"\s+", " ", str(e))[:160]), 500


@app.route("/api/status")
def status():
    return jsonify(need=bool(PASSWORD), ok=bool(session.get("ok")) or not PASSWORD, contact=CONTACT,
                   blocked=BLOCKED_NAMES, max_mb=MAX_MB, edition=("adult" if ADULT_EDITION else ""), email_required=AUTH_ON, google=GOOGLE_ON, ffmpeg=bool(shutil.which("ffmpeg")),
                   js=bool(os.environ.get("QJS_PATH") or shutil.which("deno") or shutil.which("node")), stats=bool(TEL_URL))


@app.route("/api/login", methods=["POST"])
def login():
    if not PASSWORD:
        return jsonify(ok=True)
    if not rate_ok("login"):
        return jsonify(error="Too many tries. Wait a few minutes."), 429
    given = str((request.get_json(silent=True) or {}).get("password", ""))
    if hmac.compare_digest(given.encode(), PASSWORD.encode()):
        session.permanent = True
        session["ok"] = True
        return jsonify(ok=True)
    return jsonify(error="Wrong password"), 403


def best_title(info):
    """The title written on the video / audio. Some sites give a useless title ("Video by name", an id); then the
    first line of the caption is used instead. Never a made-up name."""
    t = clean_title(info.get("title") or info.get("fulltitle"))
    desc = str(info.get("description") or "")
    useless = (t == "video" or re.match(r"^(?:video|reel|photo|post|clip)\b.*\bby\b", t, re.I) or re.fullmatch(r"[A-Za-z0-9_\-]{6,}", t) or t.lower().startswith(("untitled", "playlist")))
    if useless and desc.strip():
        first = next((ln.strip() for ln in desc.splitlines() if ln.strip()), "")
        if first:
            return clean_title(first)
    return t


def probe_size(path):
    """(width, height) of the first video stream, or (None, None)."""
    exe = shutil.which("ffprobe")
    if not exe:
        return None, None
    try:
        out = subprocess.run([exe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path],
                             capture_output=True, text=True, timeout=25,
                             creationflags=0x08000000 if os.name == "nt" else 0).stdout.strip().splitlines()
        w, h = out[0].split("x")[:2]
        return int(w), int(h)
    except Exception:
        return None, None


def enhance_to_1080(path, duration=None):
    """Low-quality result (e.g. 360p / 480p / 720p)? Re-render it at 1080p: high-quality Lanczos upscale + gentle
    de-noise + sharpening (ffmpeg). This makes the picture bigger and cleaner, it cannot invent real detail like an AI
    model would. Returns (new_path, new_height); on any problem the original file is kept."""
    exe = shutil.which("ffmpeg")
    if not exe or not path or not os.path.exists(path):
        return path, None
    w, h = probe_size(path)
    if not w or not h:
        return path, None
    short = min(w, h)
    if short >= 1080:
        return path, None
    if duration and duration > ENHANCE_MAX_MIN * 60:
        return path, None
    scale = "scale=-2:1080:flags=lanczos" if w >= h else "scale=1080:-2:flags=lanczos"   # 1080p for landscape and for vertical clips
    vf = "hqdn3d=1.2:1.2:4:4," + scale + ",unsharp=5:5:0.7:3:3:0.3,format=yuv420p"
    out = os.path.splitext(path)[0] + ".hd.mp4"
    cmd = [exe, "-y", "-v", "error", "-nostdin", "-i", path, "-map", "0:v:0", "-map", "0:a?", "-vf", vf,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "copy" if path.lower().endswith((".mp4", ".m4v", ".mov")) else "aac",
           "-movflags", "+faststart", out]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1500, creationflags=0x08000000 if os.name == "nt" else 0)
        if r.returncode != 0 or not os.path.exists(out) or os.path.getsize(out) == 0:   # e.g. audio codec cannot go into mp4: retry with AAC
            cmd[cmd.index("-c:a") + 1] = "aac"
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=1500, creationflags=0x08000000 if os.name == "nt" else 0)
        if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0:
            try: os.remove(path)
            except OSError: pass
            return out, (1080 if w >= h else h * 1080 // w)
    except Exception:
        pass
    try:
        if os.path.exists(out): os.remove(out)
    except OSError:
        pass
    return path, None


def build_meta(info, host=""):
    """Everything the page can show in the FULL INFO panel (all taken from what the site told us, nothing invented)."""
    info = info if isinstance(info, dict) else {}

    def txt(k, n=200):
        v = info.get(k)
        return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(v)).strip()[:n] if v not in (None, "") else ""

    def num(k):
        try:
            v = info.get(k)
            return int(v) if v is not None else None
        except Exception:
            return None
    date = txt("upload_date", 8)
    if re.fullmatch(r"\d{8}", date):
        date = "%s-%s-%s" % (date[:4], date[4:6], date[6:])
    else:
        date = ""
    tags = [str(t)[:30] for t in (info.get("tags") or [])[:10]] if isinstance(info.get("tags"), list) else []
    return {"site": host or txt("extractor_key", 40), "uploader": txt("uploader", 80) or txt("channel", 80), "channel": txt("channel", 80),
            "date": date, "views": num("view_count"), "likes": num("like_count"), "comments": num("comment_count"),
            "description": txt("description", 700), "page": txt("webpage_url", 500), "id": txt("id", 60),
            "fps": info.get("fps") if isinstance(info.get("fps"), (int, float)) else None,
            "vcodec": txt("vcodec", 30) if txt("vcodec", 30) != "none" else "", "acodec": txt("acodec", 30) if txt("acodec", 30) != "none" else "",
            "width": num("width"), "height": num("height"), "tags": tags, "categories": [str(c)[:30] for c in (info.get("categories") or [])[:5]] if isinstance(info.get("categories"), list) else []}


def reply(vid, info, alts, host="", quality="", enhance=False, extra=None, private=None):
    found = [f for f in glob.glob(os.path.join(CACHE, vid + ".*")) if not f.endswith((".part", ".ytdl"))]
    if not found:
        drop(vid)
        return jsonify(error="Video file not found (it may be too large - limit %d MB)." % MAX_MB), 400
    path = max(found, key=os.path.getsize)
    title = best_title(info)
    mine = info.get("duration") or probe_duration(path)
    enhanced = False
    new_h = None
    if enhance and path.lower().rsplit(".", 1)[-1] not in ("mp3", "m4a", "opus", "ogg", "wav", "gif"):
        path, new_h = enhance_to_1080(path, mine)
        enhanced = bool(new_h)
    others = []
    for i, (u, r, d) in enumerate(alts[:6]):  # other videos found on the same page (not the one we are returning)
        if mine and d and abs(d - mine) < 2:
            continue
        others.append({"n": i, "dur": d})
    meta = build_meta(info, host)
    with lock:
        files[vid] = {"path": path, "title": title, "ts": time.time(), "alts": alts[:6], "host": host, "meta": meta, **(private or {})}
    track("fetch_ok", host)
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    is_audio = ext in ("mp3", "m4a", "opus", "ogg", "wav")
    payload = dict(id=vid, url="/media/" + vid, title=title, thumbnail=info.get("thumbnail"),
                   duration=mine, size=os.path.getsize(path), others=others,
                   height=None if is_audio else (new_h or info.get("height")), ext=ext, audio=is_audio, asked=quality,
                   enhanced=enhanced, meta=meta)
    payload.update(extra or {})
    return jsonify(**payload)


@app.route("/api/auth/status")
def auth_status():
    return jsonify(required=AUTH_ON, ok=auth_ok(), email=auth_email() or "",
                   email_login=EMAIL_ON, google_client_id=GOOGLE_CLIENT_ID if GOOGLE_ON else "")


@app.route("/api/auth/start", methods=["POST"])
def auth_start():
    if not EMAIL_ON:
        return jsonify(error="E-mail verification is not turned on."), 400
    if not rate_ok("auth"):
        return jsonify(error="Too many requests. Please wait a few minutes."), 429
    body = request.get_json(silent=True) or {}
    code, d = _worker_post("/auth/start", {"email": str(body.get("email") or "")[:254]})
    return jsonify(d), code


@app.route("/api/auth/verify", methods=["POST"])
def auth_verify():
    if not EMAIL_ON:
        return jsonify(error="E-mail verification is not turned on."), 400
    if not rate_ok("auth"):
        return jsonify(error="Too many requests. Please wait a few minutes."), 429
    body = request.get_json(silent=True) or {}
    code, d = _worker_post("/auth/verify", {"email": str(body.get("email") or "")[:254], "code": str(body.get("code") or "")[:12]})
    return jsonify(d), code


@app.route("/api/auth/google", methods=["POST"])
def auth_google():
    """Check the Google ID token with Google, then give the page our own signed token (same format as the e-mail login)."""
    if not GOOGLE_ON:
        return jsonify(error="Google login is not turned on."), 400
    if not rate_ok("auth"):
        return jsonify(error="Too many requests. Please wait a few minutes."), 429
    import urllib.request, urllib.parse, urllib.error
    cred = str((request.get_json(silent=True) or {}).get("credential") or "")[:4096]
    if not cred:
        return jsonify(error="No Google credential received."), 400
    try:
        with urllib.request.urlopen("https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": cred}), timeout=15) as r:
            info = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError:
        return jsonify(error="Google did not accept this login. Try again."), 401
    except Exception:
        return jsonify(error="Could not reach Google. Check your internet and try again."), 502
    email = str(info.get("email") or "").lower()
    ok = (info.get("aud") in (GOOGLE_CLIENT_ID, GOOGLE_ANDROID_ID) and str(info.get("email_verified")).lower() == "true"
          and info.get("iss") in ("accounts.google.com", "https://accounts.google.com")
          and int(info.get("exp") or 0) > time.time() and email and "|" not in email)
    if not ok:
        return jsonify(error="This Google login is not valid for this site."), 401
    exp = int((time.time() + 30 * 24 * 3600) * 1000)
    track("google_login", "google")
    return jsonify(ok=True, token=email + "|" + str(exp) + "|" + _sign(LOCAL_KEY, email, exp), email=email,
                   name=str(info.get("name") or "")[:80], picture=str(info.get("picture") or "")[:300])


# =====================  Terabox share links (ANY file type: video, audio, zip, pdf, apk ...)  =====================
# Terabox has no yt-dlp extractor, so the app talks to the public share API itself.
# Optional: TERABOX_COOKIE (the value of the "ndus" cookie of a free Terabox account) - Terabox often asks for a login
# before it hands out the real download link, and always blocks some data-centre IPs.
TB_NAMES = {"terabox", "teraboxapp", "1024terabox", "1024tera", "teraboxlink", "terafileshare", "terasharefile", "terasharelink",
            "freeterabox", "4funbox", "mirrobox", "nephobox", "momerybox", "tibibox", "gibibox", "dubox", "teraboxshare"}
TB_API_HOSTS = ("www.terabox.com", "www.terabox.app", "www.1024terabox.com", "www.1024tera.com", "www.teraboxapp.com")
TB_VIDEO_EXT = {"mp4", "mkv", "webm", "mov", "avi", "m4v", "flv", "3gp", "ts", "wmv", "mpg", "mpeg"}


def _tb_host_ok(host):
    parts = (host or "").lower().split(".")
    return len(parts) >= 2 and parts[-2] in TB_NAMES


def is_terabox(url):
    p = urlparse(url or "")
    return _tb_host_ok(p.hostname) and ("/s/" in p.path or "surl=" in p.query)


def terabox_short(url):
    """'https://terabox.com/s/1AbC..' -> '1AbC..'   ('...filelist?surl=AbC' -> '1AbC')"""
    from urllib.parse import parse_qs
    p = urlparse(url)
    m = re.search(r"/s/([\w-]+)", p.path)
    if m:
        return m.group(1)
    q = parse_qs(p.query).get("surl")
    return ("1" + q[0]) if q and q[0] else None


def _tb_cookie():
    c = os.environ.get("TERABOX_COOKIE", "").strip()
    if not c and os.path.exists(COOKIES):   # no terabox.txt / setting: take the "ndus" login cookie from cookies.txt
        for dom, _p, _s, exp, name, val in _cookie_rows():
            if name == "ndus" and "terabox" in dom and (not exp or exp > time.time()):
                c = val
                break
    return ("ndus=" + c) if c and "=" not in c else c


def _tb_session(base, short):
    """Opens the share page like a browser would: collects Terabox's own cookies and the page token (jsToken)."""
    import urllib.request, http.cookiejar
    jar = http.cookiejar.CookieJar()
    handlers = [urllib.request.HTTPCookieProcessor(jar)] + ([urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})] if PROXY else [])
    op, token = urllib.request.build_opener(*handlers), ""
    try:
        h = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*"}
        if _tb_cookie():
            h["Cookie"] = _tb_cookie()
        html = op.open(urllib.request.Request(base + "/sharing/link?surl=" + short[1:], headers=h), timeout=25).read(1500000).decode("utf-8", "replace")
        m = re.search(r"fn%28%22([0-9A-Fa-f]{20,})%22%29", html) or re.search(r"jsToken[\"']?\s*[:=]\s*[\"']([0-9A-Fa-f]{20,})", html)
        token = m.group(1) if m else ""
    except Exception:
        pass
    return op, token


def _tb_get(url, referer, timeout=25, op=None):
    import urllib.request
    if op is None:
        handlers = [urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})] if PROXY else []
        op = urllib.request.build_opener(*handlers)
    h = {"User-Agent": UA, "Referer": referer, "Accept": "application/json, text/plain, */*", "X-Requested-With": "XMLHttpRequest"}
    if _tb_cookie():
        h["Cookie"] = _tb_cookie()
    with op.open(urllib.request.Request(url, headers=h), timeout=timeout) as r:
        raw = r.read(4000000).decode("utf-8", "replace")
    try:
        return json.loads(raw)
    except Exception:
        raise RuntimeError("Terabox did not answer with data (it may be blocking this server)")


def _tb_params(**kw):
    from urllib.parse import urlencode
    base = {"app_id": "250528", "web": "1", "channel": "dubox", "clienttype": "0"}
    base.update(kw)
    return urlencode(base)


def _tb_entry(e):
    th = e.get("thumbs") if isinstance(e.get("thumbs"), dict) else {}
    try:
        size = int(e.get("size") or 0)
    except Exception:
        size = 0
    return {"name": clean_title(e.get("server_filename") or e.get("filename") or "file"), "size": size, "fs_id": str(e.get("fs_id") or ""),
            "dlink": str(e.get("dlink") or ""), "thumb": th.get("url3") or th.get("url2") or th.get("url1") or None,
            "path": str(e.get("path") or ""), "cat": str(e.get("category") or "")}


def terabox_list(short, pref=None):
    """Returns (share, [file, ...]). Folders are opened (2 levels deep, 150 files at most)."""
    err = "Terabox did not answer"
    hosts = ([pref] if pref else []) + [h for h in TB_API_HOSTS if h != pref]
    for host in hosts:
        base = "https://" + host
        ref = base + "/sharing/link?surl=" + short[1:]
        op, tok = _tb_session(base, short)
        extra = {"jsToken": tok} if tok else {}
        try:
            info = _tb_get(base + "/api/shorturlinfo?" + _tb_params(shorturl=short, root=1, **extra), ref, op=op)
        except Exception as e:
            err = str(e)[:120]
            continue
        if info.get("errno") not in (0, None):
            err = "Terabox error %s. Terabox is probably asking for a login or blocking this connection (or the link is expired / private). Add TERABOX_COOKIE (see README) and try again." % info.get("errno")
            continue
        share = {"host": base, "ref": ref, "short": short, "shareid": info.get("shareid"), "uk": info.get("uk"),
                 "sign": info.get("sign"), "timestamp": info.get("timestamp"), "op": op, "tok": tok}
        out = []

        def walk(items, depth):
            for e in items:
                if len(out) >= 150:
                    return
                if str(e.get("isdir")) == "1":
                    if depth < 2:
                        try:
                            sub = _tb_get(base + "/share/list?" + _tb_params(shorturl=short, dir=e.get("path") or "", root=0, page=1, num=100,
                                                                              by="name", order="asc", **extra), ref, op=op)
                            walk(sub.get("list") or [], depth + 1)
                        except Exception:
                            pass
                else:
                    out.append(_tb_entry(e))
        items = info.get("list") or []
        if not items:
            try:
                items = _tb_get(base + "/share/list?" + _tb_params(shorturl=short, root=1, page=1, num=100, by="name", order="asc", **extra), ref, op=op).get("list") or []
            except Exception:
                items = []
        walk(items, 0)
        if out:
            return share, out
        err = "This Terabox link has no files in it"
    raise RuntimeError(err)


def terabox_dlink(share, f):
    if f["dlink"]:
        return f["dlink"]
    if not re.fullmatch(r"\d{1,25}", f["fs_id"] or ""):
        raise RuntimeError("Terabox did not give a file id")
    err = "Terabox did not give a download link"
    for path in ("/share/download", "/api/sharedownload"):
        try:
            d = _tb_get(share["host"] + path + "?" + _tb_params(sign=share["sign"], timestamp=share["timestamp"], shareid=share["shareid"],
                                                                uk=share["uk"], primaryid=share["shareid"], product="share", nozip=0,
                                                                fid_list="[%s]" % f["fs_id"], **({"jsToken": share["tok"]} if share.get("tok") else {})),
                        share["ref"], op=share.get("op"))
        except Exception as e:
            err = str(e)[:120]
            continue
        dl = d.get("dlink") or ((d.get("list") or [{}])[0].get("dlink") if isinstance(d.get("list"), list) and d.get("list") else "")
        if d.get("errno") in (0, None) and dl:
            return dl
        err = "Terabox refused the download (error %s). It usually needs a login: add TERABOX_COOKIE (see README)." % d.get("errno")
    raise RuntimeError(err)


def download_file(url, vid, name, referer):
    """Saves any file type to the cache. Redirects are followed by hand so the cookie never leaves Terabox and every hop is checked."""
    import urllib.request, urllib.error

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    handlers = [_NoRedirect()] + ([urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})] if PROXY else [])
    op = urllib.request.build_opener(*handlers)
    cur, r = url, None
    for _ in range(6):
        if not url_is_safe(cur):
            raise RuntimeError("blocked link")
        h = {"User-Agent": UA, "Referer": referer}
        if _tb_cookie() and _tb_host_ok(urlparse(cur).hostname):
            h["Cookie"] = _tb_cookie()
        try:
            r = op.open(urllib.request.Request(cur, headers=h), timeout=30)
            break
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.headers else None
            if e.code in (301, 302, 303, 307, 308) and loc:
                cur = urljoin(cur, loc)
                continue
            raise RuntimeError("the Terabox download server said HTTP %d" % e.code)
    if r is None:
        raise RuntimeError("too many redirects")
    if (r.headers.get_content_type() or "").lower() in ("text/html", "application/json", "text/plain"):
        raise RuntimeError("Terabox sent a web page instead of the file (login needed or daily limit reached)")
    limit = MAX_MB * 1024 * 1024
    try:
        if int(r.headers.get("Content-Length") or 0) > limit:
            raise RuntimeError("file is bigger than the %d MB limit" % MAX_MB)
    except ValueError:
        pass
    ext = os.path.splitext(name)[1].lstrip(".").lower()
    ext = ext if re.fullmatch(r"[a-z0-9]{1,8}", ext) else "bin"
    path, total = os.path.join(CACHE, vid + "." + ext), 0
    try:
        with open(path, "wb") as fh:
            while True:
                chunk = r.read(512 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    raise RuntimeError("file is bigger than the %d MB limit" % MAX_MB)
                fh.write(chunk)
    except Exception:
        if os.path.exists(path):
            os.remove(path)
        raise
    if total == 0:
        os.remove(path)
        raise RuntimeError("Terabox sent an empty file")
    return path


def _tb_pick_default(flist):
    return next((i for i, f in enumerate(flist) if f["cat"] == "1" or f["name"].rsplit(".", 1)[-1].lower() in TB_VIDEO_EXT), 0)


def _tb_serve(vid, share, flist, n, url, host):
    f = flist[n]
    dl = terabox_dlink(share, f)
    download_file(dl, vid, f["name"], share["ref"])
    stem = f["name"].rsplit(".", 1)[0] if "." in f["name"] else f["name"]
    info = {"title": stem, "thumbnail": f["thumb"], "duration": None, "extractor_key": "Terabox", "webpage_url": url}
    path = max(glob.glob(os.path.join(CACHE, vid + ".*")), key=os.path.getsize)
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    pub = {"tb": [{"n": i, "name": x["name"][:80], "size": x["size"]} for i, x in enumerate(flist)] if len(flist) > 1 else [],
           "isfile": ext not in TB_VIDEO_EXT and ext not in ("mp3", "m4a", "opus", "ogg", "wav")}
    return reply(vid, info, [], host, "", enhance=False, extra=pub, private={"tb_share": share, "tb_list": flist, "tb_url": url})


def terabox_fetch(url, vid):
    short = terabox_short(url)
    if not short:
        return jsonify(error="This Terabox link is not complete. Paste the full share link (it looks like terabox.com/s/1AbCd...)."), 400
    try:
        h0 = (urlparse(url).hostname or "").lower()
        share, flist = terabox_list(short, ("www." + h0[4:] if h0.startswith("www.") else "www." + h0) if _tb_host_ok(h0) else None)
    except Exception as e:
        try:
            rinfo = relay_fetch(url, vid)
            if rinfo is not None:
                track("fetch_relay_ok", site_of(url))
                return reply(vid, rinfo, [], site_of(url))
        except Exception:
            drop(vid)
        track("fetch_fail", site_of(url), "terabox_list")
        return jsonify(error="Could not read this Terabox link: " + re.sub(r"\s+", " ", str(e))[:200]), 400
    if not adult_allowed() and any(adult_text(f["name"]) for f in flist[:60]):
        raise AdultBlocked("terabox file names")
    try:
        return _tb_serve(vid, share, flist, _tb_pick_default(flist), url, site_of(url))
    except AdultBlocked:
        raise
    except Exception as e:
        drop(vid)
        try:
            rinfo = relay_fetch(url, vid)
            if rinfo is not None:
                track("fetch_relay_ok", site_of(url))
                return reply(vid, rinfo, [], site_of(url))
        except Exception:
            drop(vid)
        track("fetch_fail", site_of(url), "terabox_download")
        return jsonify(error="Could not download from Terabox: " + re.sub(r"\s+", " ", str(e).replace("ERROR: ", ""))[:200]), 400


@app.route("/api/terabox/pick", methods=["POST"])
@need_auth
def terabox_pick():
    if not auth_ok():
        return jsonify(error="Please sign in first.", auth_required=True), 403
    body = request.get_json(silent=True) or {}
    item = files.get(str(body.get("id") or ""))
    if item and item.get("fh_list"):   # one of the other files found behind a link
        try:
            cands, n = item["fh_list"], int(body.get("n"))
            cands[n]
        except Exception:
            return jsonify(error="That choice expired. Paste the link again."), 400
        if not rate_ok("fetch"):
            return jsonify(error="Too many requests. Please wait a few minutes and try again."), 429
        if cache_full():
            return jsonify(error="Server storage is full right now. Try again in a few minutes."), 503
        if not slots.acquire(blocking=False):
            return jsonify(error="Server is busy with other downloads. Try again in a minute."), 503
        try:
            vid = uuid.uuid4().hex[:12]
            try:
                return _fh_serve(vid, cands, n, item.get("fh_url", ""), item.get("host", ""))
            except Exception as e:
                drop(vid)
                return jsonify(error="Could not download that file: " + re.sub(r"\s+", " ", str(e))[:200]), 400
        finally:
            slots.release()
    try:
        share, flist, url, n = item["tb_share"], item["tb_list"], item["tb_url"], int(body.get("n"))
        flist[n]
    except Exception:
        return jsonify(error="That choice expired. Paste the link again."), 400
    if not rate_ok("fetch"):
        return jsonify(error="Too many requests. Please wait a few minutes and try again."), 429
    if cache_full():
        return jsonify(error="Server storage is full right now. Try again in a few minutes."), 503
    if not slots.acquire(blocking=False):
        return jsonify(error="Server is busy with other downloads. Try again in a minute."), 503
    try:
        vid = uuid.uuid4().hex[:12]
        try:
            return _tb_serve(vid, share, flist, n, url, item.get("host", ""))
        except Exception as e:
            drop(vid)
            return jsonify(error="Could not download from Terabox: " + re.sub(r"\s+", " ", str(e).replace("ERROR: ", ""))[:200]), 400
    finally:
        slots.release()



# ---------- FILE HUNT: open a link / download page, follow its redirects and "gate" pages, find the real file (apk, zip ...) ----------
# Works through ordinary redirects, short links, meta-refresh / JavaScript redirects, targets hidden in ?url=... (also base64),
# and pages that only list a "Download" button. It does NOT solve captchas, logins, paywalls or DRM: those need your own cookies.
FILE_EXT = ("apk", "xapk", "apks", "apkm", "aab", "obb", "zip", "rar", "7z", "tar", "gz", "tgz", "exe", "msi", "dmg", "iso", "ipa", "deb",
            "pdf", "epub", "mobi", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "mp3", "flac", "wav", "m4a")
DIRECT_FILE_EXT = tuple(e for e in FILE_EXT if e not in ("mp3", "flac", "wav", "m4a"))
FILE_PRIORITY = {"apk": 0, "xapk": 0, "apks": 0, "apkm": 0, "aab": 1, "obb": 2, "zip": 3, "rar": 3, "7z": 3, "exe": 3, "msi": 3, "ipa": 3, "dmg": 3, "iso": 4}
GATE_WORDS = re.compile(r"download|/dl[/?._-]|[?&]dl=|get[-_]?(?:file|link|app|apk)|/go[/?]|/out[/?]|redirect|/link/|/file/|/files/|/mirror|/server|install|continue|unlock|click|attachment|fetch|/s/|/d/", re.I)
GATE_TEXT = re.compile(r"download|get\s*(?:the\s*)?(?:apk|app|file|link)|install|continue|click here|free|mirror|direct link|go to link", re.I)
ASSET_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".css", ".js", ".ico", ".woff", ".woff2", ".ttf", ".map", ".vtt", ".srt")


def file_ext_of(u):
    m = re.search(r"\.([A-Za-z0-9]{1,5})$", unquote(urlparse(u or "").path))
    return m.group(1).lower() if m else ""


def is_file_url(u):
    if file_ext_of(u) in FILE_EXT:
        return True
    try:
        return any(re.search(r"\.(?:%s)$" % "|".join(FILE_EXT), v, re.I) for vs in parse_qs(urlparse(u).query).values() for v in vs)
    except Exception:
        return False


def _hidden_targets(u):
    """Links that hide the real target inside a parameter: ?url=https%3A%2F%2F...  or  ?u=aHR0cHM6Ly9...  (base64)."""
    out = []
    try:
        q = parse_qs(urlparse(u).query)
    except Exception:
        return out
    for vs in q.values():
        for v in vs:
            v = v.strip()
            if re.match(r"^https?://", v, re.I):
                out.append(v)
            elif re.fullmatch(r"[A-Za-z0-9_\-+/=]{16,}", v):
                try:
                    d = base64.b64decode(v.replace("-", "+").replace("_", "/") + "=" * (-len(v) % 4)).decode("utf-8", "ignore").strip()
                    if re.match(r"^https?://[^\s]+$", d, re.I):
                        out.append(d)
                except Exception:
                    pass
    return out


def _name_from(cd, url):
    m = re.search(r"filename\*\s*=\s*[^']*'[^']*'([^;]+)", cd or "", re.I)
    n = ""
    if m:
        n = unquote(m.group(1).strip().strip('"'))
    else:
        m = re.search(r'filename\s*=\s*"?([^";]+)"?', cd or "", re.I)
        if m:
            n = unquote(m.group(1).strip())
    if not n:
        n = unquote(urlparse(url).path.rsplit("/", 1)[-1])
        if not file_ext_of("/" + n):
            for vs in parse_qs(urlparse(url).query).values():
                for v in vs:
                    if re.search(r"\.[A-Za-z0-9]{2,5}$", v) and "/" not in v:
                        n = v
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", n).strip(" .")[:120]
    return n or "file"


def _open_follow(url, referer=None, hops=8):
    """GET with the redirects followed by hand: every hop is checked and gets only its own site's cookies."""
    import urllib.request, urllib.error

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    handlers = [_NoRedirect()] + ([urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})] if PROXY else [])
    op = urllib.request.build_opener(*handlers)
    cur = url
    for _ in range(hops):
        if not url_is_safe(cur):
            raise RuntimeError("blocked link")
        h = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
        if referer:
            h["Referer"] = referer
        ck = cookie_header(cur)
        if ck:
            h["Cookie"] = ck
        try:
            return cur, op.open(urllib.request.Request(cur, headers=h), timeout=30)
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.headers else None
            if e.code in (301, 302, 303, 307, 308) and loc:
                referer, cur = cur, urljoin(cur, loc)
                continue
            raise
    raise RuntimeError("too many redirects")


def fetch_any(u, ref=None):
    """('file', final_url, {name,size,ctype}) when the link is a real file, or ('page', final_url, html_text)."""
    final, r = _open_follow(u, ref)
    try:
        ct = (r.headers.get_content_type() or "").lower()
        cd = r.headers.get("Content-Disposition") or ""
        try:
            size = int(r.headers.get("Content-Length") or 0)
        except ValueError:
            size = 0
        textual = ct.startswith("text/") or ct in ("application/xhtml+xml", "application/json", "application/javascript", "application/xml")
        if "attachment" in cd.lower() or re.search(r"filename", cd, re.I) or not textual:
            return "file", final, {"name": _name_from(cd, final), "size": size, "ctype": ct}
        raw = r.read(1500000)
        return "page", final, raw.decode(r.headers.get_content_charset() or "utf-8", "ignore")
    finally:
        try:
            r.close()
        except Exception:
            pass


def _page_links(html, base):
    """(file links, gate links, redirects) found in a page, in the order they appear."""
    text = expand(html)
    files_, gates, redirs = [], [], []

    def good(u):
        return u and len(u) < 1500 and u.startswith("http") and not urlparse(u).path.lower().endswith(ASSET_EXT)

    def add(lst, u):
        if good(u) and u not in lst:
            lst.append(u)
    for m in re.finditer(r'<meta[^>]+http-equiv=["\']?refresh["\']?[^>]*content=["\'][^"\']*?url=\s*([^"\'>\s]+)', html, re.I):
        add(redirs, urljoin(base, m.group(1).replace("&amp;", "&")))
    for m in re.finditer(r'(?:(?:top\.|window\.|document\.)?location(?:\.href)?\s*=|location\.(?:replace|assign)\(|window\.open\()\s*["\']([^"\']+)["\']', text):
        add(redirs, urljoin(base, m.group(1)))
    anchors = []
    for m in re.finditer(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.{0,300}?)</a>', text, re.I | re.S):
        label = re.sub(r"<[^>]+>", " ", m.group(2))
        anchors.append((urljoin(base, m.group(1).replace("&amp;", "&").strip()), label))
    raw = re.findall(r'(?:href|src|data-href|data-url|data-link|data-download|data-file|data-src|action)\s*=\s*["\']([^"\']+)["\']', text, re.I)
    raw += re.findall(r'https?://[^\s"\'<>\\)]+', text)
    raw += re.findall(r'["\'](/[A-Za-z0-9_\-./%]+\.(?:' + "|".join(FILE_EXT) + r')(?:\?[^"\']*)?)["\']', text, re.I)
    for r_ in raw:
        r_ = r_.strip().replace("&amp;", "&")
        if not r_ or r_.startswith(("#", "javascript:", "mailto:", "data:", "tel:")):
            continue
        u = urljoin(base, r_)
        for t in [u] + _hidden_targets(u):
            if is_file_url(t):
                add(files_, t)
            elif GATE_WORDS.search(t):
                add(gates, t)
    for u, label in anchors:                  # a button that says "Download" but links to a generic address
        for t in [u] + _hidden_targets(u):
            if is_file_url(t):
                add(files_, t)
            elif GATE_TEXT.search(label):
                add(gates, t)
    return files_, gates, redirs


def hunt_files(url, ref=None, max_pages=14, seconds=45, want=8):
    """Returns [(file_url, referer, name, size)] best first (apps first), or []."""
    t0 = time.time()
    queue = [(url, ref, 0, "page")]
    seen, found, pages = set(), [], 0
    while queue and pages < max_pages and time.time() - t0 < seconds and len(found) < want:
        cur, rf, depth, _kind = queue.pop(0)
        key = cur.split("#")[0]
        if key in seen or not url_is_safe(cur) or (BLOCKED and is_blocked(cur)):
            continue
        seen.add(key)
        try:
            kind, final, data = fetch_any(cur, rf)
        except Exception:
            try:   # the site refuses plain requests (Cloudflare etc.): read the page like a real Chrome browser
                st, html = page_get(cur, rf)
                if st >= 400 or not html:
                    continue
                kind, final, data = "page", cur, html
            except Exception:
                continue
        pages += 1
        if kind == "file":
            if minor_text(data["name"]) or minor_text(final):
                raise MinorBlocked("file")
            if not (data["ctype"].startswith(("image/", "font/")) and not is_file_url(final)):
                if all(final != f[0] for f in found):
                    found.append((final, rf or url, data["name"], data["size"]))
            continue
        if not data:
            continue
        m = re.search(r"<title[^>]*>([^<]{0,300})", data, re.I)
        if m and minor_text(m.group(1)):
            raise MinorBlocked("page title")
        fl, gates, redirs = _page_links(data, final)
        if depth >= 3:
            gates, redirs = [], []
        nxt_files = [(u, final, depth + 1, "file") for u in fl[:12]]
        nxt_gates = [(u, final, depth + 1, "gate") for u in (redirs[:3] + gates[:6])]
        queue = nxt_files + [q for q in queue if q[3] == "file"] + [q for q in queue if q[3] != "file"] + nxt_gates
        if found:   # files are already found: only keep probing file links, skip further gate pages
            queue = [q for q in queue if q[3] == "file"]
    order = sorted(enumerate(found), key=lambda iv: (FILE_PRIORITY.get(file_ext_of("/" + iv[1][2]), 5), iv[0]))
    return [f for _, f in order]


def download_any(url, vid, name, referer):
    """Saves any file to the cache (redirects checked by hand, the site's own cookies only)."""
    final, r = _open_follow(url, referer)
    try:
        ct = (r.headers.get_content_type() or "").lower()
        cd = r.headers.get("Content-Disposition") or ""
        if ct in ("text/html", "application/xhtml+xml", "application/json") and "attachment" not in cd.lower():
            raise RuntimeError("the link gave a web page instead of the file (login, captcha or an expired link)")
        limit = MAX_MB * 1024 * 1024
        try:
            if int(r.headers.get("Content-Length") or 0) > limit:
                raise RuntimeError("file is bigger than the %d MB limit" % MAX_MB)
        except ValueError:
            pass
        ext = os.path.splitext(name)[1].lstrip(".").lower()
        ext = ext if re.fullmatch(r"[a-z0-9]{1,8}", ext) else "bin"
        path, total = os.path.join(CACHE, vid + "." + ext), 0
        try:
            with open(path, "wb") as fh:
                while True:
                    chunk = r.read(512 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit:
                        raise RuntimeError("file is bigger than the %d MB limit" % MAX_MB)
                    fh.write(chunk)
        except Exception:
            if os.path.exists(path):
                os.remove(path)
            raise
        if total == 0:
            os.remove(path)
            raise RuntimeError("the site sent an empty file")
        return path
    finally:
        try:
            r.close()
        except Exception:
            pass


def _fh_serve(vid, cands, n, page_url, host):
    u, ref, name, _size = cands[n]
    download_any(u, vid, name, ref)
    stem = name.rsplit(".", 1)[0] if "." in name else name
    info = {"title": stem, "thumbnail": None, "duration": None, "extractor_key": "File", "webpage_url": page_url}
    path = max(glob.glob(os.path.join(CACHE, vid + ".*")), key=os.path.getsize)
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    pub = {"tb": [{"n": i, "name": c[2][:80], "size": c[3] or 0} for i, c in enumerate(cands)] if len(cands) > 1 else [],
           "isfile": ext not in TB_VIDEO_EXT and ext not in ("mp3", "m4a", "opus", "ogg", "wav")}
    return reply(vid, info, [], host, "", enhance=False, extra=pub, private={"fh_list": cands, "fh_url": page_url})


def files_fetch(url, vid, ref=None):
    cands = hunt_files(url, ref)
    if not cands:
        return None
    return _fh_serve(vid, cands, 0, url, site_of(url))


@app.route("/api/alt", methods=["POST"])
@need_auth
def alt():
    if not auth_ok():
        return jsonify(error="Please sign in first.", auth_required=True), 403
    body = request.get_json(silent=True) or {}
    b = body
    item = files.get(str(body.get("id") or ""))
    try:
        u, r, d = item["alts"][int(body.get("n"))]
    except Exception:
        return jsonify(error="That choice expired. Paste the link again."), 400
    if not rate_ok("fetch"):
        return jsonify(error="Too many requests. Please wait a few minutes and try again."), 429
    if cache_full():
        return jsonify(error="Server storage is full right now. Try again in a few minutes."), 503
    if not slots.acquire(blocking=False):
        return jsonify(error="Server is busy with other downloads. Try again in a minute."), 503
    try:
        vid = uuid.uuid4().hex[:12]
        try:
            info = grab_candidate(u, r, vid)
        except Exception as e:
            drop(vid)
            return jsonify(error="Could not get that video: " + re.sub(r"\s+", " ", str(e).replace("ERROR: ", ""))[:160]), 400
        return reply(vid, info, item["alts"], item.get("host", ""), "1080", enhance=(b.get("enhance") is True))
    finally:
        slots.release()


REDDIT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def is_reddit(url):
    h = (urlparse(url).hostname or "").lower()
    return h.endswith("reddit.com") or h.endswith("redd.it")


def reddit_not_a_post(url):
    """True for a subreddit / user / home link: there is no single video to download there."""
    p = urlparse(url)
    h = (p.hostname or "").lower()
    if not h.endswith("reddit.com"):
        return False
    path = p.path.lower()
    return not ("/comments/" in path or re.search(r"/s/[a-z0-9]+/?$", path) or path.startswith("/video/") or path.startswith("/gallery/"))


def reddit_candidates(url):
    """No login needed for many 18+ posts when we look at the old.reddit page with the 'I am over 18' cookie:
    the page names the real video (v.redd.it, RedGIFs, Streamable ...). Returns links that yt-dlp can download."""
    import urllib.request
    p = urlparse(url)
    path = p.path
    m = re.search(r"/comments/([a-z0-9]+)", path, re.I)
    if not m:
        return []
    page = "https://old.reddit.com/comments/%s/" % m.group(1)
    req = urllib.request.Request(page, headers={"User-Agent": REDDIT_UA, "Cookie": "over18=1", "Accept-Language": "en-US,en;q=0.8"})
    try:
        html = urllib.request.build_opener().open(req, timeout=20).read(1500000).decode("utf-8", "ignore")
    except Exception:
        return []
    out = []
    for vid in re.findall(r"https?://v\.redd\.it/([a-z0-9]{8,})", html, re.I):
        out.append("https://v.redd.it/%s/HLSPlaylist.m3u8" % vid)
    out += ["https://www.redgifs.com/watch/" + g.lower() for g in re.findall(r"redgifs\.com/(?:watch|ifr)/([a-zA-Z]+)", html)]
    out += re.findall(r"https?://(?:www\.)?(?:streamable\.com/[a-z0-9]+|gfycat\.com/[a-zA-Z]+|imgur\.com/(?:a/|gallery/)?[A-Za-z0-9]+)", html)
    return [u for u in dict.fromkeys(out) if url_is_safe(u)][:4]


FB_UA = "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uagent.php)"


def is_facebook(url):
    h = (urlparse(url).hostname or "").lower()
    return h.endswith("facebook.com") or h == "fb.watch" or h.endswith(".fb.watch") or h == "fb.me"


def facebook_preview(url):
    """Follow a Facebook share link and read its public preview tags (the same ones a chat app uses to show a preview).
    Returns (real_page_url, direct_video_url_or_None). No login needed for public videos."""
    import html as _html
    import urllib.request
    try:
        r = urllib.request.build_opener().open(urllib.request.Request(url, headers={"User-Agent": FB_UA, "Accept-Language": "en-US,en;q=0.8"}), timeout=20)
        final = r.geturl()
        page = r.read(1200000).decode("utf-8", "ignore")
    except Exception:
        return url, None
    def meta(prop):
        m = re.search(r'<meta[^>]+property=["\']%s["\'][^>]+content=["\']([^"\']+)' % re.escape(prop), page, re.I) or \
            re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']%s["\']' % re.escape(prop), page, re.I)
        return _html.unescape(m.group(1)) if m else None
    if adult_text((meta("og:title") or "") + " " + (meta("og:description") or "")) and not adult_allowed():
        raise AdultBlocked("facebook page words")
    real = meta("og:url") or final
    real = real if (real and url_is_safe(real) and "login" not in real and "checkpoint" not in real) else url
    vid = meta("og:video:secure_url") or meta("og:video:url") or meta("og:video")
    if vid and not (url_is_safe(vid) and re.search(r"\.(mp4|m4v|mov)(\?|$)|video", vid, re.I)):
        vid = None
    return real, vid


def fix_reddit_url(url):
    """Reddit gives several kinds of links; turn them into ones yt-dlp understands."""
    p = urlparse(url)
    host = (p.hostname or "").lower()
    if host == "v.redd.it":  # bare video link -> its playlist (has the sound as a second stream; ffmpeg merges it)
        vid = p.path.strip("/").split("/")[0]
        return "https://v.redd.it/%s/HLSPlaylist.m3u8" % vid if vid else url
    if host == "redd.it":
        pid = p.path.strip("/").split("/")[0]
        return "https://www.reddit.com/comments/%s/" % pid if pid else url
    if host.endswith("reddit.com") and re.search(r"/s/[A-Za-z0-9]+/?$", p.path):  # share link: follow the redirect to the real post
        try:
            import urllib.request
            r = urllib.request.build_opener().open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=15)
            final = r.geturl()
            if url_is_safe(final) and "/comments/" in final:
                return final.split("?")[0]
        except Exception:
            pass
    return url


@app.route("/api/fetch", methods=["POST"])
@app.route("/api/extract", methods=["POST"])
@need_auth
def fetch():
    if not auth_ok():
        return jsonify(error="Please sign in first.", auth_required=True), 403
    body = request.get_json(silent=True) or {}
    _ctx.adult_ok = bool(body.get("adult_ok")) and not adult_signin_needed()
    url = str(body.get("url") or "").strip()
    m_link = re.search(r"https?://[^\s<>\"']+", url, re.I)      # a whole sentence was pasted: take the link out of it
    if m_link:
        url = m_link.group(0).rstrip(").,;!?\"'")
    elif url.startswith("//"):
        url = "https:" + url
    elif re.match(r"^(?:www\.)?[\w-]+(?:\.[\w-]+)+(?::\d+)?(?:[/?#]|$)", url, re.I):   # example.com/video without https://
        url = "https://" + url
    if not url:
        return jsonify(error="Paste a video link first."), 400
    if len(url) > 2000 or not url_is_safe(url):
        return jsonify(error="Invalid link. Paste the full link starting with http:// or https://"), 400
    if minor_text(url):
        return jsonify(error=MINOR_MSG), 403
    if BLOCKED and is_blocked(url):
        return jsonify(error=BLOCK_MSG), 403
    if adult_url(url) and not adult_allowed():
        return adult_reply()
    if not rate_ok("fetch"):
        return jsonify(error="Too many requests. Please wait a few minutes and try again."), 429
    url = re.sub(r"^(https?://)(?:www\.|mobile\.|m\.)?(?:fxtwitter|vxtwitter|fixupx|fixvx|twittpr)\.com", r"\1x.com", url, flags=re.I)
    if is_reddit(url) and reddit_not_a_post(url):
        return jsonify(error="This is a Reddit page (subreddit / profile), not one post. Open the post you want, tap Share > Copy link, and paste THAT link (it contains /comments/)."), 400
    url = fix_reddit_url(url)
    fb_direct = None
    if is_facebook(url):
        url = re.sub(r"[?&](mibextid|rdid|share_url|fs|sfnsn)=[^&#]*", "", url).replace("?&", "?").rstrip("?&")
        if re.search(r"/share/|fb\.watch|fb\.me", url, re.I):  # share links give "HTTP 400" in yt-dlp: use the real page
            url, fb_direct = facebook_preview(url)
    if (BLOCKED and is_blocked(url)) or False:   # a short link may have turned into a blocked site
        return jsonify(error=BLOCK_MSG), 403
    if adult_url(url) and not adult_allowed():
        return adult_reply()
    quality = pick_quality(body.get("quality"))
    want_hd = body.get("enhance") is True   # "Enhance to 1080p" switch: OFF by default (re-encoding is slow and changes the picture); the page sends true when ticked
    ref_in = str(body.get("referer") or "").strip()
    if ref_in and (len(ref_in) > 2000 or not url_is_safe(ref_in)):
        ref_in = ""

    cleanup()
    if cache_full():
        return jsonify(error="Server storage is full right now. Try again in a few minutes."), 503
    if not slots.acquire(blocking=False):
        return jsonify(error="Server is busy with other downloads. Try again in a minute."), 503
    try:
        vid = uuid.uuid4().hex[:12]
        if is_terabox(url):   # Terabox share link: any file type, no yt-dlp involved
            return terabox_fetch(url, vid)
        file_mode = str(body.get("mode") or "") == "files"
        file_tried = False
        if file_mode or file_ext_of(url) in DIRECT_FILE_EXT:   # "Find files" button, or the link itself is an apk / zip / pdf ...
            file_tried = True
            try:
                resp = files_fetch(url, vid, ref_in or None)
            except Exception as e:
                drop(vid)
                return jsonify(error="Could not get the file: " + re.sub(r"\s+", " ", str(e).replace("ERROR: ", ""))[:200]), 400
            if resp is not None:
                return resp
            drop(vid)
            if file_mode:
                return jsonify(error="No downloadable file was found behind this link. Some pages need a captcha, a login or a countdown that only a person can pass: open it once in the browser, or put your own cookies.txt next to the app."), 404
        info, err, alts = None, None, []
        if is_x(url) and not os.path.exists(COOKIES):  # no login cookies: the lookup services are the best first try
            try:
                info = x_download(url, vid)
                alts = info.pop("_alts", []) or []
            except (AdultBlocked, MinorBlocked):
                raise
            except Exception as e:
                err = e
        if info is None and RELAY_ON and re.search(r"(?:^|\.)instagram\.com$", (urlparse(url).hostname or "").lower()):
            try:   # Instagram: same request as the SnapGram website, tried first
                info = snapgram_api(url, vid)
            except (AdultBlocked, MinorBlocked):
                raise
            except Exception:
                drop(vid)
                info = None
        if info is None:
            try:
                info = run_ydl(url, vid, {"Referer": ref_in} if ref_in else None, quality)
            except Exception as e:
                err = e
        if info is None and is_x(url) and os.path.exists(COOKIES):  # cookies were tried first, now the services
            try:
                info = x_download(url, vid)
                alts = info.pop("_alts", []) or []
            except (AdultBlocked, MinorBlocked):
                raise
            except Exception as e:
                err = err or e
        if info is None and is_facebook(url):  # Facebook: public preview tags often hold the plain video file
            try:
                direct = fb_direct or facebook_preview(url)[1]
                if direct:
                    drop(vid)
                    download_direct(direct, vid, "https://www.facebook.com/")
                    info = {"title": "Facebook video", "thumbnail": None, "duration": None, "extractor_key": "Direct"}
            except Exception as e6:
                err = err or e6
        if info is None and is_reddit(url):  # Reddit: try the real video links found on the old.reddit page
            try:
                for cu in reddit_candidates(url):
                    drop(vid)
                    try:
                        info = run_ydl(cu, vid, {"Referer": "https://www.reddit.com/"}, quality)
                        break
                    except Exception as e5:
                        err = err or e5
            except Exception:
                pass
        if (info is None and not re.search(r"youtu(\.be|be\.com)", url.lower())) or \
           (info is not None and str(info.get("extractor_key", "")).lower() in ("generic", "html5")):
            page_check(url)   # unknown website: read the page first (adult label / words) before using it
        if info is None and not re.search(r"youtu(\.be|be\.com)", url.lower()):  # fallback: dig the real video link out of the page (not for YouTube pages)
            try:
                ranked = rank_candidates(find_media(url, ref_in or None), with_dur=True)
                alts = [(c[0], c[1], d) for c, d in ranked]
                for (direct, ref), _d in ranked:
                    drop(vid)  # clear any half-written file from the previous try
                    try:
                        info = grab_candidate(direct, ref, vid)
                        break
                    except Exception as e3:
                        err = e3
            except Exception as e2:
                err = e2
        elif info is not None and str(info.get("extractor_key", "")).lower() in ("generic", "html5"):
            # yt-dlp took the first video it saw on the page, which may be an ad or a short preview.
            # If the page holds a clearly longer video, use that one instead.
            try:
                got = [f for f in glob.glob(os.path.join(CACHE, vid + ".*")) if not f.endswith((".part", ".ytdl"))]
                d0 = probe_duration(max(got, key=os.path.getsize)) if got else None
                ranked = rank_candidates(find_media(url, ref_in or None), with_dur=True)
                alts = [(c[0], c[1], d) for c, d in ranked]
                if d0 is not None and d0 <= 120 and ranked:
                    (bu, br), d1 = ranked[0]
                    if d1 and d1 >= d0 + 30 and d1 >= d0 * 1.5:
                        drop(vid)
                        try:
                            info = grab_candidate(bu, br, vid)
                        except Exception:
                            drop(vid)
                            info = run_ydl(url, vid, {"Referer": ref_in} if ref_in else None, quality)  # keep the first result
            except Exception:
                pass
        if info is None and not file_tried and not any(urlparse(url).hostname and (urlparse(url).hostname.lower() == d or urlparse(url).hostname.lower().endswith("." + d)) for d in _TRUSTED_HOSTS):
            try:   # no video on the page: maybe the page hides a file (apk, zip ...) behind its download button
                drop(vid)
                resp = files_fetch(url, vid, ref_in or None)
                if resp is not None:
                    return resp
            except Exception:
                pass
            drop(vid)
        if info is None and not is_terabox(url):   # extra engine: gallery-dl
            try:
                drop(vid)
                info = gallery_fetch(url, vid)
                if info is not None:
                    track("fetch_gdl_ok", site_of(url))
            except (AdultBlocked, MinorBlocked):
                raise
            except Exception:
                drop(vid)
                info = None
        if info is None:   # last chance: public downloader websites for this platform (never for 18+ links)
            try:
                drop(vid)
                info = relay_fetch(url, vid)
                if info is not None:
                    track("fetch_relay_ok", site_of(url))
            except (AdultBlocked, MinorBlocked):
                raise
            except Exception:
                drop(vid)
                info = None
        if info is None:
            drop(vid)
            msg = str(err or "no video found on this page").replace("ERROR: ", "")
            msg = re.sub(r"\s+", " ", msg)[:200]
            raw_msg = msg
            if "does not pass filter" in msg or "duration" in msg:
                msg = "This video is too long (limit %d minutes) or is a live stream." % MAX_MINUTES
            elif re.search(r"youtu(\.be|be\.com)", url.lower()) and ANDROID:
                msg = "This YouTube video could not be loaded on the phone. A phone has no JavaScript engine, so YouTube works only for some videos here: try another video or link, update the app, or use the Windows EXE. Reason: " + msg[:110]
            elif re.search(r"youtu(\.be|be\.com)", url.lower()) and not shutil.which("deno"):
                msg = "YouTube needs the 'deno' JavaScript runtime and it is not installed on this machine. Reinstall with requirements.txt (it contains deno) or put deno.exe next to the app. Details: " + msg[:100]
            elif re.search(r"youtu(\.be|be\.com)", url.lower()) and re.search(r"429|too many|sign in|not a bot|confirm you|cookies|login|age|private|members|blocked|forbidden|403", msg, re.I):
                msg = "YouTube blocked this IP address (data-centre servers are often blocked: sign-in / HTTP 429). The app already tried several YouTube client identities. Fix: run the Windows EXE on your own internet (works best), or add your YouTube cookies (COOKIES_B64 / cookies.txt), or set PROXY_URL to a residential proxy. Private, members-only and age-restricted videos always need cookies."
            elif re.search(r"reddit\.com|redd\.it", url.lower()) and re.search(r"login|log in|cookie|403|401|429|blocked|forbidden|nsfw|over 18|private|quarantin|too many|unable to download json|no video", msg, re.I):
                msg = "Reddit refused this request (18+/NSFW posts, private or quarantined subreddits and some networks need a login). Log in to Reddit and try again: Android app = Settings (gear) > Login > Reddit; Windows = put your own cookies.txt (or a browser.txt containing the word firefox) next to the exe. Text/image posts without a video cannot be downloaded."
            elif re.search(r"ffmpeg is not installed|ffmpeg not found|requested merging", msg, re.I):
                msg = "This video is stored as separate picture and sound and needs ffmpeg to join them, but ffmpeg is not working in this app. On the phone open Settings (gear): if 'ffmpeg' says NO, build the apk again (the ffmpeg download step must be green) and use a 64-bit phone. Meanwhile choose 360p or MP3."
            elif re.search(r"facebook\.com|fb\.watch", url.lower()) and re.search(r"login|cookie|private|not available|permission|log in", msg, re.I):
                msg = "Facebook says this video is not public (or wants a login). Public videos work. For friends-only or restricted ones add your cookies (COOKIES_B64 setting)."
            elif re.search(r"(twitter|x)\.com", url.lower()) and re.search(r"login|cookie|guest|sensitive|nsfw|age|protected|not authorized|no video|authentication", msg, re.I):
                msg = "Twitter/X wants a login for this post (sensitive or age-restricted content, or the guest limit). Add your cookies (COOKIES_B64 setting or cookies.txt) and try again. Posts without a video cannot be downloaded."
            elif "instagram" in url.lower() and re.search(r"login|cookie|rate-limit|not available|empty media|private", msg, re.I):
                msg = "Instagram wants a login. Add your cookies (COOKIES_B64 setting or cookies.txt) and try again. Private accounts need the cookies of an account that follows them."
            elif "403" in msg or "blocked" in msg:
                msg += " | Try again in a few minutes, or paste the link of the page that shows the video."
            track("fetch_fail", site_of(url), err_kind(raw_msg, url))
            return jsonify(error="Could not get the video: " + msg), 400
        if BLOCKED and str(info.get("extractor_key", "")).lower().startswith(BLOCKED_EXTRACTORS):
            drop(vid)
            return jsonify(error=BLOCK_MSG), 403
        if minor_info(info):
            drop(vid)
            return jsonify(error=MINOR_MSG), 403
        return reply(vid, info, alts, site_of(url), quality, enhance=want_hd and quality in ("best", "1080", "1440", "2160"))
    except MinorBlocked:
        drop(vid)
        return jsonify(error=MINOR_MSG), 403
    except AdultBlocked as ab:
        drop(vid)
        track("fetch_fail", site_of(url), "adult_asked")
        return adult_reply()
    finally:
        slots.release()


def clean_title(t):
    t = re.sub(r"[\x00-\x1f\x7f\u2028\u2029]+", " ", str(t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return (t or "video")[:100]


def download_header(title, ext):
    import unicodedata
    from urllib.parse import quote
    t = re.sub(r'[\\/:*?"<>|]+', "", clean_title(title))
    t = re.sub(r"\s+", " ", t).strip(" .")[:80] or "video"
    full = t + ext
    stem = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
    stem = re.sub(r"[^A-Za-z0-9._ -]+", "", stem).strip(" .") or "video"
    plain = stem + ext
    return "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (plain, quote(full, safe=""))


@app.route("/media/<vid>")
@need_auth
def media(vid):
    item = files.get(vid)
    if not item or not os.path.exists(item["path"]):
        return "File expired. Paste the link again.", 404
    item["ts"] = time.time()  # still in use: keep it
    rng = request.headers.get("Range", "")
    if request.args.get("dl") == "1" and (not rng or rng.startswith("bytes=0-")):
        track("download", item.get("host", ""))
    ext = os.path.splitext(item["path"])[1]
    _ext = os.path.splitext(item["path"])[1].lstrip(".").lower()
    r = send_file(item["path"], mimetype=mimetypes.guess_type(item["path"])[0] or ("video/mp4" if _ext in ("mp4", "m4v", "mov", "ts", "") else "application/octet-stream"), conditional=True)
    if request.args.get("dl") == "1":
        r.headers["Content-Disposition"] = download_header(item["title"], ext)
    return r


# ---------- NEXUS tools: media intel, live telemetry, clip / mp3 / gif / mute (work on a video already on the server) ----------
START_TS = time.time()


def _run_ff(cmd, timeout=240):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          creationflags=0x08000000 if os.name == "nt" else 0)


def _item_or_404(vid):
    item = files.get(vid)
    if not item or not os.path.exists(item["path"]):
        return None
    item["ts"] = time.time()
    return item


def _getprop(k):
    for exe in ("getprop", "/system/bin/getprop"):
        try:
            v = subprocess.run([exe, k], capture_output=True, text=True, timeout=3).stdout.strip()
            if v:
                return v
        except Exception:
            pass
    return ""


def device_info():
    """Model, processor, cores, RAM and storage of the machine the server runs on (your phone for the apk, your PC for the exe)."""
    import platform
    d = {"platform": PLATFORM, "model": "", "cpu": "", "cores": os.cpu_count(), "ram_total": None, "ram_free": None,
         "disk_total": None, "disk_free": None}
    try:
        if ANDROID:
            maker = _getprop("ro.product.manufacturer")
            name = _getprop("ro.product.marketname") or _getprop("ro.product.model")
            d["model"] = (name if name.lower().startswith(maker.lower()) else (maker.title() + " " + name)).strip()
            soc = (_getprop("ro.soc.manufacturer") + " " + _getprop("ro.soc.model")).strip()
            d["cpu"] = soc or _getprop("ro.board.platform") or _getprop("ro.hardware")
        elif os.name == "nt":
            import winreg
            def reg(path, key):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
                        return str(winreg.QueryValueEx(k, key)[0]).strip()
                except Exception:
                    return ""
            d["cpu"] = re.sub(r"\s+", " ", reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString"))
            d["model"] = (reg(r"HARDWARE\DESCRIPTION\System\BIOS", "SystemManufacturer") + " " + reg(r"HARDWARE\DESCRIPTION\System\BIOS", "SystemProductName")).strip()
        else:
            d["model"] = platform.node()
    except Exception:
        pass
    try:
        with open("/proc/cpuinfo") as f:
            for ln in f:
                if not d["cpu"] and ln.lower().startswith(("model name", "hardware")):
                    d["cpu"] = ln.split(":", 1)[1].strip()
    except Exception:
        pass
    if not d["cpu"]:
        d["cpu"] = platform.processor() or platform.machine()
    try:
        with open("/proc/meminfo") as f:
            mi = {ln.split(":")[0]: int(ln.split()[1]) for ln in f if ":" in ln}
        d["ram_total"] = mi.get("MemTotal", 0) // 1024
        d["ram_free"] = mi.get("MemAvailable", mi.get("MemFree", 0)) // 1024
    except Exception:
        pass
    if d["ram_total"] is None and os.name == "nt":
        try:
            import ctypes
            class MS(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                            ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong),
                            ("ae", ctypes.c_ulonglong)]
            ms = MS(); ms.l = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            d["ram_total"], d["ram_free"] = ms.tp // 1048576, ms.ap // 1048576
        except Exception:
            pass
    try:
        du = shutil.disk_usage(CACHE)
        d["disk_total"], d["disk_free"] = du.total // 1048576, du.free // 1048576
    except Exception:
        pass
    return d


@app.route("/api/sys")
@need_auth
def sys_info():
    """Small live telemetry for the HUD card (no private data)."""
    ver = ""
    try:
        ver = ytdlp().version.__version__
    except Exception:
        pass
    with lock:
        n = len(files)
    dev = device_info()
    return jsonify(device=dev, uptime=int(time.time() - START_TS), files=n, cache_mb=round(cache_size_mb(), 1), cache_max=MAX_CACHE_MB, free_mb=round(free_disk_mb(), 1),
                   keep_min=TTL // 60, jobs=MAX_JOBS, ffmpeg=bool(shutil.which("ffmpeg")), engine=ver, max_mb=MAX_MB)


@app.route("/api/probe/<vid>")
@need_auth
def probe_media(vid):
    item = _item_or_404(vid)
    if not item:
        return jsonify(error="File expired. Paste the link again."), 404
    exe = shutil.which("ffprobe")
    if not exe:
        return jsonify(error="ffprobe is not available on this machine."), 501
    try:
        j = json.loads(_run_ff([exe, "-v", "error", "-show_format", "-show_streams", "-of", "json", item["path"]], 25).stdout or "{}")
    except Exception:
        return jsonify(error="Could not read the file details."), 500
    st = j.get("streams", [])
    v = next((x for x in st if x.get("codec_type") == "video"), None)
    a = next((x for x in st if x.get("codec_type") == "audio"), None)

    def fps(x):
        try:
            n, d = str(x.get("avg_frame_rate", "0/1")).split("/")
            return round(float(n) / float(d), 2) if float(d) else None
        except Exception:
            return None

    def num(x):
        try:
            return int(float(x))
        except Exception:
            return None
    f = j.get("format", {})
    out = dict(container=str(f.get("format_name", "")).split(",")[0], size=os.path.getsize(item["path"]),
               duration=float(f.get("duration") or 0) or None, bitrate=num(f.get("bit_rate")), video=None, audio=None)
    if v:
        out["video"] = dict(codec=v.get("codec_name"), profile=v.get("profile"), width=v.get("width"), height=v.get("height"),
                            fps=fps(v), bitrate=num(v.get("bit_rate")), pix=v.get("pix_fmt"))
    if a:
        out["audio"] = dict(codec=a.get("codec_name"), channels=a.get("channels"), rate=num(a.get("sample_rate")), bitrate=num(a.get("bit_rate")))
    out["meta"] = item.get("meta") or {}
    out["title"] = item.get("title", "")
    return jsonify(out)


# ---------- tools that work WITHOUT ffmpeg (phone): MP4 track hiding + saving files made in the page ----------
def _boxes(buf, start, end):
    """Yield (type, box_start, box_end, header_size) for the MP4 boxes between start and end."""
    pos = start
    while pos + 8 <= end:
        size = int.from_bytes(buf[pos:pos + 4], "big")
        typ = bytes(buf[pos + 4:pos + 8])
        hdr = 8
        if size == 1 and pos + 16 <= end:
            size = int.from_bytes(buf[pos + 8:pos + 16], "big"); hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr or pos + size > end:
            return
        yield typ, pos, pos + size, hdr
        pos += size


def mp4_hide_tracks(src, dst, hide):
    """Copy an MP4/M4A/MOV file and turn every track whose handler is `hide` ('soun' = sound, 'vide' = picture) into a
    'free' box (same size, so nothing else moves and the file stays valid). Works without ffmpeg. Returns True/False."""
    with open(src, "rb") as f:
        head = f.read(12)
        if head[4:8] not in (b"ftyp", b"moov", b"mdat", b"free", b"wide"):
            return False
        f.seek(0, 2); total = f.tell(); f.seek(0)
        pos, moov = 0, None
        while pos + 8 <= total:
            f.seek(pos); h = f.read(16)
            size = int.from_bytes(h[:4], "big"); typ = h[4:8]; hdr = 8
            if size == 1: size = int.from_bytes(h[8:16], "big"); hdr = 16
            elif size == 0: size = total - pos
            if size < hdr: return False
            if typ == b"moov":
                moov = (pos, size); break
            pos += size
        if not moov or moov[1] > 200 * 1048576:
            return False
        f.seek(moov[0]); buf = bytearray(f.read(moov[1]))
    changed = 0
    for typ, a, b, hdr in _boxes(buf, 8 if buf[:4] != b"\x00\x00\x00\x01" else 16, len(buf)):
        if typ != b"trak":
            continue
        handler = None
        for t2, a2, b2, h2 in _boxes(buf, a + hdr, b):
            if t2 == b"mdia":
                for t3, a3, b3, h3 in _boxes(buf, a2 + h2, b2):
                    if t3 == b"hdlr":
                        handler = bytes(buf[a3 + h3 + 8:a3 + h3 + 12])
        if handler == hide:
            buf[a + 4:a + 8] = b"free"; changed += 1
    if not changed:
        return False
    shutil.copyfile(src, dst)
    with open(dst, "r+b") as f:
        f.seek(moov[0]); f.write(bytes(buf))
    return True


@app.route("/api/blob", methods=["POST"])
@need_auth
def save_blob():
    """A file made inside the page (snapshot, clip, GIF) is stored here so the phone app can save it into Downloads."""
    if not auth_ok():
        return jsonify(error="Please sign in first.", auth_required=True), 403
    ext = (request.args.get("ext") or "").lower().lstrip(".")
    if ext not in ("png", "jpg", "webm", "mp4", "gif"):
        return jsonify(error="Unsupported file type."), 400
    label = clean_title(request.args.get("label") or "Result")
    src = files.get(request.args.get("id") or "") or {}
    if cache_full():
        return jsonify(error="Server storage is full right now. Try again in a few minutes."), 503
    new = uuid.uuid4().hex[:12]
    out = os.path.join(CACHE, new + "." + ext)
    n = 0
    with open(out, "wb") as f:
        while True:
            chunk = request.stream.read(1 << 20)
            if not chunk:
                break
            n += len(chunk)
            if MAX_MB and n > MAX_MB * 1048576:
                f.close(); drop(new)
                return jsonify(error="The result is larger than the %d MB limit." % MAX_MB), 400
            f.write(chunk)
    if n == 0:
        drop(new)
        return jsonify(error="Empty file."), 400
    title = clean_title("%s - %s" % (label, src.get("title", "video")))
    with lock:
        files[new] = {"path": out, "title": title, "ts": time.time(), "alts": [], "host": src.get("host", "")}
    return jsonify(id=new, url="/media/" + new, title=title, size=n, ext=ext, audio=False, duration=None, height=None, asked="", thumbnail=None, others=[])


@app.route("/api/tool", methods=["POST"])
@need_auth
def media_tool():
    if not auth_ok():
        return jsonify(error="Please sign in first.", auth_required=True), 403
    b = request.get_json(silent=True) or {}
    op = str(b.get("op") or "")
    if op not in ("clip", "mp3", "gif", "mute"):
        return jsonify(error="Unknown tool."), 400
    item = _item_or_404(str(b.get("id") or ""))
    if not item:
        return jsonify(error="File expired. Paste the link again."), 404
    exe = shutil.which("ffmpeg")
    if not exe and op in ("mute", "mp3"):      # phone without ffmpeg: hide the sound / picture track inside the MP4 itself
        new = uuid.uuid4().hex[:12]
        ext = "mp4" if op == "mute" else "m4a"
        out = os.path.join(CACHE, new + "." + ext)
        try:
            ok = mp4_hide_tracks(item["path"], out, b"soun" if op == "mute" else b"vide")
        except Exception:
            ok = False
        if not ok:
            drop(new)
            return jsonify(error="This tool needs ffmpeg for this kind of file (it only works without ffmpeg on MP4 files that have the track).", client=True), 501
        title = clean_title("%s - %s" % ("Muted" if op == "mute" else "Audio", item["title"]))
        with lock:
            files[new] = {"path": out, "title": title, "ts": time.time(), "alts": [], "host": item.get("host", "")}
        return jsonify(id=new, url="/media/" + new, title=title, size=os.path.getsize(out), ext=ext, audio=(op == "mp3"),
                       duration=None, height=None, asked="", thumbnail=None, others=[], note="m4a" if op == "mp3" else "")
    if not exe:
        return jsonify(error="ffmpeg is not available on this machine.", client=True), 501
    if not rate_ok("tool"):
        return jsonify(error="Too many tool requests. Please wait a few minutes and try again."), 429
    src = item["path"]
    dur = probe_duration(src) or 0

    def fl(k, d):
        try:
            return float(b.get(k))
        except (TypeError, ValueError):
            return d
    start = max(0.0, fl("start", 0.0))
    end = fl("end", dur or start + 30)
    if dur:
        start, end = min(start, dur), min(end, dur)
    length = end - start
    if op in ("clip", "gif") and length < 0.5:
        return jsonify(error="The end time must be after the start time."), 400
    if op == "gif":
        length = min(length, 15.0)
    if op == "clip":
        length = min(length, 1800.0)
    if cache_full():
        return jsonify(error="Server storage is full right now. Try again in a few minutes."), 503
    if not slots.acquire(blocking=False):
        return jsonify(error="Server is busy with other jobs. Try again in a minute."), 503
    new = uuid.uuid4().hex[:12]
    try:
        win = ["-ss", "%.3f" % start, "-i", src, "-t", "%.3f" % length] if (op in ("clip", "gif") or (op == "mp3" and b.get("end") is not None)) else ["-i", src]
        base = [exe, "-y", "-v", "error", "-nostdin"]
        if op == "clip":
            ext, args = "mp4", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
        elif op == "mp3":
            ext, args = "mp3", ["-vn", "-c:a", "libmp3lame", "-q:a", "2"]
        elif op == "gif":
            ext, args = "gif", ["-an", "-vf", "fps=12,scale=480:-2:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse=dither=bayer:bayer_scale=4", "-loop", "0"]
        else:  # mute
            ext, args = "mp4", ["-an", "-c:v", "copy", "-movflags", "+faststart"]
        out = os.path.join(CACHE, new + "." + ext)
        r = _run_ff(base + win + args + [out], 600)
        if r.returncode != 0 or not os.path.exists(out) or os.path.getsize(out) == 0:
            drop(new)
            return jsonify(error="The tool failed: " + (r.stderr or "unknown error").strip().splitlines()[-1][:160] if (r.stderr or "").strip() else "The tool failed."), 500
        if os.path.getsize(out) > MAX_MB * 1048576:
            drop(new)
            return jsonify(error="The result is larger than the %d MB limit." % MAX_MB), 400
        label = {"clip": "Clip", "mp3": "Audio", "gif": "GIF", "mute": "Muted"}[op]
        title = clean_title("%s - %s" % (label, item["title"]))
        with lock:
            files[new] = {"path": out, "title": title, "ts": time.time(), "alts": [], "host": item.get("host", "")}
        track("tool_" + op, item.get("host", ""))
        return jsonify(id=new, url="/media/" + new, title=title, size=os.path.getsize(out), ext=ext, audio=(ext == "mp3"),
                       duration=(length if op != "mute" else dur), height=None, asked="", thumbnail=None, others=[])
    except subprocess.TimeoutExpired:
        drop(new)
        return jsonify(error="The tool took too long and was stopped."), 504
    finally:
        slots.release()


# ---------- EDITOR + ENHANCE: real ffmpeg jobs with live progress ----------
jobs = {}


def has_audio(path):
    exe = shutil.which("ffprobe")
    if not exe:
        return True
    try:
        out = _run_ff([exe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path], 20).stdout
        return "audio" in out
    except Exception:
        return True


def atempo_chain(sp):
    parts = []
    while sp > 2.0:
        parts.append("atempo=2.0"); sp /= 2.0
    while sp < 0.5:
        parts.append("atempo=0.5"); sp /= 0.5
    parts.append("atempo=%.4f" % sp)
    return ",".join(parts)


def _f(b, k, d, lo, hi):
    try:
        v = float(b.get(k))
    except (TypeError, ValueError):
        return d
    return max(lo, min(hi, v))


def build_edit(b, src, dur):
    """Turn the editor settings into an ffmpeg command. Returns (args_before_output, out_seconds, label)."""
    start = _f(b, "start", 0.0, 0.0, 1e6)
    end = _f(b, "end", dur or start + 30, 0.0, 1e6)
    if dur:
        start, end = min(start, dur), min(end, dur)
    length = end - start
    speed = _f(b, "speed", 1.0, 0.25, 4.0)
    rot = int(_f(b, "rotate", 0, 0, 360)) // 90 * 90 % 360
    enh = int(_f(b, "enhance", 0, 0, 3))
    res = int(_f(b, "res", 0, 0, 2160))
    bright, contrast, sat = _f(b, "brightness", 0.0, -0.5, 0.5), _f(b, "contrast", 1.0, 0.5, 2.0), _f(b, "saturation", 1.0, 0.0, 3.0)
    vol = _f(b, "volume", 1.0, 0.0, 3.0)
    fin, fout = _f(b, "fade_in", 0.0, 0.0, 10.0), _f(b, "fade_out", 0.0, 0.0, 10.0)
    mute = bool(b.get("mute"))
    out_len = length / speed
    vf = []
    if enh:
        vf.append({1: "hqdn3d=1.0:1.0:3:3", 2: "hqdn3d=1.5:1.5:4:4", 3: "hqdn3d=2.5:2.5:6:6"}[enh])
    if rot == 90: vf.append("transpose=1")
    elif rot == 180: vf.append("hflip,vflip")
    elif rot == 270: vf.append("transpose=2")
    if b.get("flip_h"): vf.append("hflip")
    if b.get("flip_v"): vf.append("vflip")
    w, h = probe_size(src)
    if w and h:
        if rot in (90, 270): w, h = h, w
        short = min(w, h)
        target = res or ((1080 if short < 1080 else 0) if enh else 0)
        if target and target != short:
            vf.append("scale=%d:%d:flags=lanczos" % ((-2, target) if w >= h else (target, -2)))
    ebright, econ, esat = bright, contrast, sat
    if enh:
        econ *= {1: 1.03, 2: 1.06, 3: 1.10}[enh]; esat *= {1: 1.05, 2: 1.12, 3: 1.2}[enh]
    if abs(ebright) > 0.001 or abs(econ - 1) > 0.001 or abs(esat - 1) > 0.001:
        vf.append("eq=brightness=%.3f:contrast=%.3f:saturation=%.3f" % (ebright, econ, esat))
    if enh:
        vf.append({1: "unsharp=5:5:0.5:3:3:0.0", 2: "unsharp=5:5:0.8:3:3:0.3", 3: "unsharp=7:7:1.2:5:5:0.5"}[enh])
    if abs(speed - 1) > 0.001:
        vf.append("setpts=PTS/%.4f" % speed)
    if fin > 0: vf.append("fade=t=in:st=0:d=%.2f" % min(fin, out_len / 2))
    if fout > 0: vf.append("fade=t=out:st=%.2f:d=%.2f" % (max(0, out_len - min(fout, out_len / 2)), min(fout, out_len / 2)))
    vf.append("format=yuv420p")
    cmd = ["-ss", "%.3f" % start, "-t", "%.3f" % length, "-i", src, "-map", "0:v:0", "-vf", ",".join(vf),
           "-c:v", "libx264", "-preset", "faster", "-crf", "14" if enh else "16", "-pix_fmt", "yuv420p"]
    if mute or not has_audio(src):
        cmd += ["-an"]
    else:
        af = []
        if abs(speed - 1) > 0.001: af.append(atempo_chain(speed))
        if abs(vol - 1) > 0.001: af.append("volume=%.3f" % vol)
        if enh: af.append("dynaudnorm=f=200:g=15")
        if fin > 0: af.append("afade=t=in:st=0:d=%.2f" % min(fin, out_len / 2))
        if fout > 0: af.append("afade=t=out:st=%.2f:d=%.2f" % (max(0, out_len - min(fout, out_len / 2)), min(fout, out_len / 2)))
        cmd += ["-map", "0:a:0"] + (["-af", ",".join(af)] if af else []) + ["-c:a", "aac", "-b:a", "256k"]
    cmd += ["-movflags", "+faststart"]
    return cmd, out_len


def _edit_worker(jid, item, b, label):
    job = jobs[jid]
    new = uuid.uuid4().hex[:12]
    out = os.path.join(CACHE, new + ".mp4")
    exe = shutil.which("ffmpeg")
    try:
        cmd, out_len = build_edit(b, item["path"], probe_duration(item["path"]) or 0)
        job["state"] = "run"
        full = [exe, "-y", "-v", "error", "-nostdin", "-progress", "pipe:1", "-nostats"] + cmd + [out]
        p = subprocess.Popen(full, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             creationflags=0x08000000 if os.name == "nt" else 0)
        job["proc"] = p
        t0 = time.time()
        for line in p.stdout:
            if job.get("cancel"):
                p.kill(); break
            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                try:
                    done = int(line.split("=")[1]) / 1e6
                    job["pct"] = max(job["pct"], min(99.0, done / max(out_len, 0.1) * 100))
                    el = time.time() - t0
                    if job["pct"] > 2:
                        job["eta"] = int(el / job["pct"] * (100 - job["pct"]))
                except ValueError:
                    pass
            if time.time() - t0 > 1500:
                p.kill(); job["error"] = "It took too long and was stopped."; break
        err = p.stderr.read()
        p.wait()
        if job.get("cancel"):
            drop(new); job["state"] = "cancel"; return
        if job.get("error") or p.returncode != 0 or not os.path.exists(out) or os.path.getsize(out) == 0:
            drop(new)
            job["error"] = job.get("error") or ("Could not process the video: " + ((err or "").strip().splitlines() or ["unknown error"])[-1][:160])
            job["state"] = "error"; return
        if os.path.getsize(out) > MAX_MB * 1048576:
            drop(new); job["error"] = "The result is larger than the %d MB limit." % MAX_MB; job["state"] = "error"; return
        title = clean_title("%s - %s" % (label, item["title"]))
        with lock:
            files[new] = {"path": out, "title": title, "ts": time.time(), "alts": [], "host": item.get("host", ""), "meta": item.get("meta") or {}}
        w, h = probe_size(out)
        job["result"] = dict(id=new, url="/media/" + new, title=title, size=os.path.getsize(out), ext="mp4", audio=False,
                             duration=probe_duration(out), height=h, asked="", thumbnail=None, others=[], meta=item.get("meta") or {})
        job["pct"] = 100.0; job["state"] = "done"
        track("tool_edit", item.get("host", ""))
    except Exception as e:
        drop(new)
        job["error"] = "Could not process the video: " + str(e)[:120]; job["state"] = "error"
    finally:
        slots.release()


@app.route("/api/edit", methods=["POST"])
@need_auth
def edit_start():
    if not auth_ok():
        return jsonify(error="Please sign in first.", auth_required=True), 403
    b = request.get_json(silent=True) or {}
    item = _item_or_404(str(b.get("id") or ""))
    if not item:
        return jsonify(error="File expired. Paste the link again."), 404
    if os.path.splitext(item["path"])[1].lower() in (".mp3", ".m4a", ".opus", ".ogg", ".wav", ".gif"):
        return jsonify(error="The editor works on videos, not on audio files."), 400
    if not shutil.which("ffmpeg"):
        return jsonify(error="ffmpeg is not available on this machine.", client=True), 501
    if not rate_ok("tool"):
        return jsonify(error="Too many tool requests. Please wait a few minutes and try again."), 429
    dur = probe_duration(item["path"]) or 0
    start, end = _f(b, "start", 0.0, 0.0, 1e6), _f(b, "end", dur, 0.0, 1e6)
    if dur:
        end = min(end, dur)
    if end - start < 0.3:
        return jsonify(error="The end time must be after the start time."), 400
    if int(_f(b, "enhance", 0, 0, 3)) and (end - start) > ENHANCE_MAX_MIN * 60:
        return jsonify(error="Enhance works on videos up to %d minutes. Cut a shorter part first." % ENHANCE_MAX_MIN), 400
    if cache_full():
        return jsonify(error="Server storage is full right now. Try again in a few minutes."), 503
    if not slots.acquire(blocking=False):
        return jsonify(error="Server is busy with other jobs. Try again in a minute."), 503
    for k in [k for k, v in jobs.items() if time.time() - v["ts"] > 3600]:
        jobs.pop(k, None)
    jid = uuid.uuid4().hex[:12]
    jobs[jid] = {"state": "queued", "pct": 0.0, "eta": None, "ts": time.time()}
    label = "Enhanced" if (int(_f(b, "enhance", 0, 0, 3)) and b.get("only_enhance")) else "Edited"
    threading.Thread(target=_edit_worker, args=(jid, item, b, label), daemon=True).start()
    return jsonify(job=jid)


@app.route("/api/job/<jid>")
@need_auth
def job_status(jid):
    j = jobs.get(jid)
    if not j:
        return jsonify(error="Job not found."), 404
    return jsonify(state=j["state"], pct=round(j["pct"], 1), eta=j.get("eta"), error=j.get("error"), result=j.get("result"))


@app.route("/api/job/<jid>/cancel", methods=["POST"])
@need_auth
def job_cancel(jid):
    j = jobs.get(jid)
    if j:
        j["cancel"] = True
        try:
            if j.get("proc"): j["proc"].kill()
        except Exception:
            pass
    return jsonify(ok=True)


def serve(host, port):
    """Production-grade server for the desktop / Android app (the Flask dev server is only a fallback)."""
    try:
        from waitress import serve as _serve
    except ImportError:
        app.run(host=host, port=port, threaded=True, use_reloader=False)
        return
    _serve(app, host=host, port=port, threads=8, channel_timeout=3600, cleanup_interval=30, ident="errorhub")


threading.Thread(target=lambda: (ytdlp(), get_cffi()), daemon=True).start()  # warm up while the page is loading


if __name__ == "__main__":
    serve("0.0.0.0", int(os.environ.get("PORT", 10000)))
