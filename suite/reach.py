"""QT Suite 30-round layer (Dec 2026): remote-access status, who's connected, service starter.

GET  /api/reach/status     Tailscale (this PC + devices), Sunshine / RDP / QT Remote / Beam, live sessions
POST /api/reach/start     {"id": "beam" | "remote"}  start a tool the laptop needs (hub's own starter)

Read-only except /start. Never touches Tailscale, Sunshine or the firewall (the laptop depends on them).
"""
import json
import os
import re
import subprocess
import threading
import time

TS_EXE = r"C:\Program Files\Tailscale\tailscale.exe"
NOWIN = 0x08000000  # CREATE_NO_WINDOW
_cache = {"t": 0, "v": None}
_lock = threading.Lock()

# local port -> what a connection on it means
SERVICES = [
    ("rdp", "Remote Desktop", (3389,)),
    ("sunshine", "Moonlight (Sunshine)", (47984, 47989, 47990, 48010)),
    ("remote", "QT Remote", (7802,)),
    ("beam", "Beam", (7788, 7787)),
]


def _run(args, timeout=4):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN)
        return r.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _svc(name):
    out = _run(["sc", "query", name], 3)
    if "RUNNING" in out:
        return "running"
    if "STOPPED" in out:
        return "stopped"
    return "missing" if "1060" in out or not out else "other"


def _tailscale():
    if not os.path.exists(TS_EXE):
        return {"installed": False, "online": False, "ip": "", "devices": []}
    try:
        d = json.loads(_run([TS_EXE, "status", "--json"], 5) or "{}")
    except ValueError:
        d = {}
    me = d.get("Self") or {}
    devs = []
    for p in (d.get("Peer") or {}).values():
        ips = p.get("TailscaleIPs") or [""]
        ls = p.get("LastSeen") or ""
        devs.append({"name": p.get("HostName") or p.get("DNSName", "?").split(".")[0], "os": p.get("OS", ""),
                     "online": bool(p.get("Online")), "ip": ips[0],
                     "seen": "" if ls.startswith("0001") else ls})
    devs.sort(key=lambda x: (not x["online"], x["name"].lower()))
    v4 = [i for i in (me.get("TailscaleIPs") or []) if "." in i]
    return {"installed": True, "online": bool(me.get("Online")), "state": d.get("BackendState", ""),
            "ip": v4[0] if v4 else "", "name": me.get("HostName", ""), "devices": devs}


_NET = re.compile(r"^\s*TCP\s+(\S+):(\d+)\s+(\S+):(\d+)\s+(\w+)", re.M)


def _netstat():
    listen, est = set(), []
    for la, lp, ra, rp, st in _NET.findall(_run(["netstat", "-ano", "-p", "TCP"], 5)):
        lp = int(lp)
        if st == "LISTENING":
            listen.add(lp)
        elif st == "ESTABLISHED":
            est.append((la, lp, ra))
    return listen, est


def reach(force=False):
    with _lock:
        if not force and _cache["v"] and time.time() - _cache["t"] < 4:
            return _cache["v"]
    ts = _tailscale()
    listen, est = _netstat()
    names = {d["ip"]: d["name"] for d in ts["devices"] if d["ip"]}
    svc = {"rdp": _svc("TermService"), "sunshine": _svc("SunshineService"), "tailscale": _svc("Tailscale")}
    services = []
    sessions = []
    for sid, label, ports in SERVICES:
        up = any(p in listen for p in ports)
        if sid in svc and svc[sid] != "running":
            up = False
        services.append({"id": sid, "name": label, "up": up, "port": ports[0]})
        seen = set()
        for la, lp, ra in est:
            if lp in ports and ra not in ("127.0.0.1", "::1", "[::1]") and not ra.startswith("[::1"):
                if (sid, ra) in seen:
                    continue
                seen.add((sid, ra))
                sessions.append({"service": sid, "label": label, "from": names.get(ra, ra), "ip": ra,
                                 "tailnet": ra.startswith("100.")})
    laptop = next((d for d in ts["devices"] if d["os"] == "windows" and d["online"]), None)
    ready = ts["online"] and all(s["up"] for s in services if s["id"] in ("rdp", "sunshine"))
    v = {"tailscale": ts, "services": services, "sessions": sessions, "svc": svc,
         "laptop": laptop["name"] if laptop else "", "ready": ready, "t": int(time.time())}
    with _lock:
        _cache.update(t=time.time(), v=v)
    return v


def route_get(path, q):
    if path == "/api/reach/status":
        return 200, reach("force" in q)
    return None


def route_post(path, body, start_tool):
    if path == "/api/reach/start":
        tid = (body or {}).get("id")
        if tid not in ("beam", "remote"):
            return 400, {"error": "only Beam and QT Remote can be started here"}
        start_tool(tid)
        with _lock:
            _cache["v"] = None
        return 200, {"ok": True}
    return None
