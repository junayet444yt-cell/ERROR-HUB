"""Starts the downloader (Flask) inside the Android app, on 127.0.0.1."""
import os, subprocess, threading

_started = False


def _setup_ffmpeg(native_dir, files_dir):
    """The apk ships a static ffmpeg as libffmpeg.so (the only place Android lets an app run a program from).
    If it runs, put it on PATH as 'ffmpeg' so videos with separate sound (Reddit, Facebook HD, YouTube ...) can be merged."""
    lib = os.path.join(native_dir or "", "libffmpeg.so")
    if not os.path.exists(lib):
        return False
    try:
        b = os.path.join(files_dir, "bin")
        os.makedirs(b, exist_ok=True)
        link = os.path.join(b, "ffmpeg")
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(lib, link)
        ok = subprocess.run([link, "-version"], capture_output=True, timeout=20).returncode == 0
        if ok:
            os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")
        return ok
    except Exception:
        return False


def _setup_qjs(native_dir, files_dir):
    """QuickJS (a tiny JavaScript engine) is shipped like ffmpeg. yt-dlp needs a JavaScript engine for YouTube."""
    lib = os.path.join(native_dir or "", "libqjs.so")
    if not os.path.exists(lib):
        return ""
    try:
        b = os.path.join(files_dir, "bin")
        os.makedirs(b, exist_ok=True)
        link = os.path.join(b, "qjs")
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(lib, link)
        out = subprocess.run([link, "--help"], capture_output=True, timeout=20)
        return link if b"QuickJS" in (out.stdout + out.stderr) else ""
    except Exception:
        return ""


def _cookie_key(ln):
    p = ln.split("\t")
    return (p[0].lower().lstrip("#").replace("HttpOnly_", "").replace("httponly_", ""), p[2], p[5]) if len(p) >= 7 else None


def _setup_cookies(files_dir):
    """Cookies built into the apk (bundled_cookies.py, written by the build) are merged into cookies.txt.
    Cookies saved by the in-app login (Settings > Login) are newer and win for the same cookie."""
    try:
        import base64, bundled_cookies
        bundled = base64.b64decode(bundled_cookies.DATA).decode("utf-8", "ignore").splitlines()
    except Exception:
        return
    dst = os.path.join(files_dir, "cookies.txt")
    rows = {}
    def take(lines):
        for ln in lines:
            ln = ln.rstrip("\r\n")
            if (ln.startswith("#") and not ln.startswith("#HttpOnly_")) or not ln.strip():
                continue
            k = _cookie_key(ln)
            if k:
                rows[k] = ln
    take(bundled)
    try:
        take(open(dst, encoding="utf-8", errors="ignore").read().splitlines())
    except Exception:
        pass
    try:
        with open(dst, "w", encoding="utf-8") as f:
            f.write("# Netscape HTTP Cookie File\n" + "\n".join(rows.values()) + "\n")
    except Exception:
        pass


def start(port, cache_dir, static_dir, files_dir, native_dir="", edition=""):
    global _started
    if _started:
        return
    _started = True
    os.environ.update({"VCACHE": cache_dir, "STATIC_DIR": static_dir, "RATE_MAX": "100000", "MAX_JOBS": "2", "HOME": files_dir, "COOKIES_FILE": os.path.join(files_dir, "cookies.txt"), "ERRORHUB_ANDROID": "1", "ERRORHUB_PLATFORM": "apk", "DATA_DIR": files_dir, "ERRORHUB_EDITION": edition or ""})
    try:  # make sure HTTPS works on Android
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except Exception:
        pass
    _setup_cookies(files_dir)
    _setup_ffmpeg(native_dir, files_dir)
    q = _setup_qjs(native_dir, files_dir)
    if q:
        os.environ["QJS_PATH"] = q
    import app as server
    threading.Thread(target=lambda: server.serve("127.0.0.1", int(port)), daemon=True).start()
