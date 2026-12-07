"""Phone backup: the Beam phone app copies the phone to this PC once a week (and on demand), over
home Wi-Fi or Tailscale. Incremental: only new or changed files move, big files resume where they stopped.

Where it goes (override with %LOCALAPPDATA%\\QT\\phone-backup.json {"root": ...} or BEAM_BACKUP_DIR):
  D:\\10_Backups\\Phone\\<Device>\\
    Mirror\\<phone path>        every file, laid out like the phone (DCIM\\Camera\\..., Download\\...)
    Versions\\YYYY-MM-DD\\...   the old copy of a file that changed on the phone
    Data\\YYYY-MM-DD\\          contacts.vcf, sms.json, calls.json, apps.json from that run
    Runs\\YYYY-MM-DD-HHMM.json  what each run saw (a list of every file on the phone that day)
    backup.db                  the manifest (one row per phone file; deleted-on-phone files stay, flagged)
Files deleted on the phone are never deleted here.

Phone -> PC (key needed)
  GET  /api/backup/hello                    is a run wanted? (asked from the PC), where it goes
  POST /api/backup/begin {device,cats,every} -> {sid}
  POST /api/backup/check {sid,items:[{p,s,m,mid}],done,total}  -> {need:[{p,off}]}
  PUT  /api/backup/file?sid&p&s&m&off&mid   bytes from off to the end (resumable)
  PUT  /api/backup/data/<name>?sid          contacts.vcf | sms.json | calls.json | apps.json
  POST /api/backup/end {sid,complete,errors}
  GET  /api/backup/restore                  files the PC wants put back on the phone
  GET  /api/backup/restore/<id>/file
  POST /api/backup/restore/<id>/done
PC only (127.0.0.1): the restore view (static/backup.html)
  GET  /api/backup/status | ls?dir= | search?q=&cat=&gone=1 | file?p= | thumb?p= | data?day= | sms?day=
  POST /api/backup/request (run now) | restore {paths:[...]} | restore-data {day,name} | reveal {p} | cancel-restore
"""
import datetime
import hashlib
import json
import mimetypes
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time

BUF = 1 << 20
LOCK = threading.RLock()
SESSIONS = {}      # sid -> live info
DATA_NAMES = ("contacts.vcf", "sms.json", "calls.json", "apps.json")
APP = None

CATS = [  # (id, label, test on the phone path)
    ("camera", "Camera", lambda p: p.startswith("DCIM/")),
    ("whatsapp", "WhatsApp", lambda p: p.startswith("Android/media/com.whatsapp") or p.startswith("WhatsApp/")),
    ("chats", "Telegram + chats", lambda p: p.startswith("Android/media/org.telegram") or p.startswith("Telegram/")),
    ("pictures", "Pictures", lambda p: p.startswith("Pictures/")),
    ("videos", "Videos", lambda p: p.startswith("Movies/")),
    ("documents", "Documents", lambda p: p.startswith("Documents/") or p.startswith("Download/")),
    ("audio", "Audio", lambda p: p.split("/")[0] in ("Music", "Recordings", "Podcasts", "Audiobooks", "Ringtones",
                                                     "Notifications", "Alarms", "Call")),
]


def cat_of(rel):
    for cid, _, test in CATS:
        if test(rel):
            return cid
    return "other"


def _conf():
    p = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "QT", "phone-backup.json")
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def default_root():
    if os.environ.get("BEAM_BACKUP_DIR"):
        return os.environ["BEAM_BACKUP_DIR"]
    c = _conf()
    if c.get("root"):
        return c["root"]
    if os.path.isdir("D:\\10_Backups"):
        return "D:\\10_Backups\\Phone"
    return os.path.join(os.path.expanduser("~"), "Phone backup")


ROOT = default_root()      # holds one folder per phone
STATE = os.path.join(ROOT, "backup-state.json")


def clean(part):
    part = re.sub(r'[<>:"\\|?*\x00-\x1f]', "_", part).rstrip(" .")
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", part):
        part = "_" + part
    return part[:200] or "_"


def safe_rel(rel):
    """Phone path -> relative Windows path that can't escape the folder."""
    parts = [p for p in str(rel).replace("\\", "/").split("/") if p not in ("", ".", "..")]
    return os.path.join(*[clean(p) for p in parts]) if parts else None


