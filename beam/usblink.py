"""USB route: a phone on a cable reaches Beam with no Wi-Fi or Tailscale.

Beam listens on 127.0.0.1:USB_PORT and keeps `adb reverse tcp:USB_PORT tcp:USB_PORT` set on every phone
plugged in with USB debugging, so http://127.0.0.1:USB_PORT on the phone lands here. Requests on this port
arrive from 127.0.0.1, so they are NOT treated as this PC: the Beam key is still required.
"""
import os
import shutil
import subprocess
import threading
import time

NOWIN = 0x08000000 if os.name == "nt" else 0
STATE = {"adb": None, "phones": []}   # phones = serials with the reverse in place


def find_adb():
    for d in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk"),
              os.path.join(os.path.expanduser("~"), "Android", "Sdk")):
        if d:
            p = os.path.join(d, "platform-tools", "adb.exe" if os.name == "nt" else "adb")
            if os.path.isfile(p):
                return p
    return shutil.which("adb")


def _run(adb, *args, timeout=8):
    r = subprocess.run([adb, *args], capture_output=True, text=True, timeout=timeout, creationflags=NOWIN)
    return r.stdout


def keep_reversed(port, every=6):
    adb = None if os.environ.get("BEAM_USB_ADB") == "0" else find_adb()   # tests turn adb off
    STATE["adb"] = adb
    if not adb:
        return
    while True:
        try:
            phones = []
            for line in _run(adb, "devices").splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 2 and parts[1] == "device":
                    s = parts[0]
                    if f"tcp:{port}" not in _run(adb, "-s", s, "reverse", "--list"):
                        _run(adb, "-s", s, "reverse", f"tcp:{port}", f"tcp:{port}")
                    phones.append(s)
            STATE["phones"] = phones
        except Exception:
            pass
        time.sleep(every)


def start(app, server_cls, handler_cls, port):
    class UsbHandler(handler_cls):
        @property
        def local(self):   # the phone, through adb: never this PC
            return False

    import socket
    if port == int(app.CFG["port"]):
        return None
    if os.environ.get("BEAM_PORT", "7788") != "7788" and "BEAM_USB_PORT" not in os.environ:
        return None   # a test or sandbox Beam: never take the live USB port or touch plugged-in phones
    with socket.socket() as probe:   # Windows lets a 127.0.0.1 bind sit on top of someone else's 0.0.0.0: don't
        probe.settimeout(0.5)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            print(f"[beam] USB route off (port {port} is taken)")
            return None
    try:
        srv = server_cls(("127.0.0.1", port), UsbHandler)
    except OSError as e:
        print(f"[beam] USB route off (port {port}: {e})")
        return None
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()
    threading.Thread(target=keep_reversed, args=(port,), daemon=True).start()
    return srv
