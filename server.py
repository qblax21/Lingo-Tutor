"""Serves index.html and forwards /api/* to the local Ollama, so only this one port is exposed.
Listens on localhost and the Tailscale address only (not your regular Wi-Fi/LAN)."""
import json, os, subprocess, sys, threading, urllib.request, urllib.error
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(os.environ.get("LINGO_PORT", 8090))
OLLAMA = os.environ.get("LINGO_OLLAMA", "http://127.0.0.1:11434")
HTML = Path(__file__).with_name("index.html")
DATA = Path(os.environ.get("LINGO_DATA") or Path(__file__).with_name("data.json"))  # your cards, chat and settings; git-ignored
_datalock = threading.Lock()


def _backup():
    """Keep the previous data.json as data.bak, at most once an hour, so a bad save can be undone by hand."""
    import shutil, time
    bak = DATA.with_suffix(".bak")
    if DATA.exists() and (not bak.exists() or time.time() - bak.stat().st_mtime > 3600):
        shutil.copyfile(DATA, bak)


def _load():
    """The saved data as {v:2, people:{...}}. Call with _datalock held."""
    try:
        d = json.loads(DATA.read_bytes()) if DATA.exists() else {}
    except ValueError:
        d = {}
    if d.get("v") == 2:
        return d
    if d.get("v") == 1:   # one person's data, from before there were people: that person is Quinn
        p = {k: v for k, v in d.items() if k != "v"}
        p["name"] = "Quinn"
        return {"v": 2, "people": {"quinn": p}}
    return d   # empty, or an even older shape that the page converts itself


def _write(db):
    _backup()
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(db), encoding="utf-8")
    tmp.replace(DATA)  # atomic, so a crash can't leave half a file


STATIC = {
    "index.html": "text/html; charset=utf-8",
    "logo.svg": "image/svg+xml",
    "apple-touch-icon.png": "image/png",
    "icon-512.png": "image/png",
    "manifest.webmanifest": "application/manifest+json",
    "path-data.js": "text/javascript; charset=utf-8",
    "stories-data.js": "text/javascript; charset=utf-8",
}


# ---- local voice: Whisper (listening) + Piper (speaking). Needs voice-venv; loaded on first use. ----
PREFER = {"pt": "pt_PT"}  # European Portuguese over Brazilian when both are installed
VOICE_DIR = Path(__file__).with_name("voices")
_lock = threading.Lock()
_whisper = None
_piper = {}


ALIASES = {"portugu": "pt", "german": "de", "deutsch": "de", "aleman": "de", "alemao": "de", "spanish": "es",
           "espanol": "es", "castellano": "es", "french": "fr", "francais": "fr", "frances": "fr", "italian": "it",
           "italiano": "it", "japanese": "ja", "nihongo": "ja", "korean": "ko", "chinese": "zh", "mandarin": "zh",
           "russian": "ru", "arabic": "ar", "hindi": "hi", "dutch": "nl", "nederlands": "nl", "turkish": "tr",
           "polish": "pl", "swedish": "sv", "greek": "el", "english": "en"}


def _norm(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c)).strip().lower()


def iso(lang):
    """'German', 'Europeu Portugues', 'pt-PT', 'Deutsch' ... -> two-letter code (None if unknown)."""
    import re
    s = _norm(lang)
    if re.fullmatch(r"[a-z]{2}([-_][a-z]{2})?", s):
        return s[:2]
    return next((v for k, v in ALIASES.items() if k in s), None)


def _add_cuda_dlls():
    import os, site
    for base in site.getsitepackages():
        for d in (Path(base) / "nvidia").glob("*/bin"):
            os.add_dll_directory(str(d))
            os.environ["PATH"] = str(d) + os.pathsep + os.environ["PATH"]


def _load_whisper():  # call with _lock held
    global _whisper
    if _whisper is None:
        _add_cuda_dlls()
        from faster_whisper import WhisperModel
        try:
            _whisper = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
        except Exception as e:
            print("GPU unavailable for Whisper, using CPU:", e, flush=True)
            _whisper = WhisperModel("small", device="cpu", compute_type="int8")
    return _whisper


def transcribe(audio, lang):
    import io
    with _lock:
        segs, _ = _load_whisper().transcribe(io.BytesIO(audio), language=iso(lang), vad_filter=True, beam_size=5)
        return " ".join(s.text.strip() for s in segs).strip()


