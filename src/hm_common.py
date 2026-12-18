"""Hypermouse – shared code: paths, settings, xremap config, window detection."""
import json, os, shutil, subprocess, sys, time
from hm_i18n import _, set_language

APP_ID = "io.github.dazfasta.Hypermouse"
VERSION = "1.1.7"
HERE = os.path.dirname(os.path.abspath(__file__))
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "hypermouse")
RUN = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
STORE = os.path.join(CONF, "profiles.json")       # the app's own data (source of truth)
CONFIG = os.path.join(CONF, "xremap.yml")         # generated for xremap
MICE = os.path.join(CONF, "mice.txt")             # chosen mice (exact device names)
SEEN_MICE = os.path.join(CONF, "seen-mice.txt")
SEEN_BTN = os.path.join(CONF, "seen-buttons.txt")
BACKUPS = os.path.join(CONF, "backups")
SOCKET = os.path.join(RUN, "hypermouse.sock")
TURBO = os.path.join(HERE, "hm-turbo.py")
SERVICE = "hypermouse.service"
TRAY_SERVICE = "hypermouse-tray.service"
OUTPUT_NAME = "xremap"   # name of xremap's virtual output device
GNOME_EXT = "xremap@k0kubun.com"


def xremap_bin():
    """xremap from your system, else the copy that comes with the .deb/.rpm package."""
    own = os.path.join(HERE, "xremap")
    return shutil.which("xremap") or (own if os.access(own, os.X_OK) else None)

SOURCES = ["KEY_1", "KEY_2", "KEY_3", "KEY_4", "KEY_5", "KEY_6",
           "KEY_7", "KEY_8", "KEY_9", "KEY_0", "KEY_MINUS", "KEY_EQUAL"]
EXTRA = [("XUpScroll", "Scroll up"), ("XDownScroll", "Scroll down"),
         ("XLeftScroll", "Wheel tilt left"), ("XRightScroll", "Wheel tilt right"),
         ("BTN_MIDDLE", "Middle button"),
         ("BTN_SIDE", "Back button"), ("BTN_EXTRA", "Forward button"),
         ("BTN_FORWARD", "Extra button (forward)"), ("BTN_BACK", "Extra button (back)"),
         ("BTN_TASK", "Extra button (task)")]
ALL = SOURCES + [k for k, _ in EXTRA]
SETTINGS = {"notify": True, "theme": "system", "tray": True, "turbo_rate": 10, "macro_delay": 50,
            "backups": True, "advanced": False, "language": "system", "dpi_normal": 0,
            "rgb": False}
LAUNCHER = shutil.which("hypermouse") or os.path.join(HERE, "hypermouse.py")
MODNAMES = {"C": "ctrl", "Shift": "shift", "Alt": "alt", "Super": "super"}


def ensure_conf():
    os.makedirs(CONF, exist_ok=True)


def read_lines(path):
    try:
        with open(path) as f:
            return {l.strip() for l in f if l.strip()}
    except FileNotFoundError:
        return set()


def write_lines(path, items):
    ensure_conf()
    with open(path + ".tmp", "w") as f:
        f.write("".join(n + "\n" for n in sorted(items)))
    os.replace(path + ".tmp", path)


def systemctl(*args, quiet=True):
    return subprocess.run(["systemctl", "--user", *args],
                          stdout=subprocess.DEVNULL if quiet else None,
                          stderr=subprocess.DEVNULL if quiet else None).returncode == 0


def service_active():
    return systemctl("is-active", "-q", SERVICE)


_sd = {"conn": None}


def service_active_fast():
    """Same answer as service_active(), asked over D-Bus inside this process (no new program started)."""
    try:
        from gi.repository import Gio, GLib
        if _sd["conn"] is None:
            _sd["conn"] = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        c = _sd["conn"]
        path = c.call_sync("org.freedesktop.systemd1", "/org/freedesktop/systemd1", "org.freedesktop.systemd1.Manager",
                           "LoadUnit", GLib.Variant("(s)", (SERVICE,)), GLib.VariantType("(o)"),
                           Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]
        st = c.call_sync("org.freedesktop.systemd1", path, "org.freedesktop.DBus.Properties", "Get",
                         GLib.Variant("(ss)", ("org.freedesktop.systemd1.Unit", "ActiveState")),
                         GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]
        return st == "active"
    except Exception:
        return service_active()


def notify(title, body, timeout=None):
    if shutil.which("notify-send"):
        args = ["notify-send", "-a", "Hypermouse", "-i", APP_ID, "-e"]
        if timeout:
            args += ["-t", str(timeout)]
        subprocess.Popen(args + [title, body], stderr=subprocess.DEVNULL)