def device_dir(dev):
    return os.path.join(ROOT, clean(re.sub(r"\s+", "-", (dev or "Phone").strip()))[:60])


def state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def set_state(**kw):
    with LOCK:
        s = state()
        s.update(kw)
        os.makedirs(ROOT, exist_ok=True)
        tmp = STATE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f)
        os.replace(tmp, STATE)


def current_dir():
    """The phone folder the restore view shows: the last one that backed up."""
    d = state().get("device_dir")
    if d and os.path.isdir(d):
        return d
    try:
        for n in sorted(os.listdir(ROOT)):
            if os.path.isfile(os.path.join(ROOT, n, "backup.db")):
                return os.path.join(ROOT, n)
    except OSError:
        pass
    return None


SCHEMA = """
CREATE TABLE IF NOT EXISTS file (
  rel TEXT PRIMARY KEY,   -- path on the phone, under /sdcard (DCIM/Camera/x.jpg)
  disk TEXT,              -- path under Mirror\\
  cat TEXT, size INTEGER, m INTEGER,  -- m = modified, ms
  mid INTEGER,            -- MediaStore id (the Lens id) when known
  first REAL, saved REAL, seen REAL, gone REAL, versions INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS file_cat ON file(cat);
CREATE INDEX IF NOT EXISTS file_mid ON file(mid);
CREATE TABLE IF NOT EXISTS run (
  id INTEGER PRIMARY KEY, started REAL, ended REAL, complete INTEGER, device TEXT,
  scanned INTEGER, new INTEGER, changed INTEGER, bytes INTEGER, gone INTEGER, errors INTEGER, data TEXT, trigger TEXT
);
"""


def db(ddir):
    os.makedirs(ddir, exist_ok=True)
    c = sqlite3.connect(os.path.join(ddir, "backup.db"), timeout=15)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def init(app=None):
    global APP
    APP = app
    try:
        os.makedirs(ROOT, exist_ok=True)
    except OSError as e:
        print("[beam] phone backup folder:", e)


def as_int(v, d=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


def incoming(ddir, rel):
    d = os.path.join(ddir, ".incoming")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, hashlib.sha1(rel.encode("utf-8")).hexdigest() + ".part")


def part_off(ddir, rel, size, m):
    """Bytes already here from an upload that stopped, if it was the same file."""
    p = incoming(ddir, rel)
    try:
        with open(p + ".json", encoding="utf-8") as f:
            meta = json.load(f)
        if meta.get("s") == size and meta.get("m") == m:
            n = os.path.getsize(p)
            if n < size:
                return n
    except (OSError, ValueError):
        pass
    for x in (p, p + ".json"):
        try:
            os.remove(x)
        except OSError:
            pass
    return 0


def disk_path(ddir, row_disk):
    return os.path.join(ddir, "Mirror", row_disk)


