"""QT Party - couch party games. The PC is the big screen, phones are the controllers.

Serves http://0.0.0.0:7866 so phones can join over Wi-Fi or Tailscale.
  On this PC:   /        the big screen (TV view)
  On a phone:   /        the controller (join with the 4-letter room code)
Only this PC can run the show (start games, kick, skip): those calls must come
from 127.0.0.1. Phones only ever talk through their own join token.

Game rules live in engine/ (pure Python, no network). This file is only the
transport: HTTP + Server-Sent Events, a 10 Hz clock, and the hall of fame file.
Env: PARTY_PORT (default 7866), PARTY_DATA (default %LOCALAPPDATA%\\QT Party).
"""
import ipaddress
import json
import mimetypes
import os
import random
import socket
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from engine import Room  # noqa: E402

VERSION = "1.0.0"
PORT = int(os.environ.get("PARTY_PORT", "7866"))
STATIC = os.path.join(HERE, "static")
DATA = os.environ.get("PARTY_DATA") or os.path.join(os.environ.get("LOCALAPPDATA", HERE), "QT Party")
HALL = os.path.join(DATA, "hall.json")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/manifest+json", ".webmanifest")

LOCK = threading.RLock()
COND = threading.Condition(LOCK)
STATE = {"v": 0, "streams": {}, "tv": 0}
JOIN_FAILS = {}   # ip -> times of wrong room codes
ROOM = Room(random.Random(), time.time())
OFFLINE_GRACE = 6.0


def bump():
    with COND:
        STATE["v"] += 1
        COND.notify_all()


# ------------------------------------------------------------------ hall of fame --
def load_hall():
    try:
        with open(HALL, encoding="utf-8") as f:
            h = json.load(f)
            if isinstance(h, dict):
                return h
    except (OSError, ValueError):
        pass
    return {}


HALL_DATA = load_hall()


def save_hall():
    try:
        os.makedirs(DATA, exist_ok=True)
        tmp = HALL + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(HALL_DATA, f, ensure_ascii=False, indent=1)
        os.replace(tmp, HALL)
    except OSError:
        pass


def on_game_over(last, names):
    h = HALL_DATA
    h["games"] = h.get("games", 0) + 1
    wins = h.setdefault("wins", {})
    for w in last.get("winners", []):
        if w in names:
            wins[names[w]] = wins.get(names[w], 0) + 1
    best = (last.get("extra") or {}).get("best_ms") or {}
    zb = h.setdefault("zap_best", {})
    for pid, ms in best.items():
        n = names.get(pid)
        if n and ms and (n not in zb or ms < zb[n]):
            zb[n] = ms
    save_hall()


ROOM.on_game_over = on_game_over


def hall_view():
    h = HALL_DATA
    wins = sorted(h.get("wins", {}).items(), key=lambda kv: -kv[1])[:5]
    zap = sorted(h.get("zap_best", {}).items(), key=lambda kv: kv[1])[:3]
    return {"games": h.get("games", 0), "wins": wins, "zap": zap}


# ---------------------------------------------------------------------- network --
def addresses():
    """LAN first (for the QR), then Tailscale."""
    found = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.168.0.1", 9))  # no packet is sent; this just picks the outgoing interface
        found.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(info[4][0])
    except OSError:
        pass
    lan, ts = [], []
    for a in dict.fromkeys(found):
        ip = ipaddress.ip_address(a)
        if ip in ipaddress.ip_network("100.64.0.0/10"):
            ts.append(a)
        elif ip.is_private and not ip.is_loopback and not a.startswith("169.254."):
            lan.append(a)
    return lan, ts


def tick_loop():
    while True:
        time.sleep(0.1)
        now = time.time()
        with LOCK:
            changed = ROOM.tick(now)
            # players whose phone dropped off for a while are shown as away
            for pid, p in list(ROOM.players.items()):
                if p.online and STATE["streams"].get(pid, 0) == 0 and now - p.seen > OFFLINE_GRACE:
                    changed |= ROOM.set_online(pid, False, now)
        if changed:
            bump()