# ---------------- data ----------------
def read_store():
    try:
        with open(STORE) as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def load():
    """-> list of profiles: {"name", "apps", "everywhere"?, "binds", "shift_btn"?, "binds_shift"?}.
    A bind is a string (key, e.g. "C-KEY_A") or a dict:
    {"type": "macro", "steps": [...], "delay": ms} | {"type": "turbo", "key": ..., "rate": n}
    | {"type": "script", "command": "..."}"""
    data = read_store()
    SETTINGS.update(data.get("settings") or {})
    set_language(SETTINGS.get("language"))
    if data.get("profiles"):
        return data["profiles"]
    return [{"name": "Everywhere", "apps": [], "everywhere": True, "binds": {}}]


def combo_for_ipc(v):
    """"C-KEY_A" -> "ctrl+KEY_A" (for `xremap key`)."""
    parts = v.split("-")
    return "+".join([MODNAMES.get(x, x) for x in parts[:-1]] + [parts[-1]])


def btype(v):
    return v.get("type") if isinstance(v, dict) else ("key" if v else None)


# ready-made actions: id -> (label, key/combination)
ACTIONS = [
    ("copy", "Copy", "C-KEY_C"), ("paste", "Paste", "C-KEY_V"), ("cut", "Cut", "C-KEY_X"),
    ("undo", "Undo", "C-KEY_Z"), ("redo", "Redo", "C-Shift-KEY_Z"), ("selectall", "Select all", "C-KEY_A"),
    ("back", "Back (browser, files)", "Alt-KEY_LEFT"), ("forward", "Forward (browser, files)", "Alt-KEY_RIGHT"),
    ("newtab", "New tab", "C-KEY_T"), ("closetab", "Close tab", "C-KEY_W"), ("reopentab", "Reopen closed tab", "C-Shift-KEY_T"),
    ("nexttab", "Next tab", "C-KEY_TAB"), ("prevtab", "Previous tab", "C-Shift-KEY_TAB"), ("refresh", "Refresh", "KEY_F5"),
    ("zoomin", "Zoom in", "C-KEY_EQUAL"), ("zoomout", "Zoom out", "C-KEY_MINUS"),
    ("playpause", "Play / pause", "KEY_PLAYPAUSE"), ("nextsong", "Next track", "KEY_NEXTSONG"),
    ("prevsong", "Previous track", "KEY_PREVIOUSSONG"), ("volup", "Volume up", "KEY_VOLUMEUP"),
    ("voldown", "Volume down", "KEY_VOLUMEDOWN"), ("mute", "Mute", "KEY_MUTE"),
    ("screenshot", "Screenshot", "KEY_SYSRQ"), ("switchwin", "Switch window", "Alt-KEY_TAB"),
    ("overview", "Overview / app menu", "KEY_LEFTMETA"), ("lock", "Lock screen", "Super-KEY_L"),
    ("enter", "Enter", "KEY_ENTER"), ("escape", "Escape", "KEY_ESC"), ("delete", "Delete key", "KEY_DELETE"),
]
ACTION = {a[0]: a for a in ACTIONS}
CLICKS = [("left", "Left click", ["BTN_LEFT"]), ("double", "Double click", ["BTN_LEFT", "BTN_LEFT"]),
          ("right", "Right click", ["BTN_RIGHT"]), ("middle", "Middle click", ["BTN_MIDDLE"])]
CLICK = {c[0]: c for c in CLICKS}
_PLAIN = {" ": "KEY_SPACE", "\n": "KEY_ENTER", ".": "KEY_DOT", ",": "KEY_COMMA", "!": "Shift-KEY_1"}


def text_keys(text):
    """Text -> keys. Letters a–z, digits, space, . , ! and new line (same on all common layouts).
    -> (keys, unsupported characters)"""
    keys, bad = [], set()
    for ch in text:
        if "a" <= ch <= "z" or "0" <= ch <= "9":
            keys.append("KEY_" + ch.upper())
        elif "A" <= ch <= "Z":
            keys.append("Shift-KEY_" + ch)
        elif ch in _PLAIN:
            keys.append(_PLAIN[ch])
        else:
            bad.add(ch)
    return keys, bad


MODKEY = {"C": "KEY_LEFTCTRL", "Shift": "KEY_LEFTSHIFT", "Alt": "KEY_LEFTALT", "Super": "KEY_LEFTMETA"}


def combo_keys(v):
    """"C-KEY_A" -> ["KEY_LEFTCTRL", "KEY_A"] (for modmap outputs)."""
    parts = v.split("-")
    return [MODKEY.get(x, x) for x in parts[:-1]] + [parts[-1]]


def simple_keys(v, src=None):
    """A simple value (key string, action, click, or "self") -> list of keys, or None."""
    if v == "self":
        return [src] if src and not src.startswith("X") else None
    if isinstance(v, str) and v:
        return combo_keys(v)
    if isinstance(v, dict):
        if v.get("type") == "action" and v.get("id") in ACTION:
            return combo_keys(ACTION[v["id"]][2])
        if v.get("type") == "click" and v.get("click") in CLICK:
            return list(CLICK[v["click"]][2][:1])
    return None