# ------------------------------------------------------------------ routes ---
def api(h, method, rest, q, app):
    parts = rest.split("/") if rest else []
    arg = lambda k, d="": q.get(k, [d])[0]  # noqa: E731
    local_only = {"status", "ls", "search", "file", "thumb", "data", "sms", "request", "reveal", "restore-data",
                  "cancel-restore", "runs"}
    if parts and parts[0] in local_only and not h.local and not (method == "PUT" and parts[0] == "data"):
        h.drain()
        return h.json({"error": "PC only"}, 403)
    if parts == ["restore"] and method == "POST" and not h.local:
        h.drain()
        return h.json({"error": "PC only"}, 403)

    # ---------------- phone side
    if method == "GET" and parts == ["hello"]:
        s = state()
        return h.json({"requested": s.get("requested") or 0, "root": ROOT, "last": s.get("last_ok") or 0,
                       "restore": len(restore_queue())})

    if method == "POST" and parts == ["begin"]:
        d = h.body_json()
        dev = str(d.get("device") or "")[:60] or app.device_name(h.headers.get("User-Agent"), h.local)
        ddir = device_dir(dev)
        with db(ddir) as c:
            cur = c.execute("INSERT INTO run(started,device,scanned,new,changed,bytes,gone,errors,trigger) VALUES(?,?,0,0,0,0,0,0,?)",
                            (time.time(), dev, str(d.get("trigger") or "")[:20]))
            run_id = cur.lastrowid
        sid = secrets.token_hex(8)
        with LOCK:
            for k in [k for k, v in SESSIONS.items() if time.time() - v["t"] > 12 * 3600]:
                SESSIONS.pop(k, None)
            SESSIONS[sid] = {"t": time.time(), "started": time.time(), "device": dev, "dir": ddir, "run": run_id,
                             "seen": set(), "new": 0, "changed": 0, "bytes": 0, "done": 0, "total": 0, "now": "",
                             "data": {}, "cats": d.get("cats") or [], "every": as_int(d.get("every"), 7)}
        set_state(device=dev, device_dir=ddir, requested=0, running=sid, every=as_int(d.get("every"), 7),
                  cats=d.get("cats") or [], started=time.time())
        return h.json({"sid": sid, "dir": ddir})

    if method == "POST" and parts == ["check"]:
        d = h.body_json()
        ses = SESSIONS.get(d.get("sid") or "")
        if not ses:
            return h.json({"error": "backup expired, start again", "restart": True}, 409)
        need, now = [], time.time()
        with LOCK, db(ses["dir"]) as c:
            for it in d.get("items") or []:
                rel = str(it.get("p") or "").replace("\\", "/").strip("/")
                if not rel or not safe_rel(rel):
                    continue
                size, m = as_int(it.get("s"), -1), as_int(it.get("m"))
                ses["seen"].add(rel)
                row = c.execute("SELECT size, m, disk, gone FROM file WHERE rel=?", (rel,)).fetchone()
                same = row and row["size"] == size and abs((row["m"] or 0) - m) < 2000 \
                    and os.path.exists(disk_path(ses["dir"], row["disk"]))
                if same:
                    c.execute("UPDATE file SET seen=?, gone=NULL, mid=COALESCE(?, mid) WHERE rel=?",
                              (now, as_int(it.get("mid"), None) if it.get("mid") else None, rel))
                else:
                    need.append({"p": rel, "off": part_off(ses["dir"], rel, size, m)})
        ses.update(t=now, done=as_int(d.get("done"), ses["done"]), total=as_int(d.get("total"), ses["total"]))
        return h.json({"need": need})

    if method == "PUT" and parts == ["file"]:
        ses = SESSIONS.get(arg("sid"))
        if not ses:
            h.drain()
            return h.json({"error": "backup expired, start again", "restart": True}, 409)
        return put_file(h, ses, arg("p"), as_int(arg("s"), -1), as_int(arg("m")), as_int(arg("off")),
                        as_int(arg("mid"), 0) or None)

    if method == "PUT" and len(parts) == 2 and parts[0] == "data":
        ses = SESSIONS.get(arg("sid"))
        if not ses or parts[1] not in DATA_NAMES:
            h.drain()
            return h.json({"error": "bad request"}, 400)
        day = time.strftime("%Y-%m-%d")
        folder = os.path.join(ses["dir"], "Data", day)
        os.makedirs(folder, exist_ok=True)
        dest = os.path.join(folder, parts[1])
        n = max(0, int(h.headers.get("Content-Length") or 0))
        if n <= 0 or n > 512 << 20:
            h.drain()
            return h.json({"error": "bad size"}, 400)
        stream_to(h, dest + ".part", n, "wb")
        if os.path.getsize(dest + ".part") != n:
            return h.json({"error": "cut short"}, 400)
        os.replace(dest + ".part", dest)
        ses["data"][parts[1]] = data_count(dest)
        ses["t"] = time.time()
        return h.json({"ok": True})

    if method == "POST" and parts == ["end"]:
        d = h.body_json()
        with LOCK:
            ses = SESSIONS.pop(d.get("sid") or "", None)
        if not ses:
            return h.json({"error": "backup expired"}, 409)
        return h.json(finish(ses, bool(d.get("complete")), as_int(d.get("errors"))))

    if method == "GET" and parts == ["restore"]:
        return h.json({"items": [{k: o[k] for k in ("id", "dest", "size", "m")} for o in restore_queue()]})

    if len(parts) == 3 and parts[0] == "restore":
        with LOCK:
            box = restore_queue()
            o = next((x for x in box if x["id"] == parts[1]), None)
            if not o:
                h.drain()
                return h.json({"error": "gone"}, 404)
            if method == "POST" and parts[2] == "done":
                save_restore([x for x in box if x["id"] != o["id"]])
                h.drain()
                set_state(restored=state().get("restored", 0) + 1, restored_at=time.time())
                return h.json({"ok": True})
        if method == "GET" and parts[2] == "file":
            return send_file(h, o["src"], None, q)

    # ---------------- PC side: the restore view
    ddir = current_dir()
    if method == "GET" and parts == ["status"]:
        return h.json(status(ddir))
    if method == "GET" and parts == ["runs"]:
        return h.json({"runs": runs(ddir, 60)})
    if method == "POST" and parts == ["request"]:
        h.drain()
        set_state(requested=time.time())
        return h.json({"ok": True})
    if method == "GET" and parts == ["ls"]:
        return h.json(listing(ddir, arg("dir"), arg("cat"), arg("gone") == "1", arg("sort") or "name"))
    if method == "GET" and parts == ["search"]:
        return h.json(search(ddir, arg("q"), arg("cat"), arg("gone") == "1"))
    if method == "GET" and parts in (["file"], ["thumb"]):
        if not ddir:
            return h.json({"error": "no backup yet"}, 404)
        with db(ddir) as c:
            row = c.execute("SELECT * FROM file WHERE rel=?", (arg("p"),)).fetchone()
        if not row:
            return h.json({"error": "not in the backup"}, 404)
        path = disk_path(ddir, row["disk"])
        if parts == ["thumb"]:
            return send_thumb(h, ddir, row, path)
        return send_file(h, path, None, q, inline=arg("dl") != "1")
    if method == "GET" and parts == ["data"]:
        return h.json(data_days(ddir))
    if method == "GET" and parts == ["sms"]:
        return h.json(sms_threads(ddir, arg("day"), arg("who")))
    if method == "GET" and len(parts) == 3 and parts[0] == "data":   # /api/backup/data/<day>/<name> download
        if parts[2] not in DATA_NAMES or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[1]) or not ddir:
            return h.json({"error": "bad request"}, 400)
        return send_file(h, os.path.join(ddir, "Data", parts[1], parts[2]), None, q, inline=False)
    if method == "POST" and parts == ["restore"]:
        return h.json(queue_restore(ddir, h.body_json().get("paths") or []))
    if method == "POST" and parts == ["restore-data"]:
        b = h.body_json()
        return h.json(queue_data(ddir, str(b.get("day") or ""), str(b.get("name") or "")))
    if method == "POST" and parts == ["cancel-restore"]:
        h.drain()
        save_restore([])
        return h.json({"ok": True})
    if method == "POST" and parts == ["reveal"]:
        p = h.body_json().get("p")
        if ddir:
            with db(ddir) as c:
                row = c.execute("SELECT disk FROM file WHERE rel=?", (p,)).fetchone()
            target = disk_path(ddir, row["disk"]) if row else ddir
            if os.name == "nt":
                subprocess.Popen(["explorer", "/select," + target] if row else ["explorer", target])
        return h.json({"ok": True})
    h.drain()
    return h.json({"error": "bad request"}, 400)