def _tokens(text):
    import re
    return [t for t in re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|\d+", text.casefold())]


def score_pronunciation(audio, lang, target):
    """Compare what Whisper hears against the target sentence, word by word.
    Whisper tends to 'autocorrect' mumbling into plausible words, so this is a clarity check, not a phoneme-level grade."""
    import io, difflib
    with _lock:
        segs, _ = _load_whisper().transcribe(io.BytesIO(audio), language=iso(lang), vad_filter=True, beam_size=5,
                                             word_timestamps=True, condition_on_previous_text=False, temperature=0)
        heard = [(t, w.probability) for s in segs for w in (s.words or []) for t in _tokens(w.word)]
    want = _tokens(target)
    hw = [h for h, _ in heard]
    out, extra = [], []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, want, hw, autojunk=False).get_opcodes():
        if op == "equal":
            for i, j in zip(range(a1, a2), range(b1, b2)):
                p = heard[j][1]
                out.append({"word": want[i], "heard": hw[j], "status": "ok" if p >= 0.6 else "unsure", "prob": round(p, 2)})
        elif op == "replace":
            for k in range(max(a2 - a1, b2 - b1)):
                i, j = a1 + k, b1 + k
                if i < a2 and j < b2:
                    r = difflib.SequenceMatcher(None, want[i], hw[j]).ratio()
                    out.append({"word": want[i], "heard": hw[j], "status": "close" if r >= 0.7 else "wrong", "prob": round(heard[j][1], 2)})
                elif i < a2:
                    out.append({"word": want[i], "heard": "", "status": "missed", "prob": 0})
                else:
                    extra.append(hw[j])
        elif op == "delete":
            out += [{"word": w, "heard": "", "status": "missed", "prob": 0} for w in want[a1:a2]]
        else:
            extra += hw[b1:b2]
    pts = {"ok": 1, "unsure": 0.75, "close": 0.5, "wrong": 0, "missed": 0}
    score = round(100 * sum(pts[w["status"]] for w in out) / max(len(out), 1))
    return {"words": out, "heard": " ".join(hw), "extra": extra, "score": score}


# ---- article import: fetch a web page and pull out its readable text (the page is only downloaded; nothing about you is sent) ----
MAX_PAGE = 2_000_000


def _check_public(url):
    """Only http(s) links to public internet addresses: never this PC, the home network or Tailscale."""
    import ipaddress, socket
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("Only http and https links work.")
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise ValueError("Could not find that website.")
    for info in infos:
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ValueError("That link points to a private address on this network, so it is not fetched.")


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_public(newurl)  # every hop is checked, so a redirect cannot lead inside the network
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _page_text(html):
    from html.parser import HTMLParser

    class P(HTMLParser):
        SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg", "iframe", "button", "select", "figcaption"}
        PARA = {"p", "h1", "h2", "h3", "li", "blockquote"}

        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.skip = self.article = 0
            self.title, self.in_title = "", False
            self.buf, self.alls, self.arts = None, [], []

        def handle_starttag(self, tag, attrs):
            if tag in self.SKIP:
                self.skip += 1
            elif tag == "title":
                self.in_title = True
            elif tag == "article":
                self.article += 1
            elif tag in self.PARA and not self.skip:
                self._flush()
                self.buf = []

        def handle_endtag(self, tag):
            if tag in self.SKIP:
                self.skip = max(0, self.skip - 1)
            elif tag == "title":
                self.in_title = False
            elif tag == "article":
                self.article = max(0, self.article - 1)
            elif tag in self.PARA:
                self._flush()

        def handle_data(self, d):
            if self.in_title:
                self.title += d
            elif self.buf is not None and not self.skip:
                self.buf.append(d)

        def _flush(self):
            if self.buf is not None:
                t = " ".join("".join(self.buf).split())
                if len(t) >= 25 or (t and len(t.split()) >= 3):
                    self.alls.append(t)
                    if self.article:
                        self.arts.append(t)
            self.buf = None

    p = P()
    p.feed(html)
    p._flush()
    paras = p.arts if len(p.arts) >= 3 else p.alls
    return " ".join(p.title.split()), "\n\n".join(paras)


