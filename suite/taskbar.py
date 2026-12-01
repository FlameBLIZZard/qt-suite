"""Give QT Suite its own taskbar identity.

The Suite window is an Edge --app window, so Windows groups it under Edge (hover Edge -> QT Suite).
This sets the window's AppUserModelID (plus relaunch command, icon and name) so it gets its own
taskbar button with the Suite icon, and puts the same ID on the "QT Suite" shortcuts so a pinned
shortcut and the open window are one button. Pure ctypes (no pywin32).

watch(seconds)    brand every Suite window that appears for a while (called after opening a window)
brand_all()       brand the Suite windows open right now; returns how many
fix_shortcuts()   put the ID on QT Suite .lnk files (desktop, Start menu, Startup) that point at this copy
"""
import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes as W

APP_ID = "FlameBLIZZard.QTSuite"
NAME = "QT Suite"
HERE = os.path.dirname(os.path.abspath(__file__))
QT = os.path.dirname(HERE)
ICON = os.path.join(HERE, "suite.ico")

u32 = ctypes.WinDLL("user32", use_last_error=True)
ole = ctypes.WinDLL("ole32")
sh32 = ctypes.WinDLL("shell32")


class GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, s):
        super().__init__()
        ole.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(self))


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", W.DWORD)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("p", ctypes.c_void_p), ("pad", ctypes.c_void_p)]


AUMID = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"
KEYS = {"cmd": 2, "icon": 3, "name": 4, "id": 5}
IID_IPropertyStore = "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}"
IID_IShellLinkW = "{000214F9-0000-0000-C000-000000000046}"
IID_IPersistFile = "{0000010b-0000-0000-C000-000000000046}"
CLSID_ShellLink = "{00021401-0000-0000-C000-000000000046}"


def _call(obj, index, restype, *args):
    """Call method `index` of a COM interface pointer through its vtable."""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *[type(a) if not isinstance(a, int) else ctypes.c_void_p for a in args])(vtbl[index])
    return fn(obj, *args)


def _release(obj):
    if obj:
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])(obj)


def _set(store, which, text):
    key = PROPERTYKEY(GUID(AUMID), KEYS[which])
    buf = ctypes.create_unicode_buffer(text)
    pv = PROPVARIANT(vt=31, p=ctypes.cast(buf, ctypes.c_void_p).value)   # VT_LPWSTR
    SetValue = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))
    vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    SetValue(vtbl[6])(store, ctypes.byref(key), ctypes.byref(pv))


def _get_id(store):
    key = PROPERTYKEY(GUID(AUMID), KEYS["id"])
    pv = PROPVARIANT()
    GetValue = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))
    vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    try:
        GetValue(vtbl[5])(store, ctypes.byref(key), ctypes.byref(pv))
    except OSError:
        return ""
    val = ctypes.wstring_at(pv.p) if pv.vt == 31 and pv.p else ""
    ole.PropVariantClear(ctypes.byref(pv))
    return val


def relaunch_cmd():
    exe = os.path.join(QT, "QT Suite.exe")   # the installed copy's own launcher
    if os.path.exists(exe):
        return f'"{exe}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw if os.path.exists(pyw) else sys.executable}" "{os.path.join(HERE, "app.py")}"'


def _is_suite(title):
    return title == NAME or title.startswith(NAME + " - ") or title.endswith(" · " + NAME)


def suite_windows():
    found, buf, cls = [], ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(64)

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def cb(h, _):
        if u32.IsWindowVisible(h) and u32.GetWindowTextW(h, buf, 300) and _is_suite(buf.value):
            u32.GetClassNameW(h, cls, 64)
            if cls.value.startswith("Chrome_WidgetWin"):
                found.append(h)
        return True
    u32.EnumWindows(cb, 0)
    return found


def brand(hwnd):
    """True when the window now carries the Suite's ID (it already had it, or we set it)."""
    store = ctypes.c_void_p()
    hr = sh32.SHGetPropertyStoreForWindow(W.HWND(hwnd), ctypes.byref(GUID(IID_IPropertyStore)), ctypes.byref(store))
    if hr != 0 or not store:
        return False
    try:
        if _get_id(store) == APP_ID:
            return True
        _set(store, "cmd", relaunch_cmd())
        _set(store, "icon", ICON + ",0")
        _set(store, "name", NAME)
        _set(store, "id", APP_ID)   # the ID last: Windows regroups the button when it changes
        return True
    except OSError:
        return False
    finally:
        _release(store)


