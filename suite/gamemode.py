"""Game mode (30-round loop, Dec 2026): QT Suite steps aside while a game (or any full-screen app) runs.

While on:  tray balloons and reminders wait (one summary after), Toolkit hotkeys are released so games can use the
           keys, the clipboard watcher and the live wallpaper pause, and the hub page polls less.
           Beam, Sunshine, QT Remote and Tailscale are never touched (the laptop and phone depend on them).
           Beam reads the flag file to hold its phone-notification pop-ups.
Detects:   Windows' own "full-screen app / D3D game / presentation" state, a foreground window that covers its
           whole monitor (borderless games), or a game Launchpad sees running (windowed games too). Explorer, the lock screen and QT's own windows don't count.

GET  /api/game          {mode, active, auto_hit, app, since, held}
POST /api/game          {"mode": "auto" | "on" | "off"}
Settings: %LOCALAPPDATA%\\QT Suite\\gamemode.json   Flag for other QT processes: gamemode.flag (exists = on)
"""
import ctypes
import json
import os
import threading
import time
from ctypes import wintypes as W

DATA = os.environ.get("QT_SUITE_DATA") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "QT Suite")
CFG = os.path.join(DATA, "gamemode.json")
FLAG = os.path.join(DATA, "gamemode.flag")
NOT_GAMES = {"explorer.exe", "lockapp.exe", "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe",
             "textinputhost.exe", "screenclippinghost.exe", "snippingtool.exe", "applicationframehost.exe",
             "msedgewebview2.exe", "pythonw.exe", "python.exe", "sunshine.exe", "dwm.exe", "taskmgr.exe"}

S = {"mode": "auto", "active": False, "auto_hit": False, "app": "", "since": 0, "held": [], "hooks": [], "lock": threading.Lock()}


def _load():
    try:
        with open(CFG, encoding="utf-8") as f:
            m = json.load(f).get("mode")
        if m in ("auto", "on", "off"):
            S["mode"] = m
    except (OSError, ValueError, AttributeError):
        pass


def _save():
    try:
        os.makedirs(DATA, exist_ok=True)
        with open(CFG, "w", encoding="utf-8") as f:
            json.dump({"mode": S["mode"]}, f)
    except OSError:
        pass


# ---------------------------------------------------------------- detection
u32 = ctypes.windll.user32 if os.name == "nt" else None
k32 = ctypes.windll.kernel32 if os.name == "nt" else None


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", W.DWORD), ("rcMonitor", W.RECT), ("rcWork", W.RECT), ("dwFlags", W.DWORD)]


def _exe(hwnd):
    pid = W.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = W.DWORD(520)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value).lower()
    finally:
        k32.CloseHandle(h)
    return ""


def _title(hwnd):
    b = ctypes.create_unicode_buffer(256)
    u32.GetWindowTextW(hwnd, b, 256)
    return b.value


def detect():
    """(is_game_like, app name). Cheap: two Win32 calls and a rectangle compare."""
    if not u32:
        return False, ""
    quns = ctypes.c_int(0)
    try:
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(quns))
    except Exception:
        pass
    hwnd = u32.GetForegroundWindow()
    if not hwnd:
        return False, ""
    exe = _exe(hwnd)
    if exe in NOT_GAMES or _title(hwnd).startswith(("QT ", "QT Suite")):
        return False, ""
    if quns.value in (3, 4):   # QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE
        return True, exe
    r = W.RECT()
    if not u32.GetWindowRect(hwnd, ctypes.byref(r)):
        return False, ""
    mon = u32.MonitorFromWindow(hwnd, 2)
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not mon or not u32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        return False, ""
    m = mi.rcMonitor
    full = r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
    style = u32.GetWindowLongW(hwnd, -16)
    no_caption = not (style & 0x00C00000) == 0x00C00000   # WS_CAPTION
    return (full and no_caption) or quns.value == 2, exe   # 2 = QUNS_BUSY (a full-screen app)


# ---------------------------------------------------------------- what game mode does
def on_change(fn):
    """fn(active: bool) is called when game mode turns on or off. Hub layers register here."""
    S["hooks"].append(fn)


def hold(title, msg):
    """Tray balloons / reminders call this first: True = keep it for later."""
    if not S["active"]:
        return False
    with S["lock"]:
        S["held"].append((title, msg))
        del S["held"][:-50]
    return True


def _flag(on):
    try:
        if on:
            os.makedirs(DATA, exist_ok=True)
            with open(FLAG, "w", encoding="utf-8") as f:
                json.dump({"app": S["app"], "since": S["since"]}, f)
        elif os.path.exists(FLAG):
            os.remove(FLAG)
    except OSError:
        pass


def _set_active(on, app=""):
    if on == S["active"]:
        if on and app:
            S["app"] = app
        return
    S["active"], S["app"] = on, (app if on else "")
    S["since"] = time.time() if on else 0
    _flag(on)
    for fn in list(S["hooks"]):
        try:
            fn(on)
        except Exception as e:
            print("[game] hook failed:", e)
    if not on:
        with S["lock"]:
            held, S["held"] = S["held"], []
        if held:
            try:
                import tray
                t = tray._app.get("tray")
                if t and getattr(t, "hwnd", None):
                    title = "While you played" if len(held) > 1 else held[0][0]
                    msg = "; ".join(m for _, m in held[-4:]) if len(held) > 1 else held[0][1]
                    t.balloon(title, (f"{len(held)} notices: " if len(held) > 1 else "") + msg)
            except Exception:
                pass


def _want():
    if S["mode"] == "on":
        return True, S["app"] or "turned on by hand"
    if S["mode"] == "off":
        return False, ""
    return S["auto_hit"], S["app_seen"]


S["app_seen"] = ""


def launchpad_game():
    """Name of a game Launchpad sees running (it tracks playtime), or "". Catches windowed games too."""
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:7790/api/library", timeout=1.5) as r:
            d = json.loads(r.read())
    except Exception:
        return ""
    games = d.get("games", []) if isinstance(d, dict) else d
    for g in games if isinstance(games, list) else []:
        if isinstance(g, dict) and g.get("running") and g.get("kind", "game") == "game":
            return str(g.get("name") or "a game")
    return ""


def _loop():
    hits, n, lp = 0, 0, ""
    while True:
        try:
            g, app = detect()
        except Exception:
            g, app = False, ""
        if n % 5 == 0:   # every 15 s: Launchpad's own running-game check
            lp = launchpad_game()
        n += 1
        if lp and not g:
            g, app, hits = True, lp, max(hits, 1)
        # needs two looks in a row to turn on (alt-tabbing over a full-screen video shouldn't flip it), off at once
        hits = hits + 1 if g else 0
        S["auto_hit"] = hits >= 2 or (S["auto_hit"] and g)
        if g:
            S["app_seen"] = app
        want, why = _want()
        _set_active(want, why)
        time.sleep(3)


def status():
    return {"mode": S["mode"], "active": S["active"], "auto_hit": S["auto_hit"], "app": S["app"],
            "since": int(S["since"]), "held": len(S["held"])}


def set_mode(m):
    if m not in ("auto", "on", "off"):
        return 400, {"error": "mode is auto, on or off"}
    S["mode"] = m
    _save()
    want, why = _want()
    _set_active(want, why)
    return 200, status()


def init():
    _load()
    _flag(False)   # a leftover flag from a crash must not keep Beam quiet
    threading.Thread(target=_loop, name="qt-gamemode", daemon=True).start()


def flag_on(max_age=None):
    """For other QT processes (Beam): is the hub's game mode on right now?"""
    return os.path.exists(FLAG)