def simple_label(v):
    if v == "self":
        return _("Normal button")
    if isinstance(v, dict):
        if v.get("type") == "action":
            return _(ACTION.get(v.get("id"), (0, "Action"))[1])
        if v.get("type") == "click":
            return _(CLICK.get(v.get("click"), (0, "Click"))[1])
    if isinstance(v, str) and v:
        parts = v.split("-")
        names = {"C": "Ctrl", "Shift": "Shift", "Alt": "Alt", "Super": "Super"}
        key = parts[-1].removeprefix("KEY_")
        return "+".join([names.get(x, x) for x in parts[:-1]] + [key.capitalize() if len(key) > 3 and not key.startswith("F") else key])
    return _("Choose")


# keys a mouse may send that are never offered as "other buttons"
NOT_BUTTONS = {"BTN_LEFT", "BTN_RIGHT", "BTN_TOUCH", "BTN_TOOL_FINGER", "BTN_TOOL_PEN", "KEY_LEFTCTRL", "KEY_RIGHTCTRL",
               "KEY_LEFTSHIFT", "KEY_RIGHTSHIFT", "KEY_LEFTALT", "KEY_RIGHTALT", "KEY_LEFTMETA", "KEY_RIGHTMETA"}


def other_label(k):
    """Title for a button the mouse sends as a key, e.g. KEY_F13 -> "Mouse key F13"."""
    return _("Mouse key {}").format(simple_label(k))


def output_keys(profiles):
    """Every key the bindings send – so the app does not mistake its own output for a new mouse button."""
    out = set()

    def add(v):
        if isinstance(v, str) and v and v != "self":
            out.update(combo_keys(v))
        elif isinstance(v, dict):
            t = v.get("type")
            if t == "action" and v.get("id") in ACTION:
                out.update(combo_keys(ACTION[v["id"]][2]))
            elif t == "click" and v.get("click") in CLICK:
                out.update(CLICK[v["click"]][2])
            elif t == "text":
                for x in text_keys(v.get("text", ""))[0]:
                    out.update(combo_keys(x))
            for key in ("key", "tap", "hold"):
                if key in v:
                    add(v[key])
            for st in v.get("steps") or []:
                add(st)
    for p in profiles:
        for lay in ("binds", "binds_shift"):
            for v in (p.get(lay) or {}).values():
                add(v)
    return out


def runner(*args):
    return [sys.executable, "-I", TURBO, *args]


def build_remap(binds, i, layer, skip=()):
    """binds -> (keymap remap, modmap remap for turbo)."""
    remap, mremap = {}, {}
    for k in ALL + sorted(x for x in binds if x not in ALL):   # + other keys the mouse sends
        if k in skip:
            continue
        v = binds.get(k)
        t = btype(v)
        if t == "key":
            remap[k] = v
        elif t == "action" and v.get("id") in ACTION:
            remap[k] = ACTION[v["id"]][2]
        elif t == "click" and v.get("click") in CLICK:
            c = CLICK[v["click"]][2]
            remap[k] = c[0] if len(c) == 1 else list(c)
        elif t == "text" and v.get("text"):
            keys, _bad = text_keys(v["text"])
            if keys:
                remap[k] = keys
        elif t == "disable":
            remap[k] = []
        elif t == "toggle" and v.get("key"):
            remap[k] = {"launch": runner("toggle", f"{i}-{k}", combo_for_ipc(v["key"]))}
        elif t == "nextprofile":
            remap[k] = {"launch": [LAUNCHER, "--next-profile"]}
        elif t == "taphold" and not k.startswith("X") and layer == "binds":
            tap, hold = simple_keys(v.get("tap"), k), simple_keys(v.get("hold"), k)
            if tap and hold:
                mremap[k] = {"held": hold if len(hold) > 1 else hold[0],
                             "alone": tap if len(tap) > 1 else tap[0],
                             "alone_timeout_millis": int(v.get("ms", 300))}
        elif t == "macro" and v.get("steps"):
            seq, delays = [], v.get("delays")
            for j, st in enumerate(v["steps"]):
                d = int(delays[j - 1]) if delays and j and j - 1 < len(delays) else int(v.get("delay", 0))
                if j and d > 0:
                    seq.append({"sleep": min(d, 5000)})
                seq.append(st)
            remap[k] = seq
        elif t == "script" and v.get("command", "").strip():
            remap[k] = {"launch": ["bash", "-c", v["command"]]}
        elif t == "turbo" and v.get("key") and not k.startswith("X") and layer == "binds":
            tid = f"{i}-{k}"
            mremap[k] = {"skip_key_event": True,
                         "press": {"launch": [sys.executable, "-I", TURBO, "start", tid, k,
                                              combo_for_ipc(v["key"]), str(int(v.get("rate", 10)))]},
                         "release": {"launch": [sys.executable, "-I", TURBO, "stop", tid]}}
    return remap, mremap


