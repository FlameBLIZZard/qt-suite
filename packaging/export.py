"""Copy the QT tools from a working folder into this repo, leaving personal data behind.

    python packaging\\export.py --from C:\\path\\to\\QT

Only code and assets are copied: no settings, caches, game lists, notes, APKs or test
fixtures from the working PC. A few defaults that point at one person's drives are made
generic, and the result is scanned for paths, names and addresses that must never ship.
"""
import argparse
import fnmatch
import json
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# tool folder -> (globs to skip). Paths are relative to the tool folder, "/" separated.
SKIP_ALWAYS = ["__pycache__", "*.pyc", "*.log", "*.tmp", ".venv", "venv", "node_modules", ".git", "Thumbs.db", "desktop.ini", "*.lnk"]
TOOLS = {
    "suite": ["screens", "tray-menu.png", "tests/run_all.ps1", "defaults/qtopen.ini", "defaults/QTOpen.exe", "start.bat", "make-shortcut.bat",
              ],   # kit/ (Toolkit) and the remote icon ship: app.py imports kit and lists Remote
    "daily": ["docs", "tests", "start.bat", "make-shortcut.bat"],
    "beam": ["beam.json", "tests", "README.txt", "start.bat", "make-shortcut.bat", "data", "inbox", "backup-preview.png"],
    "launcher": ["data", "tests", "README.txt", "start.bat", "make-shortcut.bat"],
    "volt": ["tests", "README.txt", "CHANGELOG.txt", "start.bat", "downloads", "*.json"],
    "burrow": ["tests", "start.bat", "make-shortcut.bat"],
    "lens-pc": ["tests", "*.mp4", "start.bat", "make-shortcut.bat", "data"],
    "soundboard": ["config.json", "sounds/*", "CHANGES.txt", "run.bat", "requirements.txt"],
    "remote": ["tests", "start.bat", "laptop-access"],
    "party": ["tests", "start.bat"],
    "space-manager": ["tests", "README.md", "SpaceCore.ps1", "SpaceManager.ps1", "Space Manager (classic).bat", "start.bat", "make-shortcut.bat"],
}
# single built files from tools that live in their own repos
FILES = {"inkmotion": ["Inkmotion.html", "inkmotion.ico", "LICENSE"], "pixlab": ["Pixlab.html", "pixlab.ico"]}

# Generic clean-ups every copy needs. Patches and leak words that name one person's drives, accounts or
# devices live in packaging/private-export.json (or $QT_PRIVATE_EXPORT), kept out of git like private-words.txt:
#   {"patches": {"tool/file.py": [["old text", "new text"], ...]}, "leaks": ["regex", ...]}
PATCHES = {
    "inkmotion/LICENSE": [(re.compile(r"Copyright \(c\) 2026 .+? and Inkmotion contributors"), "Copyright (c) 2026 FlameBLIZZard and Inkmotion contributors")],
    "launcher/static/app.js": [(re.compile(r"'Good evening'\}, [A-Z][a-z]+`"), "'Good evening'}`")],   # a greeting with a first name in it
}

LEAKS = [r"C:\\\\?Users\\\\?(?!Public\b|Default\b|you\b|YourName\b)[A-Za-z0-9_.-]+\\", r"DESKTOP-[A-Z0-9]{5,}",
         r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.(?!0\.0\b)\d+\.\d+\b",  # a Tailscale address (not the range itself)
         r"\d{9,10}:[A-Za-z0-9_-]{30,}",                                 # a Telegram bot token
         r"gh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_\w{20,}", r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY",
         r"[A-Za-z0-9._%+-]+@(?:gmail|outlook|hotmail|yahoo)\.com", r"claude", r"anthropic"]
PKG = os.path.dirname(os.path.abspath(__file__))
# words that must never ship but shouldn't be written in a public file either (names, labels): one per line, kept out of git
PRIVATE = os.path.join(PKG, "private-words.txt")
if os.path.isfile(PRIVATE):
    LEAKS += [re.escape(w.strip()) for w in open(PRIVATE, encoding="utf-8") if w.strip() and not w.startswith("#")]
PRIVATE_EXPORT = os.environ.get("QT_PRIVATE_EXPORT") or os.path.join(PKG, "private-export.json")
if os.path.isfile(PRIVATE_EXPORT):
    with open(PRIVATE_EXPORT, encoding="utf-8") as _f:
        _priv = json.load(_f)
    for _rel, _subs in _priv.get("patches", {}).items():
        PATCHES.setdefault(_rel, []).extend(tuple(x) for x in _subs)
    LEAKS += _priv.get("leaks", [])
TEXT = (".py", ".js", ".html", ".css", ".json", ".md", ".txt", ".bat", ".ps1", ".cs", ".svg", ".cjs", ".iss", ".ini")


def skip(rel, rules):
    parts = rel.split("/")
    for g in SKIP_ALWAYS + rules:
        if fnmatch.fnmatch(rel, g) or any(fnmatch.fnmatch(p, g) for p in parts if "/" not in g):
            return True
        if "/" in g and (rel == g or rel.startswith(g.rstrip("*").rstrip("/") + "/") or fnmatch.fnmatch(rel, g)):
            return True
    return False


def copy_tool(src_root, name, rules):
    src, dst = os.path.join(src_root, name), os.path.join(REPO, name)
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    n = 0
    for dp, dns, fns in os.walk(src):
        rel_dir = os.path.relpath(dp, src).replace("\\", "/")
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dns[:] = [d for d in dns if not skip(rel_dir + d, rules)]
        for f in fns:
            rel = rel_dir + f
            if skip(rel, rules):
                continue
            out = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copy2(os.path.join(dp, f), out)
            n += 1
    return n


def patch():
    for rel, subs in PATCHES.items():
        p = os.path.join(REPO, rel)
        s = open(p, encoding="utf-8").read()
        for old, new in subs:
            if isinstance(old, re.Pattern):
                s, n = old.subn(new, s)
            else:
                n = s.count(old)
                s = s.replace(old, new)
            if not n:
                sys.exit(f"export: {rel} no longer matches {old!r}; update PATCHES")
        open(p, "w", encoding="utf-8", newline="").write(s)


def scan(roots):
    bad = []
    rx = re.compile("|".join(LEAKS), re.I)
    for root in roots:
        for dp, _dn, fns in os.walk(root):
            for f in fns:
                if not (f.lower().endswith(TEXT) or "." not in f):
                    continue
                p = os.path.join(dp, f)
                try:
                    for i, line in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
                        m = rx.search(line)
                        if m:
                            bad.append(f"{os.path.relpath(p, REPO)}:{i}: {m.group(0)}")
                except OSError:
                    pass
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, help="the working QT folder")
    a = ap.parse_args()
    for name, rules in TOOLS.items():
        print(f"{name:14} {copy_tool(a.src, name, rules)} files")
    for name, files in FILES.items():
        d = os.path.join(REPO, name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        for f in files:
            shutil.copy2(os.path.join(a.src, name, f), d)
        print(f"{name:14} {len(files)} files")
    os.makedirs(os.path.join(REPO, "soundboard", "sounds"), exist_ok=True)
    with open(os.path.join(REPO, "soundboard", "sounds", "README.txt"), "w") as f:
        f.write("Drop your own sound clips here, or add them from Soundboard's window.\n")
    patch()
    bad = scan([os.path.join(REPO, n) for n in list(TOOLS) + list(FILES)])
    if bad:
        print("\nPERSONAL DATA FOUND - fix before publishing:")
        print("\n".join(bad[:80]))
        sys.exit(1)
    print("\nscan: clean")


if __name__ == "__main__":
    main()