def fetch_article(url):
    import re
    url = (url or "").strip()
    _check_public(url)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; LingoTutor/1.0)", "Accept": "text/html,text/plain;q=0.9"})
    with urllib.request.build_opener(_SafeRedirect).open(req, timeout=15) as r:
        ctype = r.headers.get("Content-Type", "")
        if "html" not in ctype and "text" not in ctype:
            raise ValueError("That link is not a web page or a text file.")
        raw = r.read(MAX_PAGE + 1)
        charset = r.headers.get_content_charset()
    if len(raw) > MAX_PAGE:
        raise ValueError("That page is too large.")
    if not charset:
        m = re.search(rb"charset=[\"']?([\w-]+)", raw[:3000])
        charset = m.group(1).decode() if m else "utf-8"
    try:
        text = raw.decode(charset, "replace")
    except LookupError:
        text = raw.decode("utf-8", "replace")
    title, body = _page_text(text) if "html" in ctype else ("", text.strip())
    if len(body) < 80:
        raise ValueError("Could not find readable text on that page. Paste the text instead.")
    return {"title": title[:120], "text": body[:20000]}


def synthesize(text, lang, slow=False, speed=1.0):
    import io, wave
    from piper import PiperVoice, SynthesisConfig
    code = iso(lang)
    pref = "pt_BR" if code == "pt" and "braz" in _norm(lang) else PREFER.get(code, "\0")
    models = sorted(VOICE_DIR.glob(f"{code}_*.onnx"), key=lambda p: not p.name.startswith(pref)) if code else []
    if not models:
        raise RuntimeError(f"no Piper voice installed for '{lang}' (put a .onnx voice in the voices folder)")
    try:
        speed = min(1.5, max(0.5, float(speed)))
    except (TypeError, ValueError):
        speed = 1.0
    scale = (1.5 if slow else 1.0) / speed  # Piper: length_scale above 1 = slower; "slow" is a further 1.5x slower than the chosen speed
    with _lock:
        voice = _piper.get(models[0])
        if voice is None:
            voice = _piper[models[0]] = PiperVoice.load(str(models[0]))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            voice.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=scale) if abs(scale - 1.0) > 0.01 else None)
    return buf.getvalue()


def _voice_state():
    """Is local voice usable? (Checks the pieces are installed; it does not load the models.)"""
    import importlib.util as u
    missing = [m for m in ("faster_whisper", "piper") if not u.find_spec(m)]
    if not any(VOICE_DIR.glob("*.onnx")):
        missing.append("voices")
    return {"local": not missing, "missing": missing}


_ollama_down_since = 0.0
_ollama_tried = 0.0