def backup(profiles):
    """Automatic copy; changes closer than 10 min overwrite the newest one. Keeps 10."""
    if not SETTINGS.get("backups", True):
        return
    os.makedirs(BACKUPS, exist_ok=True)
    files = sorted(f for f in os.listdir(BACKUPS) if f.endswith(".hypermouse.json"))
    if files and time.time() - os.path.getmtime(os.path.join(BACKUPS, files[-1])) < 600:
        path = os.path.join(BACKUPS, files[-1])
    else:
        path = os.path.join(BACKUPS, time.strftime("%Y-%m-%d_%H-%M-%S") + ".hypermouse.json")
    with open(path, "w") as f:
        json.dump(export_data(profiles), f, ensure_ascii=False, indent=1)
    files = sorted(f for f in os.listdir(BACKUPS) if f.endswith(".hypermouse.json"))
    for old in files[:-10]:
        os.unlink(os.path.join(BACKUPS, old))


def export_data(profiles):
    return {"format": "hypermouse", "version": 1, "profiles": profiles}


# One program can show its windows under several names (LibreOffice: "soffice" for the start window and
# dialogs, "libreoffice-writer" for Writer …; others: the menu entry's id vs. its window class).
# A profile matches all names of the programs it was given.
_LO = ["soffice", "libreoffice", "org.libreoffice.LibreOffice"] + \
      [f"libreoffice-{x}" for x in ("writer", "calc", "impress", "draw", "math", "base", "startcenter")]
_fam = {"at": -1e9, "map": {}}


def _families():
    """window name -> every name of the same program, from the installed programs (cached 5 min)."""
    if time.monotonic() - _fam["at"] < 300:
        return _fam["map"]
    m = {n: _LO for n in _LO}
    try:
        from gi.repository import Gio
        for ai in Gio.AppInfo.get_all():
            aid = (ai.get_id() or "").removesuffix(".desktop")
            wm = ai.get_string("StartupWMClass") if hasattr(ai, "get_string") else None
            names = {x for x in (aid, wm) if x}
            names |= {x.lower() for x in names}
            if len(names) > 1:
                for n in names:
                    m[n] = sorted(set(m.get(n, [])) | names)
    except Exception:
        pass
    _fam.update(at=time.monotonic(), map=m)
    return m


LO_PATTERN = "/(?i)(soffice|libreoffice)/"  # every LibreOffice window, whatever case or suffix (soffice.bin, Soffice …)


def app_classes(apps):
    """A profile's programs plus the other window names the same programs can have.
    Entries between slashes are patterns (xremap regex)."""
    fam = _families()
    out = list(apps or [])
    for a in list(out):
        out += [x for x in fam.get(a, fam.get(a.lower(), ())) if x not in out]
    if any("soffice" in a.lower() or "libreoffice" in a.lower() for a in out) and LO_PATTERN not in out:
        out.append(LO_PATTERN)
    return out


def app_matches(cls, apps):
    """Does the window class cls belong to one of these programs?"""
    import re
    for a in app_classes(apps):
        if a == cls or (len(a) > 2 and a[0] == a[-1] == "/" and re.search(a[1:-1], cls)):
            return True
    return False


REPO = "Dazfasta/hypermouse"
UPDATE_CACHE = os.path.expanduser("~/.cache/hypermouse/update.json")


def _ver(v):
    try:
        return tuple(int(x) for x in v.strip().lstrip("v").split(".")[:3])
    except ValueError:
        return (0,)


def newer_version(force=False):
    """-> the newest version on GitHub if it is newer than this one, else None.
    Asks GitHub at most every 3 hours (cached) unless force, so it costs nothing on a slow computer."""
    try:
        with open(UPDATE_CACHE) as f:
            c = json.load(f)
    except (OSError, ValueError):
        c = {}
    if force or time.time() - c.get("at", 0) > 3 * 3600:
        try:
            import urllib.request
            req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                         headers={"User-Agent": "Hypermouse", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=6) as r:
                c = {"at": time.time(), "latest": json.load(r).get("tag_name", "").lstrip("v")}
        except Exception:
            c = {"at": time.time() - 2 * 3600, "latest": c.get("latest")}  # offline: try again in an hour
        try:
            os.makedirs(os.path.dirname(UPDATE_CACHE), exist_ok=True)
            with open(UPDATE_CACHE, "w") as f:
                json.dump(c, f)
        except OSError:
            pass
    latest = c.get("latest") or ""
    return latest if latest and _ver(latest) > _ver(VERSION) else None