def stream_to(h, path, n, mode):
    got = 0
    with open(path, mode) as f:
        while got < n:
            chunk = h.rfile.read(min(BUF, n - got))
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
    return got


def put_file(h, ses, rel, size, m, off, mid):
    rel = str(rel or "").replace("\\", "/").strip("/")
    sr = safe_rel(rel)
    n = max(0, int(h.headers.get("Content-Length") or 0))
    if not sr or size < 0 or off < 0 or off + n > size:
        h.drain()
        return h.json({"error": "bad request"}, 400)
    ddir = ses["dir"]
    part = incoming(ddir, rel)
    have = part_off(ddir, rel, size, m) if off else 0
    if off != have:
        h.drain()
        return h.json({"error": "resume from here", "off": have}, 409)
    if off == 0:
        with open(part + ".json", "w", encoding="utf-8") as f:
            json.dump({"rel": rel, "s": size, "m": m}, f)
    ses["now"] = rel
    got = stream_to(h, part, n, "ab" if off else "wb")
    ses["bytes"] += got
    ses["t"] = time.time()
    if off + got < size:
        if got < n:
            return h.json({"error": "cut short", "off": off + got}, 400)
        return h.json({"ok": True, "off": off + got})
    finalize(ses, rel, sr, part, size, m, mid)
    return h.json({"ok": True, "done": True})