# ---------------------------------------------------------------------- handler --
class H(BaseHTTPRequestHandler):
    server_version = "QT"
    sys_version = ""   # no Python version in the Server header
    protocol_version = "HTTP/1.1"
    server_version = "QTParty/" + VERSION
    timeout = 45   # a phone that connects and never talks can't pin a thread forever (the streams send every few seconds)

    def log_message(self, *a):
        pass

    def local(self):
        """True for this PC's own browser (the TV screen and QT Suite)."""
        try:
            loop = ipaddress.ip_address(self.client_address[0]).is_loopback
        except ValueError:
            loop = False
        host = self.headers.get("Host", "").rsplit(":", 1)[0].strip("[]")
        return loop and host in ("127.0.0.1", "localhost", "::1")

    def send(self, code, body=b"", ctype="application/json", cache=False):
        if isinstance(body, (dict, list)) or body is None:
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=3600" if cache else "no-store")
        self.send_header("Content-Security-Policy", "frame-ancestors 'self' http://127.0.0.1:7800 http://localhost:7800")   # no clickjacking: only QT Suite may frame this
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def body(self):
        try:
            n = max(0, int(self.headers.get("Content-Length") or 0))
            if n > 256 * 1024:
                return None
            return json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, OSError):
            return None

    def static(self, rel):
        path = os.path.normpath(os.path.join(STATIC, rel))
        if not path.startswith(STATIC + os.sep) or not os.path.isfile(path):
            return self.send(404, {"error": "not found"})
        with open(path, "rb") as f:
            data = f.read()
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith(("javascript", "json", "svg+xml")):
            ctype += "; charset=utf-8"
        self.send(200, data, ctype, cache=rel.endswith((".png", ".woff2")))

    def do_HEAD(self):
        self.do_GET()

    def near(self):
        """Phones on the home network or Tailscale only, never the open internet. The Host must be an address
        (or localhost), so a web page that re-points its own name at this PC (DNS rebinding) gets nowhere."""
        try:
            if ipaddress.ip_address(self.client_address[0].split("%")[0]).is_global:
                return False
        except ValueError:
            return False
        host = self.headers.get("Host", "")
        name = host[1:].split("]")[0] if host.startswith("[") else host.rsplit(":", 1)[0]
        if name != "localhost":
            try:
                ipaddress.ip_address(name)
            except ValueError:
                return False
        return True

    def cross_site(self):
        """Another web site posting into the party from someone's browser."""
        origin = self.headers.get("Origin")
        if origin is not None and urllib.parse.urlsplit(origin).netloc.lower() != self.headers.get("Host", "").lower():
            return True
        return self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none")

    def do_GET(self):
        if not self.near():
            return self.send(403, {"error": "local network only"})
        u = urllib.parse.urlsplit(self.path)
        p = u.path
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if p in ("/", "/index.html"):
            return self.static("tv.html" if self.local() and q.get("pad") != "1" else "pad.html")
        if p in ("/pad", "/play") or (p.startswith("/j/") and len(p) <= 8):
            return self.static("pad.html")
        if p == "/tv":
            return self.static("tv.html") if self.local() else self.send(403, {"error": "The big screen only opens on the party PC."})
        if p == "/favicon.ico":
            return self.static("icon.svg")
        if p.startswith("/static/"):
            return self.static(p[8:])
        if p == "/api/ping":
            return self.send(200, {"ok": True, "app": "qt-party", "version": VERSION, "now": time.time()})
        if p == "/api/info":
            if not self.local():
                return self.send(403, {"error": "local only"})
            lan, ts = addresses()
            with LOCK:
                code = ROOM.code
            urls = [f"http://{a}:{PORT}/j/{code}" for a in lan]
            return self.send(200, {"code": code, "lan": urls, "tailscale": [f"http://{a}:{PORT}/j/{code}" for a in ts],
                                   "hall": hall_view(), "version": VERSION})
        if p == "/api/stream":
            return self.stream(q)
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.near():
            return self.send(403, {"error": "local network only"})
        if self.cross_site():
            return self.send(403, {"ok": False, "msg": "Refused: that came from another web site."})
        p = urllib.parse.urlsplit(self.path).path
        b = self.body()
        if not isinstance(b, dict):
            return self.send(400, {"ok": False, "msg": "Bad request."})
        now = time.time()
        if p == "/api/join":
            ip = self.client_address[0]
            with LOCK:
                tries = [t for t in JOIN_FAILS.get(ip, ()) if now - t < 300]
                JOIN_FAILS[ip] = tries
                if len(tries) >= 20:   # guessing room codes
                    return self.send(429, {"ok": False, "msg": "Too many wrong codes. Wait a few minutes."})
                if str(b.get("room", "")).strip().upper() != ROOM.code and b.get("token") not in ROOM.by_token:
                    tries.append(now)
                    if len(JOIN_FAILS) > 2000:
                        JOIN_FAILS.clear()
                    return self.send(404, {"ok": False, "msg": "No party with that code. Check the code on the TV."})
                player, err = ROOM.join(b.get("name"), b.get("avatar"), b.get("token"), now)
                if err:
                    return self.send(409, {"ok": False, "msg": err})
                out = {"ok": True, "token": player.token, "pid": player.pid, "code": ROOM.code}
            bump()
            return self.send(200, out)
        if p == "/api/input":
            with LOCK:
                pid = ROOM.by_token.get(b.get("token"))
                if not pid:
                    return self.send(401, {"ok": False, "gone": True, "msg": "You're not in this party any more."})
                changed = ROOM.input(pid, b, now)
            if changed:
                bump()
            return self.send(200, {"ok": True})
        if p == "/api/leave":
            with LOCK:
                pid = ROOM.by_token.get(b.get("token"))
                changed = bool(pid) and ROOM.remove(pid)
            if changed:
                bump()
            return self.send(200, {"ok": True})
        if p == "/api/tv":
            if not self.local() or self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
                return self.send(403, {"ok": False, "msg": "Only the party PC can do that."})
            with LOCK:
                changed, err = ROOM.board_cmd(b, now)
            if changed:
                bump()
            return self.send(200 if not err else 409, {"ok": not err, "msg": err})
        return self.send(404, {"ok": False})

    # Server-Sent Events: one long response per screen, a full view on every change
    def stream(self, q):
        tv = q.get("tv") == "1"
        if tv and not self.local():
            return self.send(403, {"error": "local only"})
        pid = None
        if not tv:
            with LOCK:
                pid = ROOM.by_token.get(q.get("token"))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "frame-ancestors 'self' http://127.0.0.1:7800 http://localhost:7800")   # no clickjacking: only QT Suite may frame this
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True
        if not tv and not pid:
            # unknown seat: say so in-stream, so the phone shows the join screen instead of retrying
            self.wfile.write(b"event: gone\ndata: {}\n\n")
            return
        with LOCK:
            key = "tv" if tv else pid
            STATE["streams"][key] = STATE["streams"].get(key, 0) + 1
            if pid and ROOM.set_online(pid, True, time.time()):
                STATE["v"] += 1
                COND.notify_all()
        sent_v, ink_turn, ink_sent, last_beat = -1, None, 0, time.time()
        try:
            self.wfile.write(b"retry: 1500\n\n")
            while True:
                with COND:
                    COND.wait_for(lambda: STATE["v"] != sent_v, timeout=12)
                    now = time.time()
                    if pid and pid not in ROOM.players:
                        payload = [("gone", {"code": ROOM.code})]
                    else:
                        payload = []
                        if STATE["v"] != sent_v:
                            sent_v = STATE["v"]
                            view = ROOM.view_board(now) if tv else ROOM.view_pad(pid, now)
                            payload.append(("state", view))
                            g = ROOM.game
                            if g is not None and getattr(g, "ink_turn", None) is not None:
                                if g.ink_turn != ink_turn:
                                    ink_turn, ink_sent = g.ink_turn, 0
                                if len(g.ink) > ink_sent:
                                    payload.append(("ink", {"turn": ink_turn, "from": ink_sent, "ops": g.ink[ink_sent:]}))
                                    ink_sent = len(g.ink)
                out = b""
                for ev, data in payload:
                    out += f"event: {ev}\ndata: {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}\n\n".encode()
                if not out and time.time() - last_beat > 10:
                    out = b": beat\n\n"
                if out:
                    self.wfile.write(out)
                    self.wfile.flush()
                    last_beat = time.time()
                    time.sleep(0.025)  # let a burst of changes (mash taps, ink) land as one update
                if payload and payload[0][0] == "gone":
                    return
        except (OSError, ValueError):
            pass
        finally:
            with LOCK:
                STATE["streams"][key] = max(0, STATE["streams"].get(key, 1) - 1)
                if pid in ROOM.players:
                    ROOM.players[pid].seen = time.time()  # the grace timer starts now


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def main():
    url = f"http://127.0.0.1:{PORT}/"
    try:
        srv = Server(("0.0.0.0", PORT), H)
    except OSError:
        # already running: just show it
        if "--no-window" not in sys.argv:
            webbrowser.open(url)
        return
    threading.Thread(target=tick_loop, daemon=True).start()
    if "--no-window" not in sys.argv:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
