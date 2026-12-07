"""Game mode (gamemode.py): manual on/off, flag file for Beam, held balloons, hooks, detection call.
In-process pieces + a throwaway hub on port 7874.   python tests/game_test.py"""
import json, os, subprocess, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="qt-game-")
os.environ["QT_SUITE_DATA"] = tmp
sys.path.insert(0, HERE)
import gamemode  # noqa: E402
ok = True
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok &= bool(c)

calls = []
gamemode.on_change(lambda on: calls.append(on))
check("detect() runs and answers", isinstance(gamemode.detect(), tuple))
gamemode.set_mode("on")
check("manual on -> active + flag file", gamemode.S["active"] and os.path.exists(gamemode.FLAG))
check("hook told: on", calls == [True])
check("balloon held while on", gamemode.hold("Reminder", "stretch") is True and gamemode.status()["held"] == 1)
gamemode.set_mode("off")
check("off -> inactive, flag gone, hook told", not gamemode.S["active"] and not os.path.exists(gamemode.FLAG) and calls == [True, False])
check("held list emptied after", gamemode.status()["held"] == 0 and gamemode.hold("x", "y") is False)
check("bad mode refused", gamemode.set_mode("turbo")[0] == 400)
gamemode.set_mode("auto")
check("mode saved", json.load(open(gamemode.CFG))["mode"] == "auto")

import io, urllib.request as _u
_real = _u.urlopen
class _R(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass
_u.urlopen = lambda *a, **k: _R(json.dumps({"games": [{"name": "Steam", "kind": "app", "running": True}, {"name": "Need for Speed Heat", "kind": "game", "running": True}]}).encode())
check("Launchpad's running game is seen (apps skipped)", gamemode.launchpad_game() == "Need for Speed Heat")
_u.urlopen = lambda *a, **k: (_ for _ in ()).throw(OSError("down"))
check("Launchpad down -> no game", gamemode.launchpad_game() == "")
_u.urlopen = _real

# the hub's API
PORT = 7874
env = dict(os.environ, QT_SUITE_PORT=str(PORT), QT_SUITE_DATA=os.path.join(tmp, "hub"), QT_KIT_NO_PHONE="1", QT_KIT_PHONE_PORT="7875", QT_KIT_PARTY_PORT="7876")
p = subprocess.Popen([sys.executable, "app.py", "--no-window"], cwd=HERE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = f"http://127.0.0.1:{PORT}"
def call(path, body=None, origin=B):
    req = urllib.request.Request(B + path, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json", "Origin": origin})
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, {}
try:
    for _ in range(60):
        try: call("/api/game"); break
        except Exception: time.sleep(0.3)
    s, d = call("/api/game")
    check("GET /api/game", s == 200 and d["mode"] in ("auto", "on", "off"))
    s, d = call("/api/game", {"mode": "on"})
    check("POST on", s == 200 and d["active"])
    check("hub wrote its flag", os.path.exists(os.path.join(tmp, "hub", "gamemode.flag")))
    s, _ = call("/api/game", {"mode": "off"}, origin="http://evil.example")
    check("cross-site POST refused", s == 403)
    s, d = call("/api/game", {"mode": "auto"})
    check("back to auto", s == 200 and d["mode"] == "auto")
finally:
    p.kill()
print("ALL PASSED" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