def finalize(ses, rel, sr, part, size, m, mid):
    ddir = ses["dir"]
    now = time.time()
    with LOCK, db(ddir) as c:
        row = c.execute("SELECT disk, versions FROM file WHERE rel=?", (rel,)).fetchone()
        disk = row["disk"] if row else sr
        if not row:   # two phone names that clean to the same Windows name: keep both
            base, ext = os.path.splitext(disk)
            k = 2
            while c.execute("SELECT 1 FROM file WHERE disk=?", (disk,)).fetchone():
                disk = f"{base} ({k}){ext}"
                k += 1
        dest = disk_path(ddir, disk)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        versions = row["versions"] if row else 0
        if row and os.path.exists(dest):   # it changed on the phone: keep the old copy
            old = os.path.join(ddir, "Versions", time.strftime("%Y-%m-%d"), disk)
            os.makedirs(os.path.dirname(old), exist_ok=True)
            if os.path.exists(old):
                os.remove(old)
            os.replace(dest, old)
            versions += 1
            ses["changed"] += 1
        else:
            ses["new"] += 1
        os.replace(part, dest)
        try:
            os.remove(part + ".json")
        except OSError:
            pass
        if m > 0:
            try:
                os.utime(dest, (m / 1000, m / 1000))
            except OSError:
                pass
        c.execute("""INSERT INTO file(rel,disk,cat,size,m,mid,first,saved,seen,gone,versions) VALUES(?,?,?,?,?,?,?,?,?,NULL,?)
                     ON CONFLICT(rel) DO UPDATE SET disk=excluded.disk, cat=excluded.cat, size=excluded.size, m=excluded.m,
                       mid=COALESCE(excluded.mid, file.mid), saved=excluded.saved, seen=excluded.seen, gone=NULL,
                       versions=excluded.versions""",
                  (rel, disk, cat_of(rel), size, m, mid, now, now, now, versions))
    if mid:
        adopt_lens([(mid, dest)])


def adopt_lens(pairs):
    """Lens link reuse: a photo that is in the backup is an original Lens on the PC can open,
    so the phone never has to send it twice."""
    try:
        import lenslink
        with lenslink.LOCK, lenslink.db() as c:
            for mid, path in pairs:
                c.execute("UPDATE item SET orig=?, want=NULL WHERE id=? AND (orig IS NULL OR orig='')", (path, int(mid)))
    except Exception as e:
        print("[beam] backup -> lens:", e)


def finish(ses, complete, errors):
    ddir, now = ses["dir"], time.time()
    gone = 0
    with LOCK, db(ddir) as c:
        if complete and ses["seen"]:
            rows = c.execute("SELECT rel, cat FROM file WHERE gone IS NULL").fetchall()
            cats = set(ses["cats"] or [])   # a group switched off on the phone isn't "deleted"
            lost = [r["rel"] for r in rows if r["rel"] not in ses["seen"] and (not cats or r["cat"] in cats)]
            for rel in lost:
                c.execute("UPDATE file SET gone=? WHERE rel=?", (now, rel))
            gone = len(lost)
        c.execute("""UPDATE run SET ended=?, complete=?, scanned=?, new=?, changed=?, bytes=?, gone=?, errors=?, data=? WHERE id=?""",
                  (now, 1 if complete else 0, len(ses["seen"]), ses["new"], ses["changed"], ses["bytes"], gone, errors,
                   json.dumps(ses["data"]), ses["run"]))
        mids = c.execute("SELECT mid, disk FROM file WHERE mid IS NOT NULL AND gone IS NULL").fetchall()
    adopt_lens([(r["mid"], disk_path(ddir, r["disk"])) for r in mids])
    try:   # a dated list of what was on the phone, so you can see the phone as it was on any run
        os.makedirs(os.path.join(ddir, "Runs"), exist_ok=True)
        with open(os.path.join(ddir, "Runs", time.strftime("%Y-%m-%d-%H%M.json")), "w", encoding="utf-8") as f:
            json.dump({"device": ses["device"], "started": ses["started"], "ended": now, "complete": complete,
                       "files": sorted(ses["seen"])}, f)
    except OSError:
        pass
    kw = {"running": None, "last_run": now}
    if complete:
        kw["last_ok"] = now
    set_state(**kw)
    clean_incoming(ddir)
    return {"ok": True, "new": ses["new"], "changed": ses["changed"], "gone": gone, "bytes": ses["bytes"]}