def _revive_ollama():
    """Called when the page asks for the status and Ollama does not answer: start it, or restart it if its process is stuck.
    Only for a local Ollama on Windows, and at most once a minute."""
    import time
    global _ollama_tried
    exe = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    if os.name != "nt" or not exe.exists() or urlparse(OLLAMA).hostname not in ("127.0.0.1", "localhost") or time.time() - _ollama_tried < 60:
        return
    running = "ollama.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq ollama.exe", "/NH"], capture_output=True, text=True).stdout.lower()
    if running and time.time() - _ollama_down_since < 30:
        return  # it may just be starting up: give it 30 seconds before calling it stuck
    _ollama_tried = time.time()
    if running:
        subprocess.run(["taskkill", "/F", "/IM", "ollama.exe"], capture_output=True)
        time.sleep(2)
    subprocess.Popen([str(exe), "serve"], creationflags=0x08000008, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _ollama_state():
    global _ollama_down_since
    import time
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=2) as r:
            _ollama_down_since = 0.0
            return {"up": True, "models": [m.get("name", "") for m in json.load(r).get("models", [])]}
    except Exception:
        _ollama_down_since = _ollama_down_since or time.time()
        try:
            _revive_ollama()
        except Exception:
            pass
        return {"up": False, "models": []}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/voice":
            return self._send(200, json.dumps(_voice_state()).encode())
        if self.path == "/health":   # what the status dots in the page show
            return self._send(200, json.dumps({"server": True, "ollama": _ollama_state(), "voice": _voice_state()}).encode())
        if self.path == "/data":
            with _datalock:
                return self._send(200, json.dumps(_load()).encode())
        name ="index.html" if self.path == "/" else self.path.lstrip("/")
        if name in STATIC and (HTML.parent / name).exists():
            self._send(200, (HTML.parent / name).read_bytes(), STATIC[name])
        else:
            self._send(404, b"not found", "text/plain")

    def _person_id(self):
        import re
        m = re.fullmatch(r"/data/([a-z0-9-]{1,40})", self.path)
        return m.group(1) if m else None

    def do_PUT(self):
        pid = self._person_id()
        if self.path == "/data":   # a page with older code saving everything as one blob: refuse, it would overwrite everyone
            return self._send(409, b'{"error":"outdated page, reload it"}')
        if not pid:
            return self._send(404, b"not found", "text/plain")
        n = int(self.headers.get("Content-Length", 0))
        if n > 5_000_000:
            return self._send(413, b'{"error":"too large"}')
        body = self.rfile.read(n)
        try:
            person = json.loads(body)
        except ValueError:
            return self._send(400, b'{"error":"bad json"}')
        if not (isinstance(person, dict) and person.get("name") and isinstance(person.get("langs"), dict)):
            return self._send(400, b'{"error":"not a person"}')
        with _datalock:
            db = _load()
            if db.get("v") != 2:   # an older file that could not be converted: keep a copy, then start the new layout
                if db:
                    import shutil
                    shutil.copyfile(DATA, DATA.with_suffix(".old"))
                db = {"v": 2, "people": {}}
            db["people"][pid] = person   # only this person's entry changes, so two people on two devices never overwrite each other
            _write(db)
        self._send(200, b"{}")

    def do_DELETE(self):
        pid = self._person_id()
        if not pid:
            return self._send(404, b"not found", "text/plain")
        with _datalock:
            db = _load()
            if db.get("v") == 2 and pid in db["people"]:
                del db["people"][pid]
                _write(db)
        self._send(200, b"{}")

    def do_POST(self):
        path = urlparse(self.path)
        data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if path.path == "/stt":
            lang = parse_qs(path.query).get("lang", [None])[0]
            try:
                return self._send(200, json.dumps({"text": transcribe(data, lang)}).encode())
            except Exception as e:
                return self._send(503, json.dumps({"error": f"Speech-to-text unavailable: {e}"}).encode())
        if path.path == "/pronounce":
            q = parse_qs(path.query)
            try:
                res = score_pronunciation(data, q.get("lang", [None])[0], q.get("target", [""])[0])
                return self._send(200, json.dumps(res).encode())
            except Exception as e:
                return self._send(503, json.dumps({"error": f"Pronunciation check unavailable: {e}"}).encode())
        if path.path == "/fetch":
            try:
                return self._send(200, json.dumps(fetch_article(json.loads(data).get("url"))).encode())
            except Exception as e:
                msg = str(e) if isinstance(e, ValueError) else f"Could not fetch that link ({type(e).__name__}: {e})"
                return self._send(400, json.dumps({"error": msg}).encode())
        if path.path == "/tts":
            try:
                req = json.loads(data)
                return self._send(200, synthesize(req["text"], req.get("lang", ""), bool(req.get("slow")), req.get("speed", 1.0)), "audio/wav")
            except Exception as e:
                return self._send(503, json.dumps({"error": f"Text-to-speech unavailable: {e}"}).encode())
        if not self.path.startswith("/api/"):
            return self._send(404, b"not found", "text/plain")
        req = urllib.request.Request(OLLAMA + self.path, data=data, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                self._send(r.status, r.read())
        except urllib.error.HTTPError as e:
            self._send(e.code, e.read())
        except Exception as e:
            self._send(502, ('{"error":"Ollama not reachable: %s"}' % e).encode())

    def log_message(self, *a):
        pass


def tailscale_ip():
    try:
        out = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True).stdout.split()
        return out[0] if out else None
    except Exception:
        return None


if __name__ == "__main__":
    hosts = ["127.0.0.1"]
    ts = tailscale_ip()
    if ts:
        hosts.append(ts)
    servers = [ThreadingHTTPServer((h, PORT), Handler) for h in hosts]
    for s in servers[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print("Lingo Tutor running:", ", ".join(f"http://{h}:{PORT}" for h in hosts), flush=True)
    servers[0].serve_forever()