def brand_all():
    return sum(1 for h in suite_windows() if brand(h))


_watching = threading.Lock()


def watch(seconds=45):
    """Brand Suite windows for a while (the window takes a moment to appear and get its title)."""
    if not _watching.acquire(blocking=False):
        return

    def run():
        try:
            ole.CoInitialize(None)
            end = time.time() + seconds
            while time.time() < end:
                brand_all()
                time.sleep(0.7)
        finally:
            _watching.release()
    threading.Thread(target=run, name="qt-taskbar", daemon=True).start()


def keep_branding(every=4):
    """Background loop: windows opened by the tray, a second launch or Edge itself get the ID too."""
    def run():
        ole.CoInitialize(None)
        while True:
            try:
                brand_all()
            except Exception:
                pass
            time.sleep(every)
    threading.Thread(target=run, name="qt-taskbar-keep", daemon=True).start()


# ------------------------------------------------------------------ shortcuts ---
def _qi(obj, iid):
    out = ctypes.c_void_p()
    QI = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    QI(vtbl[0])(obj, ctypes.byref(GUID(iid)), ctypes.byref(out))
    return out


def set_shortcut_id(lnk):
    """Put the Suite's AppUserModelID on one .lnk. True when it was set (or already there)."""
    ole.CoInitialize(None)
    link = ctypes.c_void_p()
    if ole.CoCreateInstance(ctypes.byref(GUID(CLSID_ShellLink)), None, 1, ctypes.byref(GUID(IID_IShellLinkW)), ctypes.byref(link)) != 0:
        return False
    pf = store = None
    try:
        pf = _qi(link, IID_IPersistFile)
        Load = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, W.DWORD)
        Save = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, W.BOOL)
        vt = ctypes.cast(pf, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        Load(vt[5])(pf, lnk, 2)   # STGM_READWRITE
        store = _qi(link, IID_IPropertyStore)
        if _get_id(store) == APP_ID:
            return True
        _set(store, "id", APP_ID)
        Commit = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p)
        Commit(ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents[7])(store)
        Save(vt[6])(pf, None, True)
        return True
    except OSError:
        return False
    finally:
        _release(store); _release(pf); _release(link)


def _target(lnk):
    """Where a shortcut points (and its arguments), read through the same COM object."""
    ole.CoInitialize(None)
    link = ctypes.c_void_p()
    if ole.CoCreateInstance(ctypes.byref(GUID(CLSID_ShellLink)), None, 1, ctypes.byref(GUID(IID_IShellLinkW)), ctypes.byref(link)) != 0:
        return ""
    pf = None
    try:
        pf = _qi(link, IID_IPersistFile)
        vt = ctypes.cast(pf, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, W.DWORD)(vt[5])(pf, lnk, 0)
        buf = ctypes.create_unicode_buffer(1024)
        lv = ctypes.cast(link, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, W.DWORD)(lv[3])(link, buf, 1024, None, 0)
        path = buf.value
        ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int)(lv[10])(link, buf, 1024)   # GetArguments
        return path + " " + buf.value
    except OSError:
        return ""
    finally:
        _release(pf); _release(link)


def fix_shortcuts():
    """Shortcuts named QT Suite / QT Suite Help that start THIS copy get the ID. Returns the ones changed."""
    places = [os.path.join(os.environ.get("USERPROFILE", ""), "Desktop"),
              os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
              os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
              os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\QT Suite"),
              os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar")]
    done = []
    for d in places:
        for n in ("QT Suite.lnk", "QT Suite Help.lnk"):
            p = os.path.join(d, n)
            if os.path.isfile(p) and QT.lower() in _target(p).lower() and set_shortcut_id(p):
                done.append(p)
    return done


if __name__ == "__main__":
    if sys.argv[1:] == ["shortcuts"]:
        print("\n".join(fix_shortcuts()) or "no shortcuts changed")
    else:
        ole.CoInitialize(None)
        print(brand_all(), "window(s) branded")