def clean_incoming(ddir):
    d = os.path.join(ddir, ".incoming")
    try:
        for n in os.listdir(d):
            p = os.path.join(d, n)
            if time.time() - os.path.getmtime(p) > 14 * 86400:
                os.remove(p)
    except OSError:
        pass


def data_count(path):
    try:
        if path.endswith(".vcf"):
            with open(path, encoding="utf-8", errors="replace") as f:
                return sum(1 for line in f if line.startswith("BEGIN:VCARD"))
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return len(d) if isinstance(d, list) else len(d.get("items") or [])
    except (OSError, ValueError):
        return 0


# ------------------------------------------------------------- restore view ---
def status(ddir):
    s = state()
    live = None
    sid = s.get("running")
    if sid and sid in SESSIONS:
        x = SESSIONS[sid]
        live = {"done": x["done"], "total": x["total"], "bytes": x["bytes"], "new": x["new"], "changed": x["changed"],
                "now": x["now"], "since": x["started"], "quiet": time.time() - x["t"]}
    out = {"root": ROOT, "dir": ddir, "device": s.get("device"), "last_ok": s.get("last_ok"), "last_run": s.get("last_run"),
           "every": s.get("every") or 7, "cats": s.get("cats") or [], "requested": s.get("requested") or 0, "live": live,
           "restore": len(restore_queue()), "restored": s.get("restored", 0), "labels": {c[0]: c[1] for c in CATS}}
    out["labels"]["other"] = "Other"
    try:
        du = shutil.disk_usage(ROOT)
        out["free"], out["disk"] = du.free, du.total
    except OSError:
        pass
    if ddir:
        with db(ddir) as c:
            out["by_cat"] = [dict(r) for r in c.execute(
                "SELECT cat, COUNT(*) n, SUM(size) bytes, SUM(gone IS NOT NULL) gone FROM file GROUP BY cat ORDER BY bytes DESC")]
            t = c.execute("SELECT COUNT(*) n, SUM(size) bytes, SUM(gone IS NOT NULL) gone, SUM(versions) versions FROM file").fetchone()
            out.update(files=t["n"] or 0, bytes=t["bytes"] or 0, gone=t["gone"] or 0, versions=t["versions"] or 0)
        out["runs"] = runs(ddir, 12)
        out["data"] = data_days(ddir)["days"][:1]
    if out.get("last_ok"):
        out["next_due"] = out["last_ok"] + out["every"] * 86400
    return out