def self_installed():
    """True when Hypermouse came from its own installer (/usr/local) and can update itself.
    Package-manager installs (AUR, …) are updated by the package manager instead."""
    return os.path.abspath(__file__).startswith("/usr/local/")


_pkg = {}


def package_kind():
    """'deb' or 'rpm' when installed from the package on the release page, else None (AUR, installer …)."""
    if "k" not in _pkg:
        k = None
        if HERE == "/usr/share/hypermouse":
            if shutil.which("dpkg") and _run(["dpkg", "-S", __file__]).startswith("hypermouse:"):
                k = "deb"
            elif shutil.which("rpm") and _run(["rpm", "-qf", "--qf", "%{NAME}", __file__]) == "hypermouse":
                k = "rpm"
        _pkg["k"] = k
    return _pkg["k"]


def can_update():
    """True when the Update button can install the new version itself."""
    return self_installed() or package_kind() is not None


def gnome_ext_missing():
    """GNOME needs the small xremap Shell extension to tell which program is in front."""
    if desktop() != "gnome":
        return False
    dirs = [os.path.expanduser("~/.local/share/gnome-shell/extensions"), "/usr/share/gnome-shell/extensions"]
    return not any(os.path.isdir(os.path.join(d, GNOME_EXT)) for d in dirs)


def install_gnome_ext():
    """Downloads the xremap extension for this GNOME version from extensions.gnome.org. -> True if done."""
    import tempfile, urllib.request
    ver = (_run(["gnome-shell", "--version"]).split() or ["", "", "0"])[-1].split(".")[0]
    info = f"https://extensions.gnome.org/extension-info/?uuid={GNOME_EXT}&shell_version={ver}"
    req = urllib.request.Request(info, headers={"User-Agent": "Hypermouse"})
    with urllib.request.urlopen(req, timeout=15) as r:
        url = "https://extensions.gnome.org" + json.load(r)["download_url"]
    with tempfile.TemporaryDirectory() as tmp:
        z = os.path.join(tmp, "ext.zip")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Hypermouse"}), timeout=30) as r, \
                open(z, "wb") as f:
            f.write(r.read())
        if subprocess.run(["gnome-extensions", "install", "--force", z], capture_output=True).returncode != 0:
            return False
    subprocess.run(["gnome-extensions", "enable", GNOME_EXT], capture_output=True)
    return True


def save(profiles):
    """Saves the app's data and writes the xremap config. -> True if xremap must be restarted."""
    import yaml
    ensure_conf()
    with open(STORE + ".tmp", "w") as f:
        json.dump({"profiles": profiles, "settings": SETTINGS}, f, ensure_ascii=False, indent=1)
    os.replace(STORE + ".tmp", STORE)
    try:
        backup(profiles)
    except OSError:
        pass
    shift_maps, keymap, modmap = [], [], []
    g_shift, g_keymap, g_modmap = [], [], []   # "everywhere" profiles go last (fallback)
    ipc = hyper = False
    for i, p in enumerate(profiles):
        every = bool(p.get("everywhere"))
        if p.get("off") or (not every and not p.get("apps")):
            continue  # switched off, or no programs: the profile is not used
        app = {} if every else {"application": {"only": app_classes(p["apps"])}}
        hs = p.get("shift_btn")
        skip = (hs,) if hs else ()
        remap, mremap = build_remap(p.get("binds") or {}, i, "binds", skip)
        if hs:
            hyper = ipc = True
            mode = f"hypershift{i}"
            mremap[hs] = {"skip_key_event": True, "press": {"set_mode": mode}, "release": {"set_mode": "default"}}
            sremap, _unused = build_remap(p.get("binds_shift") or {}, i, "binds_shift", skip)
            (g_shift if every else shift_maps).append({"name": p["name"] + " (hypershift)", **app,
                                                       "mode": mode, "remap": sremap})
        if any("launch" in (v.get("press") or {}) for v in mremap.values()) or \
                any(btype(x) == "toggle" for x in list((p.get("binds") or {}).values()) + list((p.get("binds_shift") or {}).values())):
            ipc = True  # turbo/toggle send keys through xremap's control socket
        if mremap:
            (g_modmap if every else modmap).append({"name": p["name"] + " (buttons)", **app, "remap": mremap})
        (g_keymap if every else keymap).append({"name": p["name"], **app, "remap": remap})
    cfg = {}
    if ipc:
        cfg["ipc"] = {"socket": SOCKET, "inject": True}
    if hyper:
        cfg["default_mode"] = "default"
    if modmap or g_modmap:
        cfg["modmap"] = modmap + g_modmap
    # first match wins: hypershift layers first, then program profiles, then "everywhere"
    cfg["keymap"] = shift_maps + g_shift + keymap + g_keymap
    try:
        with open(CONFIG) as f:
            had_ipc = "ipc" in (yaml.safe_load(f) or {})
    except (FileNotFoundError, yaml.YAMLError):
        had_ipc = False
    with open(CONFIG + ".tmp", "w") as f:
        f.write("# Generated by Hypermouse – edit your bindings in the app instead.\n")
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
    os.replace(CONFIG + ".tmp", CONFIG)
    return had_ipc != ipc