def runs(ddir, limit):
    if not ddir:
        return []
    with db(ddir) as c:
        rows = c.execute("SELECT * FROM run ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["data"] = json.loads(d["data"] or "{}")
        except ValueError:
            d["data"] = {}
        out.append(d)
    return out


def row_out(r):
    return {"p": r["rel"], "name": r["rel"].rsplit("/", 1)[-1], "cat": r["cat"], "size": r["size"], "m": r["m"],
            "gone": r["gone"], "v": r["versions"], "mid": r["mid"]}


def listing(ddir, folder, cat, gone_only, sort):
    if not ddir:
        return {"dirs": [], "files": [], "dir": ""}
    folder = folder.strip("/")
    pre = folder + "/" if folder else ""
    where, args = ["rel LIKE ? ESCAPE '\\'"], [like_prefix(pre) + "%"]
    if cat:
        where.append("cat=?")
        args.append(cat)
    if gone_only:
        where.append("gone IS NOT NULL")
    with db(ddir) as c:
        rows = c.execute(f"SELECT * FROM file WHERE {' AND '.join(where)}", args).fetchall()
    dirs, files = {}, []
    for r in rows:
        rest = r["rel"][len(pre):]
        if "/" in rest:
            name = rest.split("/", 1)[0]
            d = dirs.setdefault(name, {"name": name, "n": 0, "bytes": 0, "m": 0})
            d["n"] += 1
            d["bytes"] += r["size"] or 0
            d["m"] = max(d["m"], r["m"] or 0)
        else:
            files.append(row_out(r))
    key = {"name": lambda f: f["name"].lower(), "new": lambda f: -(f["m"] or 0), "size": lambda f: -(f["size"] or 0)}[
        sort if sort in ("name", "new", "size") else "name"]
    files.sort(key=key)
    dl = sorted(dirs.values(), key=lambda d: (-d["n"] if sort == "size" else 0, d["name"].lower()))
    return {"dir": folder, "dirs": dl, "files": files[:5000], "more": max(0, len(files) - 5000)}


def like_prefix(s):
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search(ddir, text, cat, gone_only):
    if not ddir:
        return {"files": []}
    where, args = [], []
    for w in (text or "").lower().split()[:6]:
        where.append("LOWER(rel) LIKE ? ESCAPE '\\'")
        args.append("%" + like_prefix(w) + "%")
    if cat:
        where.append("cat=?")
        args.append(cat)
    if gone_only:
        where.append("gone IS NOT NULL")
    sql = "SELECT * FROM file" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY m DESC LIMIT 600"
    with db(ddir) as c:
        return {"files": [row_out(r) for r in c.execute(sql, args)]}


IMG = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic", ".heif")


def send_thumb(h, ddir, row, path):
    tdir = os.path.join(ddir, ".thumbs")
    key = hashlib.sha1(f"{row['rel']}|{row['size']}|{row['m']}".encode()).hexdigest()
    tp = os.path.join(tdir, key[:2], key + ".jpg")
    if not os.path.exists(tp):
        made = False
        if row["mid"]:   # Lens link already has this one
            try:
                import lenslink
                lt = lenslink.thumb_path(row["mid"])
                if os.path.exists(lt):
                    os.makedirs(os.path.dirname(tp), exist_ok=True)
                    shutil.copyfile(lt, tp)
                    made = True
            except Exception:
                pass
        if not made and path.lower().endswith(IMG) and os.path.exists(path):
            try:
                from PIL import Image, ImageOps
                try:
                    import pillow_heif  # noqa: F401
                    pillow_heif.register_heif_opener()
                except Exception:
                    pass
                with Image.open(path) as im:
                    im = ImageOps.exif_transpose(im)
                    im.thumbnail((360, 360))
                    os.makedirs(os.path.dirname(tp), exist_ok=True)
                    im.convert("RGB").save(tp, "JPEG", quality=78)
                    made = True
            except Exception:
                pass
        if not made:
            return h.json({"error": "no picture"}, 404)
    with open(tp, "rb") as f:
        return h.send(200, f.read(), "image/jpeg", {"Cache-Control": "max-age=604800"})


def send_file(h, path, mime, q, inline=True):
    """Stream a file, with Range so videos can seek."""
    if not path or not os.path.isfile(path):
        h.drain()
        return h.json({"error": "missing on the PC"}, 404)
    size = os.path.getsize(path)
    mime = mime or mimetypes.guess_type(path)[0] or "application/octet-stream"
    start, end = 0, size - 1
    rng = h.headers.get("Range") or ""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
    if m and size:
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        elif m.group(2):
            start = max(0, size - int(m.group(2)))
        end = min(end, size - 1)
        if start > end:
            h.send_response(416)
            h.send_header("Content-Range", f"bytes */{size}")
            h.end_headers()
            return
    n = end - start + 1 if size else 0
    h.send_response(206 if m and size else 200)
    h.send_header("Content-Type", mime)
    h.send_header("Content-Length", str(n))
    h.send_header("Accept-Ranges", "bytes")
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Content-Type-Options", "nosniff")
    if mime in ("text/html", "image/svg+xml", "application/xhtml+xml"):  # never run phone files as pages here
        h.send_header("Content-Security-Policy", "sandbox")
    if m and size:
        h.send_header("Content-Range", f"bytes {start}-{end}/{size}")
    name = os.path.basename(path).encode("ascii", "replace").decode().replace('"', "_")
    h.send_header("Content-Disposition", f'{"inline" if inline else "attachment"}; filename="{name}"')
    h.end_headers()
    if h.command == "HEAD":
        return
    with open(path, "rb") as f:
        f.seek(start)
        left = n
        while left > 0:
            b = f.read(min(BUF, left))
            if not b:
                break
            h.wfile.write(b)
            left -= len(b)


# ------------------------------------------------------------------ restore ---
def restore_file():
    return os.path.join(ROOT, "restore-queue.json")


def restore_queue():
    try:
        with open(restore_file(), encoding="utf-8") as f:
            return [o for o in json.load(f) if os.path.isfile(o["src"])]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def save_restore(box):
    with LOCK:
        os.makedirs(ROOT, exist_ok=True)
        tmp = restore_file() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(box, f)
        os.replace(tmp, restore_file())


def queue_restore(ddir, paths):
    if not ddir:
        return {"error": "no backup yet"}
    added = 0
    with LOCK, db(ddir) as c:
        box = restore_queue()
        have = {o["dest"] for o in box}
        for p in [str(x) for x in paths][:20000]:
            if p.endswith("/"):   # a whole folder
                rows = c.execute("SELECT * FROM file WHERE rel LIKE ? ESCAPE '\\'", (like_prefix(p) + "%",)).fetchall()
            else:
                rows = c.execute("SELECT * FROM file WHERE rel=?", (p,)).fetchall()
            for r in rows:
                if r["rel"] in have:
                    continue
                box.append({"id": secrets.token_hex(6), "src": disk_path(ddir, r["disk"]), "dest": r["rel"],
                            "size": r["size"], "m": r["m"] or 0})
                have.add(r["rel"])
                added += 1
        save_restore(box)
    return {"ok": True, "added": added, "waiting": len(box)}


def queue_data(ddir, day, name):
    if not ddir or name not in ("contacts.vcf",) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        return {"error": "Only contacts can go back to the phone"}
    src = os.path.join(ddir, "Data", day, name)
    if not os.path.isfile(src):
        return {"error": "not found"}
    box = restore_queue()
    box.append({"id": secrets.token_hex(6), "src": src, "dest": f"Download/Beam restore/contacts-{day}.vcf",
                "size": os.path.getsize(src), "m": int(os.path.getmtime(src) * 1000)})
    save_restore(box)
    return {"ok": True, "waiting": len(box)}


# --------------------------------------------------------------------- data ---
def data_days(ddir):
    out = []
    if ddir:
        base = os.path.join(ddir, "Data")
        try:
            for day in sorted(os.listdir(base), reverse=True):
                files = {}
                for n in DATA_NAMES:
                    p = os.path.join(base, day, n)
                    if os.path.isfile(p):
                        files[n] = {"size": os.path.getsize(p), "n": data_count(p)}
                if files:
                    out.append({"day": day, "files": files})
        except OSError:
            pass
    return {"days": out}


def sms_threads(ddir, day, who):
    days = data_days(ddir)["days"]
    day = day or next((d["day"] for d in days if "sms.json" in d["files"]), None)
    if not day or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        return {"threads": [], "day": None}
    try:
        with open(os.path.join(ddir, "Data", day, "sms.json"), encoding="utf-8") as f:
            msgs = json.load(f)
    except (OSError, ValueError):
        return {"threads": [], "day": day}
    if isinstance(msgs, dict):
        msgs = msgs.get("items") or []
    if who:
        return {"day": day, "who": who, "msgs": sorted([m for m in msgs if m.get("a") == who], key=lambda m: m.get("t", 0))[-500:]}
    th = {}
    for m in msgs:
        t = th.setdefault(m.get("a") or "?", {"a": m.get("a") or "?", "n": 0, "t": 0, "last": ""})
        t["n"] += 1
        if m.get("t", 0) >= t["t"]:
            t["t"], t["last"] = m.get("t", 0), (m.get("b") or "")[:120]
    return {"day": day, "threads": sorted(th.values(), key=lambda t: -t["t"])[:400]}


def due_info():
    """For other tools (Daily, Suite badges): when the last good backup was."""
    s = state()
    return {"last_ok": s.get("last_ok"), "every": s.get("every") or 7, "running": bool(s.get("running"))}


if __name__ == "__main__":
    print(ROOT, datetime.date.today())