# ---------------- windows (per desktop) ----------------
def desktop():
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland"
    if os.environ.get("SWAYSOCK"):
        return "sway"
    if os.environ.get("NIRI_SOCKET"):
        return "niri"
    cur = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    if "gnome" in cur:
        return "gnome"
    if "kde" in cur:
        return "kde"
    if os.environ.get("XDG_SESSION_TYPE") == "x11" or (os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY")):
        return "x11"
    return cur or "unknown"


def _run(args, timeout=3):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


_bus = {"conn": None}


def _gnome(method):
    # in-process D-Bus call (no new process every half second); gdbus as a fallback
    try:
        from gi.repository import Gio, GLib
        if _bus["conn"] is None:
            _bus["conn"] = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        r = _bus["conn"].call_sync("org.gnome.Shell", "/com/k0kubun/Xremap", "com.k0kubun.Xremap", method,
                                   None, GLib.VariantType("(s)"), Gio.DBusCallFlags.NONE, 1000, None)
        return r.unpack()[0] or None
    except Exception:
        pass
    out = _run(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path",
                "/com/k0kubun/Xremap", "--method", f"com.k0kubun.Xremap.{method}"]).strip()
    if not out:
        return None
    return out[out.index("'") + 1:out.rindex("'")]


def _sway_nodes(tree):
    stack = [tree]
    while stack:
        n = stack.pop()
        if n.get("pid") or n.get("app_id") or n.get("window_properties"):
            yield n
        stack += n.get("nodes", []) + n.get("floating_nodes", [])


def _sway_class(n):
    return n.get("app_id") or (n.get("window_properties") or {}).get("class")


def _x11_class(wid):
    out = _run(["xprop", "-id", wid, "WM_CLASS"])
    parts = [p.strip().strip('"') for p in out.split("=", 1)[-1].split(",")] if "=" in out else []
    return parts[-1] if parts else None


def _kde_journal_classes():
    """KDE Wayland without kdotool: xremap logs "active window: caption: '…', class: '…'"."""
    out = _run(["journalctl", "--user", "-u", SERVICE, "-n", "3000", "-o", "cat", "--no-pager"], timeout=5)
    found = []
    for line in out.splitlines():
        if "active window:" in line and "class: '" in line:
            c = line.rsplit("class: '", 1)[1].split("'", 1)[0]
            if c:
                found.append(c)
    return found


def _list_windows_xremap():
    """`xremap --list-windows` (X11, Hyprland, wlroots, niri …) -> classes."""
    out = _run([xremap_bin() or "xremap", "--list-windows"], timeout=5)
    classes = []
    for line in out.splitlines():
        for key in ("class:", "app_id:", "wm_class:"):
            if key in line:
                v = line.split(key, 1)[1].strip().strip(",").strip("'\"")
                v = v.split()[0].strip("'\",") if v else ""
                if v:
                    classes.append(v)
    return classes


def open_windows():
    """Window classes of all open windows (empty if the desktop is not supported)."""
    d = desktop()
    try:
        if d == "gnome":
            s = _gnome("WMClasses")
            return sorted(set(json.loads(s))) if s else []
        if d == "hyprland":
            return sorted({c["class"] for c in json.loads(_run(["hyprctl", "-j", "clients"]) or "[]") if c.get("class")})
        if d == "sway":
            return sorted({c for n in _sway_nodes(json.loads(_run(["swaymsg", "-t", "get_tree"]) or "{}"))
                           if (c := _sway_class(n))})
        if d == "niri":
            return sorted({w["app_id"] for w in json.loads(_run(["niri", "msg", "-j", "windows"]) or "[]") if w.get("app_id")})
        if d == "kde":
            if shutil.which("kdotool"):
                ids = _run(["kdotool", "search", "--class", "."]).split()
                return sorted({c.strip() for i in ids if (c := _run(["kdotool", "getwindowclassname", i]))})
            return sorted(set(_kde_journal_classes()))
        if d == "x11" and shutil.which("xprop"):
            out = _run(["xprop", "-root", "_NET_CLIENT_LIST"])
            ids = [w.strip() for w in out.split("#", 1)[-1].split(",")] if "#" in out else []
            return sorted({c for w in ids if (c := _x11_class(w))})
        if d not in ("gnome", "kde"):
            return sorted(set(_list_windows_xremap()))
    except (ValueError, KeyError, TypeError):
        pass
    return []


def active_window():
    """Window class of the focused window, or None."""
    d = desktop()
    try:
        if d == "gnome":
            return _gnome("WMClass")
        if d == "hyprland":
            return json.loads(_run(["hyprctl", "-j", "activewindow"]) or "{}").get("class")
        if d == "sway":
            for n in _sway_nodes(json.loads(_run(["swaymsg", "-t", "get_tree"]) or "{}")):
                if n.get("focused"):
                    return _sway_class(n)
        if d == "niri":
            return (json.loads(_run(["niri", "msg", "-j", "focused-window"]) or "{}") or {}).get("app_id")
        if d == "kde":
            if shutil.which("kdotool"):
                return _run(["kdotool", "getactivewindow", "getwindowclassname"]).strip() or None
            seen = _kde_journal_classes()
            return seen[-1] if seen else None
        if d == "x11" and shutil.which("xprop"):
            out = _run(["xprop", "-root", "_NET_ACTIVE_WINDOW"])
            wid = out.split("#", 1)[-1].strip().split(",")[0] if "#" in out else ""
            return _x11_class(wid) if wid and wid != "0x0" else None
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def can_list_windows():
    d = desktop()
    return d in ("gnome", "hyprland", "sway", "niri", "kde") or (d == "x11" and bool(shutil.which("xprop")))


def profile_for(cls, profiles):
    """The profile that applies to this window class (program profiles before 'everywhere')."""
    for p in profiles:
        if cls and not p.get("everywhere") and app_matches(cls, p.get("apps")):
            return p
    for p in profiles:
        if p.get("everywhere"):
            return p
    return None


def toggle():
    """Emergency stop: turns all bindings off / on."""
    set_language((read_store().get("settings") or {}).get("language"))
    if service_active():
        subprocess.run(runner("release-all"), stderr=subprocess.DEVNULL)  # let go of held keys first
        systemctl("stop", SERVICE)
        subprocess.run(["pkill", "-f", "hm-turbo.py"], stderr=subprocess.DEVNULL)
        notify(_("Hypermouse OFF"), _("All mouse bindings are off. Press the shortcut again to turn them on."))
    else:
        systemctl("start", SERVICE)
        notify(_("Hypermouse ON"), _("Your mouse bindings are active again."))


def next_profile():
    """Switches to the next profile for the focused program (profiles that share a program)."""
    data = read_store()
    profiles = data.get("profiles") or []
    SETTINGS.update(data.get("settings") or {})
    set_language(SETTINGS.get("language"))
    cls = active_window()
    group = [p for p in profiles if not p.get("everywhere") and cls and app_matches(cls, p.get("apps"))]
    if not group:
        group = [p for p in profiles if p.get("everywhere")]
    if len(group) < 2:
        notify("Hypermouse", _("There is only one profile for this program."), 2000)
        return
    cur = next((j for j, p in enumerate(group) if not p.get("off")), -1)
    nxt = group[(cur + 1) % len(group)]
    for p in group:
        p["off"] = p is not nxt
        if not p["off"]:
            p.pop("off")
    if save(profiles) and service_active():
        systemctl("restart", SERVICE)
    notify(_("{} profile active").format(nxt['name']), _("Switched profile."), 1800)


# ---------------- DPI (openrazer, libratbag) ----------------
def dpi_devices():
    """-> [(backend, id, name, max_dpi)] for mice whose DPI can be set."""
    out = []
    try:
        from openrazer.client import DeviceManager
        for d in DeviceManager().devices:
            if d.type == "mouse" and d.has("dpi"):
                out.append(("openrazer", d.serial, d.name, int(getattr(d, "max_dpi", 0) or 20000)))
    except Exception:
        pass
    if shutil.which("ratbagctl"):
        for line in _run(["ratbagctl", "list"]).splitlines():
            if ":" in line:
                rid, name = line.split(":", 1)
                out.append(("ratbag", rid.strip(), name.strip(), 26000))
    return out


def get_dpi(dev):
    backend, did = dev[0], dev[1]
    try:
        if backend == "openrazer":
            from openrazer.client import DeviceManager
            for d in DeviceManager().devices:
                if d.serial == did:
                    return int(d.dpi[0])
        elif backend == "ratbag":
            out = _run(["ratbagctl", did, "dpi", "get"]).strip()
            return int("".join(ch for ch in out.split("@")[0] if ch.isdigit()) or 0)
    except Exception:
        pass
    return 0


def set_dpi(dev, value):
    backend, did = dev[0], dev[1]
    try:
        if backend == "openrazer":
            from openrazer.client import DeviceManager
            for d in DeviceManager().devices:
                if d.serial == did:
                    d.dpi = (int(value), int(value))
                    return True
        elif backend == "ratbag":
            return subprocess.run(["ratbagctl", did, "dpi", "set", str(int(value))],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except Exception:
        pass
    return False


# ---------------- RGB: whole computer or per profile (openrazer, libratbag) ----------------
RGB_TYPES = ("mouse", "mousemat", "mousedock")
RGB_SAVED = os.path.join(CONF, "rgb-saved.json")   # your own lighting, to put back afterwards


def rgb_mode(settings):
    """"off" (leave the lighting alone), "all" (one colour everywhere) or "program"."""
    return settings.get("rgb_mode") or ("program" if settings.get("rgb") else "off")


def rgb_devices():
    """-> [(backend, id, name)] for mice (and Razer mouse mats) whose colour can be set."""
    out = []
    try:
        from openrazer.client import DeviceManager
        for d in DeviceManager().devices:
            if d.type in RGB_TYPES and d.fx.has("static"):
                out.append(("openrazer", d.serial, d.name))
    except Exception:
        pass
    if shutil.which("ratbagctl"):
        for line in _run(["ratbagctl", "list"]).splitlines():
            if ":" in line:
                rid, name = line.split(":", 1)
                out.append(("ratbag", rid.strip(), name.strip()))
    return out


def _razer(did):
    from openrazer.client import DeviceManager
    return next((d for d in DeviceManager().devices if d.serial == did), None)


def get_rgb(dev):
    """The current lighting, so it can be put back exactly: (effect, colour bytes) or None."""
    try:
        if dev[0] == "openrazer":
            d = _razer(dev[1])
            return (d.fx.effect, bytes(d.fx.colors)) if d is not None else None
    except Exception:
        pass
    return None


RGB_PRESETS = ["#44d62c", "#0080ff", "#8000ff", "#ff2a9d", "#ff3000", "#ffb000", "#7fe9ff", "#ffffff"]


def parse_rgb(value):
    """"#rrggbb" | "breath:#rrggbb" | "spectrum" | "wave"  ->  (effect, "#rrggbb" or None)"""
    value = value or ""
    if value.startswith("#"):
        return "static", value
    kind, _sep, col = value.partition(":")
    return kind, (col or None)


def set_rgb(dev, value):
    effect, color = parse_rgb(value)
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5)) if color else (0, 170, 255)
    try:
        if dev[0] == "openrazer":
            d = _razer(dev[1])
            if d is None:
                return False
            fx = d.fx
            if effect == "breath" and fx.has("breath_single"):
                return bool(fx.breath_single(r, g, b))
            if effect == "wave" and fx.has("wave"):
                return bool(fx.wave(1))
            if effect in ("spectrum", "wave") and fx.has("spectrum"):
                return bool(fx.spectrum())
            return bool(fx.static(r, g, b))
        if dev[0] == "ratbag":
            mode = {"breath": "breathing", "spectrum": "cycle", "wave": "cycle"}.get(effect, "on")
            args = ["ratbagctl", dev[1], "led", "0", "set", "mode", mode]
            if mode != "cycle":
                args += ["color", "%02x%02x%02x" % (r, g, b)]
            return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except Exception:
        pass
    return False


def restore_rgb(dev, state):
    """Put back what get_rgb() saw (static, breathing, spectrum, wave, off)."""
    if not state or dev[0] != "openrazer":
        return
    effect, c = state
    try:
        d = _razer(dev[1])
        if d is None:
            return
        if effect == "spectrum":
            d.fx.spectrum()
        elif effect == "none":
            d.fx.none()
        elif effect == "breathSingle" and len(c) >= 3:
            d.fx.breath_single(c[0], c[1], c[2])
        elif effect == "breathRandom":
            d.fx.breath_random()
        elif effect == "wave":
            d.fx.wave(1)
        elif len(c) >= 3:
            d.fx.static(c[0], c[1], c[2])
    except Exception:
        pass


# ---------------- battery (openrazer, kernel power_supply) ----------------
_bat = {"devs": None, "at": 0.0}


def batteries():
    """-> [(name, percent, plugged_in)] for wireless mice that report their battery.
    The device list is cached for a minute, so a check is one quick read per mouse."""
    out = []
    try:
        if _bat["devs"] is None or time.monotonic() - _bat["at"] > 60:
            from openrazer.client import DeviceManager
            _bat["devs"] = [d for d in DeviceManager().devices if d.type == "mouse" and d.has("battery")]
            _bat["at"] = time.monotonic()
        for d in _bat["devs"]:
            out.append((d.name, int(d.battery_level), bool(d.is_charging)))
    except Exception:
        _bat["devs"] = None
    base = "/sys/class/power_supply"
    for n in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        def rd(f):
            try:
                with open(os.path.join(base, n, f)) as fh:
                    return fh.read().strip()
            except OSError:
                return ""
        if rd("scope") == "Device" and rd("capacity").isdigit() and "mouse" in (rd("model_name") + n).lower():
            out.append((rd("model_name") or n, int(rd("capacity")), rd("status") in ("Charging", "Full")))
    return out
