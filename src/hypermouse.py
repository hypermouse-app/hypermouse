#!/usr/bin/env python3
"""Hypermouse – custom mouse buttons per program on Linux (powered by xremap).

Each profile = its own bindings + the programs it applies to (or every program).
Everywhere else the buttons work as usual."""
import json, os, re, shutil, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hm_common import *          # noqa: F401,F403  (paths, settings, save/load, windows)
import hm_common as hm
from hm_i18n import _, set_language, available

if "--toggle" in sys.argv:       # emergency stop from a keyboard shortcut
    hm.toggle()
    sys.exit(0)
if "--next-profile" in sys.argv:
    hm.next_profile()
    sys.exit(0)
if "--version" in sys.argv:
    print("Hypermouse", VERSION)
    sys.exit(0)

# Draw with the CPU (cairo) unless you choose otherwise: for a small, mostly still window it is just as
# smooth, and it saves ~250 MB of memory that the GPU driver otherwise maps into the app.
os.environ.setdefault("GSK_RENDERER", "cairo")
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gdk, GLib, Gio
import evdev
import evdev.ecodes as ec

MODKEYS = {"KEY_LEFTCTRL", "KEY_RIGHTCTRL", "KEY_LEFTSHIFT", "KEY_RIGHTSHIFT",
           "KEY_LEFTALT", "KEY_RIGHTALT", "KEY_LEFTMETA", "KEY_RIGHTMETA"}
MODMASK = (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
           | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK)
HIDE = {APP_ID, "com.rastersoft.ding", "gnome-shell", ""}   # never suggested as programs
KB_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
STOP_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/hypermouse-toggle/"
STOP_KEY = "<Control><Alt>End"
FEEDBACK_URL = "https://github.com/Dazfasta/hypermouse/issues/new"
DONATE_URL = ""          # GitHub Sponsors / Ko-fi – the Donate button appears when this is set


def _app_names():
    """window -> program name, from installed programs (.desktop)."""
    m = {}
    for ai in Gio.AppInfo.get_all():
        try:
            n = ai.get_display_name() or ai.get_name()
            aid = (ai.get_id() or "").removesuffix(".desktop")
            if aid: m.setdefault(aid, n); m.setdefault(aid.lower(), n)
            wm = ai.get_string("StartupWMClass") if isinstance(ai, Gio.DesktopAppInfo) else None
            if wm: m[wm] = n; m[wm.lower()] = n
        except Exception:
            pass
    for n in ("soffice", "libreoffice"):  # LibreOffice's start window and dialogs
        m.setdefault(n, "LibreOffice")
    return m


APPNAMES = None


def app_name(cls):
    global APPNAMES
    if APPNAMES is None:
        APPNAMES = _app_names()
    return APPNAMES.get(cls) or APPNAMES.get(cls.lower()) or cls


def group_apps(apps):
    """Merges window classes with the same program name: [(name, [classes])]."""
    out = {}
    for a in apps:
        out.setdefault(app_name(a), []).append(a)
    return list(out.items())


def apply_theme():
    Adw.StyleManager.get_default().set_color_scheme(
        {"light": Adw.ColorScheme.FORCE_LIGHT, "dark": Adw.ColorScheme.FORCE_DARK}.get(
            SETTINGS.get("theme"), Adw.ColorScheme.DEFAULT))


def autostart_on():
    return systemctl("is-enabled", "-q", SERVICE)


def gnome_shortcuts():
    try:
        src = Gio.SettingsSchemaSource.get_default()
        return src.lookup(KB_SCHEMA, True) is not None and "gnome" in desktop()
    except Exception:
        return False


def ensure_helpers():
    """First start: turn on the background services and (on GNOME) the emergency-stop shortcut."""
    if not SETTINGS.get("setup_done"):
        systemctl("enable", "--now", TRAY_SERVICE)
        systemctl("enable", SERVICE)
        SETTINGS["setup_done"] = True
        try:
            data = read_store()
            data.setdefault("settings", {})["setup_done"] = True
            ensure_conf()
            with open(STORE, "w") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
        except OSError:
            pass
    else:
        systemctl("start", TRAY_SERVICE)
    data = read_store()
    if data.get("profiles") and (data.get("settings") or {}).get("cfg_ver") != VERSION:
        # after an update: write the bindings again so they get the new version's improvements
        try:
            profiles = load()              # also reads the settings
            SETTINGS["cfg_ver"] = VERSION  # saved together with them
            save(profiles)
            if service_active():
                systemctl("restart", SERVICE)
            data = read_store()
        except Exception:
            pass
    if (data.get("settings") or {}).get("quit"):  # opened again after Quit in the tray: bindings back on
        systemctl("start", SERVICE)
        data["settings"]["quit"] = False
        try:
            with open(STORE, "w") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
        except OSError:
            pass
    if gnome_shortcuts():
        try:
            mk = Gio.Settings.new(KB_SCHEMA)
            lst = list(mk.get_strv("custom-keybindings"))
            if STOP_PATH not in lst:
                kb = Gio.Settings.new_with_path(KB_SCHEMA + ".custom-keybinding", STOP_PATH)
                kb.set_string("name", "Hypermouse on/off (emergency stop)")
                kb.set_string("command", "hypermouse --toggle")
                kb.set_string("binding", STOP_KEY)
                mk.set_strv("custom-keybindings", lst + [STOP_PATH])
        except Exception:
            pass


def stop_key_label():
    if not gnome_shortcuts():
        return None
    try:
        kb = Gio.Settings.new_with_path(KB_SCHEMA + ".custom-keybinding", STOP_PATH)
        ok, key, mods = Gtk.accelerator_parse(kb.get_string("binding"))
        return Gtk.accelerator_get_label(key, mods) if ok else "not set"
    except Exception:
        return None


def input_problem():
    """-> (text, fix) for what is missing, or None. fix is None, "input" or "gnome-ext"."""
    if not hm.xremap_bin():
        return _("xremap is not installed. Install the xremap package for your desktop (see README)."), None
    if not evdev.list_devices():
        return _("No access to your mouse. Log out and in again after installing (or run: sudo usermod -aG input $USER)."), None
    chosen = read_lines(MICE)
    locked = []
    for ev in os.listdir("/sys/class/input"):
        if ev.startswith("event"):
            try:
                with open(f"/sys/class/input/{ev}/device/name") as f:
                    if f.read().strip() in chosen and not os.access(f"/dev/input/{ev}", os.R_OK):
                        locked.append(ev)
            except OSError:
                pass
    if locked:
        return _("Some buttons of your mouse are blocked (side keypad)."), "input"
    if not os.access("/dev/uinput", os.W_OK):
        return _("No access to /dev/uinput. Log out and in again after installing (the Hypermouse udev rule gives access)."), None
    if hm.gnome_ext_missing():
        return _("Hypermouse can't see which program is in front – GNOME needs the small xremap extension."), "gnome-ext"
    return None


def pretty(v):
    if not v:
        return _("Default")
    if isinstance(v, dict):
        t = v.get("type")
        if t == "action":
            return _(ACTION.get(v.get("id"), (0, "Action"))[1])
        if t == "click":
            return _(CLICK.get(v.get("click"), (0, "Click"))[1])
        if t == "text":
            x = v.get("text", "").replace("\n", "⏎")
            return _("Text: {}").format(x if len(x) <= 18 else x[:17] + "…")
        if t == "disable":
            return _("Disabled")
        if t == "taphold":
            return _("Tap: {} · Hold: {}").format(simple_label(v.get('tap')), simple_label(v.get('hold')))
        if t == "toggle":
            return _("Hold down: {}").format(simple_label(v.get('key')))
        if t == "nextprofile":
            return _("Next profile")
        if t == "macro":
            st = v.get("steps") or []
            txt = " → ".join(pretty(x) for x in st[:4]) + (" …" if len(st) > 4 else "")
            return _("Macro: {}").format(txt)
        if t == "turbo":
            return _("Turbo: {} ({}/s)").format(pretty(v.get('key')), int(v.get('rate', 10)))
        if t == "script":
            c = v.get("command", "")
            return _("Script: {}").format(c if len(c) <= 22 else c[:21] + "…")
        return _("Default")
    parts = v.split("-")
    names = {"C": "Ctrl", "Shift": "Shift", "Alt": "Alt", "Super": "Super"}
    out = [names.get(p, p) for p in parts[:-1]]
    key = parts[-1].removeprefix("KEY_")
    return "+".join(out + [key.capitalize() if len(key) > 3 and not key.startswith("F") else key])


CSS = b"""
/* pressed button: lights up at once, then fades out softly (GPU-cheap CSS transition) */
row.hm-row { transition: background-color 650ms ease-out; }
row.hm-row.hm-hit { background-color: alpha(@accent_bg_color, 0.45); transition: background-color 60ms ease-in; }
"""


def watch_output(callback, listen):
    """Reads xremap's virtual device: only the chosen mice's buttons arrive there (not the keyboard).
    Only while listen is set (the window is in front): every mouse movement passes through that device,
    so reading it in the background would cost CPU while you play."""
    import select

    def name(code):
        n = ec.KEY.get(code) or ec.BTN.get(code)
        return n[0] if isinstance(n, (list, tuple)) else n   # newer python-evdev gives tuples for codes with two names
    while True:
        listen.wait()
        dev = None
        for p in evdev.list_devices():
            try:
                d = evdev.InputDevice(p)
                if d.name == OUTPUT_NAME:
                    dev = d
                    break
                d.close()
            except OSError:
                pass
        if not dev:
            time.sleep(2)
            continue
        try:
            while listen.is_set():
                if not select.select([dev.fd], [], [], 0.5)[0]:
                    continue
                for e in dev.read():
                    if e.type == ec.EV_KEY and e.value == 1 and name(e.code):
                        GLib.idle_add(callback, name(e.code))
                    elif e.type == ec.EV_REL and e.code == ec.REL_HWHEEL and e.value:
                        GLib.idle_add(callback, "XLeftScroll" if e.value < 0 else "XRightScroll")
                    elif e.type == ec.EV_REL and e.code == ec.REL_WHEEL and e.value:
                        GLib.idle_add(callback, "XUpScroll" if e.value > 0 else "XDownScroll")
        except OSError:
            time.sleep(1)
        finally:
            try:
                dev.close()
            except Exception:
                pass


def mice():
    """Namn på alla inkopplade enheter som är möss (utom xremaps egen)."""
    out = set()
    for p in evdev.list_devices():
        try:
            d = evdev.InputDevice(p)
            c = d.capabilities()
            if d.name != OUTPUT_NAME and ec.REL_X in c.get(ec.EV_REL, []) and ec.BTN_LEFT in c.get(ec.EV_KEY, []):
                out.add(d.name)
        except OSError:
            pass
    return sorted(out, key=str.lower)


def seen_mice():
    return read_lines(SEEN_MICE)


def seen_buttons():
    return read_lines(SEEN_BTN)


def remember_button(k):
    s = seen_buttons()
    if k in s:
        return
    s.add(k)
    write_lines(SEEN_BTN, s)


def remember_mouse(name):
    s = seen_mice()
    if name in s:
        return
    s.add(name)
    write_lines(SEEN_MICE, s)


def watch_motion(callback, stop):
    """Lyssnar (utan att fånga) på alla musliknande enheter; en enhet räknas som mus
    först när den flyttar pekaren. Musmattor och tangentbordsmottagare gör aldrig det."""
    open_devs = {}
    not_mice = set()      # keyboards, pads … – looked at once, never opened again (until unplugged)

    def reader(path, dev):
        try:
            for e in dev.read_loop():
                if stop.is_set():
                    break
                if e.type == ec.EV_REL and e.code in (ec.REL_X, ec.REL_Y) and e.value:
                    GLib.idle_add(callback, dev.name)
                    break
        except OSError:
            pass
        finally:
            try: dev.close()
            except Exception: pass

    while not stop.is_set():
        now = set(evdev.list_devices())
        not_mice &= now                      # an unplugged device may come back as something else
        for pth in now - set(open_devs) - not_mice:
            try:
                d = evdev.InputDevice(pth)
                c = d.capabilities()
                if d.name != OUTPUT_NAME and ec.REL_X in c.get(ec.EV_REL, []) and ec.BTN_LEFT in c.get(ec.EV_KEY, []):
                    open_devs[pth] = d
                    threading.Thread(target=reader, args=(pth, d), daemon=True).start()
                else:
                    not_mice.add(pth)
                    d.close()
            except OSError:
                pass
        for pth in set(open_devs) - now:     # unplugged mouse: let it be found again
            open_devs.pop(pth, None)
        stop.wait(3)


def chosen_mice():
    return read_lines(MICE)  # new user: empty – the first mouse that moves is switched on


def save_mice(names):
    write_lines(MICE, names)


def pretty_mouse(name):
    # "Logitech Logitech G502" -> "Logitech G502"
    w = name.split()
    if len(w) > 1 and w[0].lower() == w[1].lower():
        w = w[1:]
    return " ".join(w)


def key_from_event(keycode, state):
    """-> ("KEY_X"-kombination | None, namn). None för modifierare/okänt."""
    name = ec.KEY.get(keycode - 8)
    if isinstance(name, (list, tuple)):
        name = name[0]
    if not name or name in MODKEYS:
        return None, name
    mods = []
    if state & Gdk.ModifierType.CONTROL_MASK: mods.append("C")
    if state & Gdk.ModifierType.SHIFT_MASK: mods.append("Shift")
    if state & Gdk.ModifierType.ALT_MASK: mods.append("Alt")
    if state & Gdk.ModifierType.SUPER_MASK: mods.append("Super")
    return "-".join(mods + [name]), name


class LightingRows:
    """Effect + colour + ready-made colours. value: "#rrggbb", "breath:#rrggbb", "spectrum" or "wave"."""
    EFFECTS = [("static", "Static", "One colour that stays on"), ("breath", "Breathing", "The colour slowly fades in and out"),
               ("spectrum", "Rainbow", "Cycles through every colour"), ("wave", "Wave", "Colours flow across the device")]
    _css = False

    def __init__(self, on_change):
        self.on_change, self.filling = on_change, False
        if not LightingRows._css:
            prov = Gtk.CssProvider()
            prov.load_from_string("".join(f".hm-sw-{c[1:]} {{ background: {c}; min-width: 26px; min-height: 26px; "
                                          f"padding: 0; border-radius: 999px; }}" for c in RGB_PRESETS))
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            LightingRows._css = True
        self.effect = Adw.ComboRow(title=_("Effect"), model=Gtk.StringList.new([_(e[1]) for e in self.EFFECTS]),
                                   tooltip_text=_("How the light behaves"))
        self.effect.connect("notify::selected", self.changed)
        self.color_row = Adw.ActionRow(title=_("Colour"), tooltip_text=_("Pick any colour you like"))
        self.btn = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), valign=Gtk.Align.CENTER)
        self.btn.connect("notify::rgba", self.changed)
        self.color_row.add_suffix(self.btn)
        self.color_row.set_activatable_widget(self.btn)
        self.ready = Adw.ActionRow(title=_("Ready-made colours"), tooltip_text=_("Click a colour to use it"))
        box = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        for c in RGB_PRESETS:
            b = Gtk.Button(css_classes=[f"hm-sw-{c[1:]}"], tooltip_text=c)
            b.connect("clicked", lambda _b, c=c: self.btn.set_rgba(self._rgba(c)))
            box.append(b)
        self.ready.add_suffix(box)
        self.rows = [self.effect, self.color_row, self.ready]

    @staticmethod
    def _rgba(c):
        x = Gdk.RGBA()
        x.parse(c)
        return x

    def add_to(self, grp):
        for r in self.rows:
            grp.add(r)

    def set_visible(self, on):
        self.effect.set_visible(on)
        has_col = self.EFFECTS[self.effect.get_selected()][0] in ("static", "breath")
        self.color_row.set_visible(on and has_col)
        self.ready.set_visible(on and has_col)

    def set_value(self, value):
        self.filling = True
        eff, col = parse_rgb(value)
        self.effect.set_selected(next((i for i, e in enumerate(self.EFFECTS) if e[0] == eff), 0))
        self.btn.set_rgba(self._rgba(col or "#00aaff"))
        self.filling = False
        self.effect.set_subtitle(_(self.EFFECTS[self.effect.get_selected()][2]))
        self.set_visible(self.effect.get_visible())

    def value(self):
        c = self.btn.get_rgba()
        col = "#%02x%02x%02x" % (round(c.red * 255), round(c.green * 255), round(c.blue * 255))
        eff = self.EFFECTS[self.effect.get_selected()][0]
        return {"static": col, "breath": "breath:" + col}.get(eff, eff)

    def changed(self, *_p):
        self.effect.set_subtitle(_(self.EFFECTS[self.effect.get_selected()][2]))
        self.set_visible(self.effect.get_visible())
        if not self.filling:
            self.on_change(self.value())


class KeyPicker(Gtk.Box):
    """A key, shortcut, common action or click: click to press a key, ▾ to pick from a list."""

    def __init__(self, dialog, value, allow_self=False, allow_clicks=True):
        super().__init__(css_classes=["linked"], valign=Gtk.Align.CENTER)
        self.dialog, self.value = dialog, value
        self.btn = Gtk.Button(tooltip_text=_("Click, then press a key or mouse button"))
        self.btn.connect("clicked", lambda *_: dialog.start_capture(self))
        self.append(self.btn)
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        opts = ([("self", _("Normal button"))] if allow_self else []) + \
               ([({"type": "click", "click": c[0]}, _(c[1])) for c in CLICKS] if allow_clicks else []) + \
               [({"type": "action", "id": a[0]}, _(a[1])) for a in ACTIONS]
        for v, label in opts:
            lb.append(Gtk.Label(label=label, xalign=0, margin_start=8, margin_end=8, margin_top=4, margin_bottom=4))
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                                max_content_height=320, propagate_natural_width=True)
        sc.set_child(lb)
        pop = Gtk.Popover(child=sc)
        lb.set_activate_on_single_click(True)
        lb.connect("row-activated", lambda _l, row: (self.set_value(opts[row.get_index()][0]), pop.popdown()))
        self.append(Gtk.MenuButton(popover=pop, tooltip_text=_("Pick from a list")))
        self.refresh()

    def set_value(self, v):
        self.value = v
        self.refresh()

    def refresh(self):
        self.btn.set_label(_("Press a key…") if self.dialog.capture is self else simple_label(self.value))


class BindDialog(Adw.Dialog):
    BASIC = [("action", _("Common action")), ("key", _("Key or shortcut")), ("click", _("Mouse click")),
             ("disable", _("Do nothing (disable button)")), ("script", _("Run command / script"))]
    ADVANCED = [("taphold", _("Tap / hold (two actions)")), ("toggle", _("Hold down (press again to let go)")),
                ("macro", _("Macro (several keys)")), ("turbo", _("Turbo (hold = repeat)")), ("text", _("Type text")),
                ("nextprofile", _("Switch to next profile"))]

    def __init__(self, title, value, allow_turbo, on_save):
        super().__init__(title=title, content_width=460)
        self.on_save = on_save
        self.capture = None  # "key" | "macro" | "turbo" | KeyPicker
        t = btype(value) or "action"
        vd = value if isinstance(value, dict) else {}
        self.key = value if t == "key" else None
        self.steps = list(vd.get("steps", [])) if t == "macro" else []
        self.delays = list(vd.get("delays") or []) if t == "macro" else []
        self.last_t = None
        self.tkey = vd.get("key") if t == "turbo" else None
        types = self.BASIC + [x for x in self.ADVANCED if SETTINGS.get("advanced") or x[0] == t]
        no_hold = ("turbo", "taphold")
        self.types = [x for x in types if allow_turbo or x[0] not in no_hold]

        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        cancel = Gtk.Button(label=_("Cancel"))
        cancel.connect("clicked", lambda *_: self.close())
        save_b = Gtk.Button(label=_("Save"))
        save_b.add_css_class("suggested-action")
        save_b.connect("clicked", self.do_save)
        hb.pack_start(cancel)
        hb.pack_end(save_b)
        tv.add_top_bar(hb)
        page = Adw.PreferencesPage()

        g = Adw.PreferencesGroup()
        self.combo = Adw.ComboRow(title=_("Action"), model=Gtk.StringList.new([_(x[1]) for x in self.types]),
                                  tooltip_text=_("What this mouse button should do"))
        idx = [x[0] for x in self.types].index(t) if t in [x[0] for x in self.types] else 0
        self.combo.set_selected(idx)
        self.combo.connect("notify::selected", lambda *_: self.show_kind())
        g.add(self.combo)
        page.add(g)

        # färdig handling
        self.g_action = Adw.PreferencesGroup()
        self.act = Adw.ComboRow(title=_("Does"), model=Gtk.StringList.new([_(a[1]) for a in ACTIONS]),
                                tooltip_text=_("Pick a common action, like copy, volume or screenshot"),
                                enable_search=True)
        ids = [a[0] for a in ACTIONS]
        self.act.set_selected(ids.index(vd["id"]) if t == "action" and vd.get("id") in ids else 0)
        self.g_action.add(self.act)
        page.add(self.g_action)

        # musklick
        self.g_click = Adw.PreferencesGroup()
        self.clk = Adw.ComboRow(title=_("Click"), model=Gtk.StringList.new([_(c[1]) for c in CLICKS]),
                                tooltip_text=_("Which mouse click the button sends"))
        cids = [c[0] for c in CLICKS]
        self.clk.set_selected(cids.index(vd["click"]) if t == "click" and vd.get("click") in cids else 1)
        self.g_click.add(self.clk)
        page.add(self.g_click)

        # text
        self.g_text = Adw.PreferencesGroup(description=_("Letters a–z, digits, space, . , ! and new line."))
        self.txt = Adw.EntryRow(title=_("Text to type"), tooltip_text=_("This text is typed when you press the button"))
        self.txt.set_text(vd.get("text", "").replace("\n", "\\n") if t == "text" else "")
        self.g_text.add(self.txt)
        page.add(self.g_text)

        # kort / långt tryck
        self.g_taphold = Adw.PreferencesGroup(description=_("A quick press does one thing, holding the button does another."))
        r = Adw.ActionRow(title=_("Tap"), tooltip_text=_("What happens on a quick press"))
        self.tap = KeyPicker(self, vd.get("tap", "self") if t == "taphold" else "self", allow_self=True)
        r.add_suffix(self.tap)
        self.g_taphold.add(r)
        r = Adw.ActionRow(title=_("Hold"), tooltip_text=_("What happens when you hold the button"))
        self.hold = KeyPicker(self, vd.get("hold") if t == "taphold" else None)
        r.add_suffix(self.hold)
        self.g_taphold.add(r)
        self.hold_ms = Adw.SpinRow.new_with_range(100, 1500, 50)
        self.hold_ms.set_title(_("Hold longer than (ms)"))
        self.hold_ms.set_tooltip_text(_("How long you hold before it counts as a hold. 1000 ms = 1 second."))
        self.hold_ms.set_value(int(vd.get("ms", 300)) if t == "taphold" else 300)
        self.g_taphold.add(self.hold_ms)
        page.add(self.g_taphold)

        # håll nere
        self.g_toggle = Adw.PreferencesGroup(description=_("Press once and the key stays held down (great for auto-walk). ") +
                                                         _("Press again to let go."))
        r = Adw.ActionRow(title=_("Holds down"), tooltip_text=_("This key stays pressed until you press the button again"))
        self.tog = KeyPicker(self, vd.get("key") if t == "toggle" else None, allow_clicks=False)
        r.add_suffix(self.tog)
        self.g_toggle.add(r)
        page.add(self.g_toggle)

        # nästa profil
        self.g_next = Adw.PreferencesGroup(description=_("Switches between the profiles that share the program you are in. ") +
                                                       _("Make several profiles for the same program to use it."))
        page.add(self.g_next)

        # stäng av
        self.g_disable = Adw.PreferencesGroup(description=_("The button does nothing in this profile's programs."))
        page.add(self.g_disable)

        # tangent
        self.g_key = Adw.PreferencesGroup(description=_("Click the button, then press the key or combination."))
        r = Adw.ActionRow(title=_("Sends"))
        self.key_btn = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text=_("Click, then press the key or shortcut to send"))
        self.key_btn.connect("clicked", lambda *_: self.start_capture("key"))
        r.add_suffix(self.key_btn)
        self.g_key.add(r)
        page.add(self.g_key)

        # makro
        self.g_macro = Adw.PreferencesGroup(title=_("Keys in order"),
                                            description=_("Click Record and press the keys one after another. ") +
                                                        _("Esc or Stop ends the recording."))
        self.steps_row = Adw.ActionRow(title="", subtitle_lines=3)
        self.steps_row.set_title_lines(4)
        self.rec_btn = Gtk.Button(label=_("Record"), valign=Gtk.Align.CENTER,
                                  tooltip_text=_("Start recording, then press the keys in order"))
        self.rec_btn.connect("clicked", self.toggle_record)
        undo = Gtk.Button(icon_name="edit-undo-symbolic", tooltip_text=_("Remove last key"), valign=Gtk.Align.CENTER)
        undo.add_css_class("flat")
        undo.connect("clicked", lambda *_: (self.steps.pop() if self.steps else None,
                                            self.delays.pop() if len(self.delays) > len(self.steps) - 1 and self.delays else None,
                                            self.update_labels()))
        clear = Gtk.Button(icon_name="edit-clear-all-symbolic", tooltip_text=_("Clear"), valign=Gtk.Align.CENTER)
        clear.add_css_class("flat")
        clear.connect("clicked", lambda *_: (self.steps.clear(), self.delays.clear(), self.update_labels()))
        self.steps_row.add_suffix(self.rec_btn)
        self.steps_row.add_suffix(undo)
        self.steps_row.add_suffix(clear)
        self.g_macro.add(self.steps_row)
        self.timed = Adw.SwitchRow(title=_("Record my pauses"), subtitle=_("Keep the pauses exactly as you press the keys"),
                                   active=bool(self.delays))
        self.timed.connect("notify::active", lambda *_: self.delay.set_visible(not self.timed.get_active()))
        self.g_macro.add(self.timed)
        self.delay = Adw.SpinRow.new_with_range(0, 2000, 10)
        self.delay.set_title(_("Pause between keys (ms)"))
        self.delay.set_tooltip_text(_("Wait time between the keys. 1000 ms = 1 second."))
        self.delay.set_value(int(vd.get("delay", 50)) if t == "macro" else int(SETTINGS.get("macro_delay", 50)))
        self.delay.set_visible(not self.delays)
        self.g_macro.add(self.delay)
        page.add(self.g_macro)

        # turbo
        self.g_turbo = Adw.PreferencesGroup(description=_("While you hold the mouse button, the key is pressed again and ") +
                                                        _("again – like a turbo button. It stops when you let go."))
        r = Adw.ActionRow(title=_("Repeats"))
        self.tkey_btn = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text=_("Click, then press the key to repeat"))
        self.tkey_btn.connect("clicked", lambda *_: self.start_capture("turbo"))
        r.add_suffix(self.tkey_btn)
        self.g_turbo.add(r)
        self.rate = Adw.SpinRow.new_with_range(1, 30, 1)
        self.rate.set_title(_("Presses per second"))
        self.rate.set_tooltip_text(_("How fast the key repeats while you hold the button"))
        self.rate.set_value(int(vd.get("rate", 10)) if t == "turbo" else int(SETTINGS.get("turbo_rate", 10)))
        self.g_turbo.add(self.rate)
        page.add(self.g_turbo)

        # skript
        self.g_script = Adw.PreferencesGroup(description=_("Runs a command or a script file when you press the button ") +
                                                         _("(with bash, as you)."))
        self.cmd = Adw.EntryRow(title=_("Command"), tooltip_text=_("A command or script that runs when you press the button"))
        self.cmd.set_text(vd.get("command", "") if t == "script" else "")
        pick = Gtk.Button(icon_name="document-open-symbolic", tooltip_text=_("Choose a script file"), valign=Gtk.Align.CENTER)
        pick.add_css_class("flat")
        pick.connect("clicked", self.pick_file)
        self.cmd.add_suffix(pick)
        self.g_script.add(self.cmd)
        page.add(self.g_script)

        tv.set_content(page)
        self.set_child(tv)
        kc = Gtk.EventControllerKey()
        kc.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        kc.connect("key-pressed", self.on_key)
        self.add_controller(kc)
        self.update_labels()
        self.show_kind()

    def kind(self):
        return self.types[self.combo.get_selected()][0]

    def show_kind(self):
        k = self.kind()
        self.stop_capture()
        for name, grp in (("key", self.g_key), ("macro", self.g_macro), ("turbo", self.g_turbo), ("script", self.g_script),
                          ("action", self.g_action), ("click", self.g_click), ("text", self.g_text),
                          ("disable", self.g_disable), ("taphold", self.g_taphold), ("toggle", self.g_toggle),
                          ("nextprofile", self.g_next)):
            grp.set_visible(k == name)

    def update_labels(self):
        for kp in (self.tap, self.hold, self.tog):
            kp.refresh()
        self.key_btn.set_label(_("Press a key…") if self.capture == "key" else (pretty(self.key) if self.key else _("Choose key")))
        self.tkey_btn.set_label(_("Press a key…") if self.capture == "turbo" else (pretty(self.tkey) if self.tkey else _("Choose key")))
        txt = " → ".join(pretty(x) for x in self.steps)
        self.steps_row.set_title(txt or (_("Press keys…") if self.capture == "macro" else _("No keys yet")))
        self.rec_btn.set_label(_("Stop") if self.capture == "macro" else _("Record"))
        if self.capture == "macro":
            self.rec_btn.add_css_class("destructive-action")
        else:
            self.rec_btn.remove_css_class("destructive-action")

    def start_capture(self, what):
        self.capture = what
        self.update_labels()

    def stop_capture(self):
        self.capture = None
        self.update_labels()

    def toggle_record(self, *_p):
        if self.capture == "macro":
            self.stop_capture()
        else:
            self.last_t = None
            self.start_capture("macro")

    def on_key(self, ctrl, keyval, keycode, state):
        if not self.capture:
            return False
        combo, name = key_from_event(keycode, state)
        if name == "KEY_ESC" and not state & MODMASK:
            self.stop_capture()
            return True
        if not combo:
            return True
        if isinstance(self.capture, KeyPicker):
            kp = self.capture
            self.capture = None
            kp.set_value(combo)
            self.update_labels()
        elif self.capture == "key":
            self.key = combo
            self.stop_capture()
        elif self.capture == "turbo":
            self.tkey = combo
            self.stop_capture()
        elif self.capture == "macro":
            now = time.monotonic()
            if self.steps and self.last_t is not None:
                self.delays = self.delays[:len(self.steps) - 1] + [int((now - self.last_t) * 1000)]
            self.last_t = now
            self.steps.append(combo)
            self.update_labels()
        return True

    def pick_file(self, *_p):
        fd = Gtk.FileDialog(title=_("Choose a script"))

        def done(d, res):
            try:
                f = d.open_finish(res)
            except GLib.Error:
                return
            path = f.get_path()
            if path:
                self.cmd.set_text(GLib.shell_quote(path))
        fd.open(self.get_root(), None, done)

    def do_save(self, *_p):
        k = self.kind()
        if k == "key":
            v = self.key
        elif k == "macro":
            v = {"type": "macro", "steps": list(self.steps), "delay": int(self.delay.get_value())} if self.steps else None
            if v and self.timed.get_active() and len(self.delays) == len(self.steps) - 1:
                v["delays"] = list(self.delays)
        elif k == "taphold":
            if not self.hold.value:
                self.hold.btn.add_css_class("error")
                return
            v = {"type": "taphold", "tap": self.tap.value, "hold": self.hold.value, "ms": int(self.hold_ms.get_value())}
        elif k == "toggle":
            tv_ = self.tog.value
            combo = ACTION[tv_["id"]][2] if isinstance(tv_, dict) and tv_.get("id") in ACTION else tv_
            v = {"type": "toggle", "key": combo} if isinstance(combo, str) and combo else None
        elif k == "nextprofile":
            v = {"type": "nextprofile"}
        elif k == "turbo":
            v = {"type": "turbo", "key": self.tkey, "rate": int(self.rate.get_value())} if self.tkey else None
        elif k == "action":
            v = {"type": "action", "id": ACTIONS[self.act.get_selected()][0]}
        elif k == "click":
            v = {"type": "click", "click": CLICKS[self.clk.get_selected()][0]}
        elif k == "disable":
            v = {"type": "disable"}
        elif k == "text":
            raw = self.txt.get_text().replace("\\n", "\n")
            keys, bad = text_keys(raw)
            if bad:
                self.txt.add_css_class("error")
                self.txt.set_title(_("Not supported: ") + " ".join(sorted(bad)))
                return
            v = {"type": "text", "text": raw} if keys else None
        else:
            c = self.cmd.get_text().strip()
            v = {"type": "script", "command": c} if c else None
        self.on_save(v)
        self.close()


class Win(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Hypermouse")
        self.set_default_size(720, 780)
        self.profiles = load()
        set_language(SETTINGS.get("language"))
        apply_theme()
        self.cur = 0
        self.layer = "binds"
        self.buttons, self.rows, self.resets, self.timers = {}, {}, {}, {}
        self.app_rows = []
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        tv.add_top_bar(hb)
        self.reset_all = Gtk.Button(label=_("Reset all"), tooltip_text=_("Set every button in this profile back to default"))
        self.reset_all.add_css_class("destructive-action")
        self.reset_all.connect("clicked", self.on_reset_all)
        hb.pack_start(self.reset_all)
        menu = Gio.Menu()
        menu.append(_("Export this profile…"), "win.export-one")
        menu.append(_("Export all profiles…"), "win.export-all")
        menu.append(_("Import profiles…"), "win.import")
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text=_("Save / load profiles")))
        # batteri: namn, procent och om musen är inkopplad (döljs om ingen mus rapporterar batteri)
        self.batt = Gtk.Box(spacing=14, visible=False)
        self.update_battery()
        GLib.timeout_add_seconds(20, self.update_battery)   # battery changes slowly
        self.connect("notify::is-active", lambda w, _p: w.is_active() and self.update_battery())
        for name, fn in (("export-one", lambda *_: self.export(False)), ("export-all", lambda *_: self.export(True)),
                         ("import", lambda *_: self.do_import())):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", fn)
            self.add_action(a)
        self.toast = Adw.ToastOverlay()
        stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        page = Adw.PreferencesPage()        # Buttons
        page_prog = Adw.PreferencesPage()   # Programs
        page_set = Adw.PreferencesPage()    # Settings
        page_rgb = Adw.PreferencesPage()    # Lighting
        hb.set_title_widget(self.batt)     # mitten: batteri i stället för sidans namn (flikarna visar var man är)
        # flikar till vänster
        side = Gtk.ListBox(css_classes=["navigation-sidebar"])
        tabs = [("buttons", _("Buttons"), "input-mouse-symbolic", page),
                ("programs", _("Programs"), "view-app-grid-symbolic", page_prog),
                ("lighting", _("Lighting (RGB)"), "preferences-color-symbolic", page_rgb),
                ("settings", _("Settings"), "emblem-system-symbolic", page_set)]
        for name, label, icon, pg in tabs:
            stack.add_named(pg, name)
            box = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6, margin_start=6)
            box.append(Gtk.Image(icon_name=icon))
            box.append(Gtk.Label(label=label, xalign=0))
            side.append(Gtk.ListBoxRow(child=box))

        def on_tab(lb, row):
            if row is None:
                return
            name, label = tabs[row.get_index()][:2]
            stack.set_visible_child_name(name)
            self.reset_all.set_visible(name == "buttons")
        side.connect("row-selected", on_tab)
        side.select_row(side.get_row_at_index(0))

        # --- profilrad (alltid synlig, ovanför flikarna) ---
        pbar = Gtk.Box(spacing=6, margin_start=12, margin_end=12, margin_top=6, margin_bottom=6)
        pbar.append(Gtk.Label(label=_("Profile"), css_classes=["dim-label"]))
        self.model = Gtk.StringList()
        self.combo = Gtk.DropDown(model=self.model, hexpand=True, tooltip_text=_("Choose which profile to edit"))
        self.combo.connect("notify::selected", self.on_profile_selected)
        pbar.append(self.combo)
        for icon, tip, fn in (("list-add-symbolic", _("New profile"), self.on_new_profile),
                              ("document-edit-symbolic", _("Rename profile"), self.on_rename_profile),
                              ("user-trash-symbolic", _("Delete profile"), self.on_delete_profile)):
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.add_css_class("flat")
            b.connect("clicked", fn)
            pbar.append(b)
            if icon == "user-trash-symbolic":
                self.del_btn = b
        tv.add_top_bar(pbar)
        problem = input_problem()
        if problem:
            text, fix = problem
            pb = Adw.Banner(title=text, revealed=True)
            if fix == "input":
                pb.set_button_label(_("Allow"))
                pb.set_tooltip_text(_("Lets Hypermouse read the side keypad of MMO mice (adds you to the input group). "
                                      "Asks for your password."))
            elif fix == "gnome-ext":
                pb.set_button_label(_("Install"))
                pb.set_tooltip_text(_("Installs the xremap GNOME extension from extensions.gnome.org."))
            if fix:
                pb.connect("button-clicked", self.on_fix_problem, fix)
            tv.add_top_bar(pb)
        self.upd_banner = Adw.Banner(revealed=False)
        self.upd_banner.connect("button-clicked", self.on_update)
        tv.add_top_bar(self.upd_banner)
        threading.Thread(target=lambda: GLib.idle_add(self.show_update, hm.newer_version()), daemon=True).start()

        self.hs_row = Adw.ActionRow(title=_("Hypershift button"),
                                    subtitle=_("Hold it to give every other button a second binding"))
        self.hs_btn = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text=_("Click, then press the mouse button to use as Hypershift"))
        self.hs_btn.connect("clicked", self.on_pick_shift)
        self.hs_row.add_suffix(self.hs_btn)

        # --- program ---
        self.agrp = Adw.PreferencesGroup(title=_("Applies to"))
        add = Gtk.Button(icon_name="list-add-symbolic", tooltip_text=_("Add program"), valign=Gtk.Align.CENTER)
        add.add_css_class("flat")
        add.connect("clicked", self.on_add_app)
        self.agrp.set_header_suffix(add)
        self.agrp.set_description(_("This profile's bindings only work in these programs. ") +
                                  _("Everywhere else the buttons work as usual."))
        egrp = Adw.PreferencesGroup()
        self.on_row = Adw.SwitchRow(title=_("Profile on"),
                                    subtitle=_("Turn it off to keep the profile without using it"))
        self.on_row.connect("notify::active", self.on_profile_on)
        egrp.add(self.on_row)
        self.every_row = Adw.SwitchRow(title=_("All programs"),
                                       subtitle=_("Use this profile everywhere (program profiles still win in their programs)"))
        self.every_row.connect("notify::active", self.on_everywhere)
        egrp.add(self.every_row)
        page_prog.add(egrp)
        page_prog.add(self.agrp)
        self.add_app_btn = add
        hgrp = Adw.PreferencesGroup(title=_("Hypershift"))
        hgrp.add(self.hs_row)
        page_prog.add(hgrp)
        self.adv_widgets = [hgrp, self.on_row]
        # DPI per profil
        self.dpi_devs = dpi_devices()
        self.dpi_grp = Adw.PreferencesGroup(title=_("Mouse speed (DPI)"))
        mx = max([d[3] for d in self.dpi_devs] or [20000])
        self.dpi_row = Adw.SpinRow.new_with_range(0, mx, 50)
        self.dpi_row.set_title(_("DPI in this profile"))
        self.dpi_row.set_subtitle(_("0 = don't change. Goes back to normal when you leave the program."))
        self.dpi_row.connect("notify::value", self.on_dpi_changed)
        self.dpi_grp.add(self.dpi_row)
        page_prog.add(self.dpi_grp)
        self.dpi_grp.set_visible(False)
        # RGB per profil (av som standard – slås på i Inställningar)
        self.rgb_devs = rgb_devices()
        self.rgb_grp = Adw.PreferencesGroup()
        self.rgb_row = Adw.SwitchRow(title=_("Own colour in this profile"), tooltip_text=_("Give this program its own light"),
                                     subtitle=_("Your normal lighting comes back when you leave the program."))
        self.rgb_row.connect("notify::active", self.on_rgb_changed)
        self.rgb_grp.add(self.rgb_row)
        self.rgb_ed = LightingRows(lambda _v: self.on_rgb_changed())
        self.rgb_ed.add_to(self.rgb_grp)
        self.rgb_grp.set_visible(False)

        # --- möss ---
        self.mgrp = Adw.PreferencesGroup(title=_("Mice"),
                                         description=_("Bindings only apply to the mice switched on here. ") +
                                                     _("Move a mouse to make it show up."))
        valda = chosen_mice()
        self.connected = set(mice())
        self.mouse_rows = valda
        self.mouse_widgets = {}
        for n in sorted(valda | (seen_mice() & self.connected), key=str.lower):
            self.add_mouse_row(n)
        mice_grp = self.mgrp
        self.stop_motion = threading.Event()
        threading.Thread(target=watch_motion, args=(self.on_mouse_seen, self.stop_motion), daemon=True).start()
        self.connect("close-request", lambda *_: self.stop_motion.set() or False)

        # --- välkomst (första gången) ---
        self.welcome = Adw.PreferencesGroup(title=_("Welcome to Hypermouse"))
        wbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=4)
        for i, t in enumerate((_("Press every button on your mouse once, and scroll – each one lights up and gets its own row."),
                               _("Click a button's binding to give it a new job: a key, a shortcut, a macro, turbo and more."),
                               _("Want different buttons per game? Make a profile and add the game under Programs.")), 1):
            wbox.append(Gtk.Label(label=f"{i}.  {t}", xalign=0, wrap=True))
        wfoot = Gtk.Box(spacing=12, margin_top=6)
        self.welcome_count = Gtk.Label(xalign=0, hexpand=True, css_classes=["dim-label"])
        wfoot.append(self.welcome_count)
        got = Gtk.Button(label=_("Got it"), css_classes=["suggested-action", "pill"],
                         tooltip_text=_("Hides this guide. Your buttons stay as they are."))
        got.connect("clicked", self.on_welcome_done)
        wfoot.append(got)
        wbox.append(wfoot)
        self.welcome.add(wbox)
        # new users only: someone who already has bindings knows the app
        self.welcome.set_visible(not SETTINGS.get("welcomed") and
                                 not any(v for pr in self.profiles for v in (pr.get("binds") or {}).values()))
        page.add(self.welcome)

        # --- lager (normalt / hypershift) ---
        self.layer_grp = Adw.PreferencesGroup(title=_("Layer"))
        lbox = Gtk.Box(css_classes=["linked"], homogeneous=True, margin_top=2)
        self.t_norm = Gtk.ToggleButton(label=_("Normal"), active=True,
                                       tooltip_text=_("What the buttons do normally"))
        self.t_shift = Gtk.ToggleButton(label=_("Hypershift"), group=self.t_norm,
                                        tooltip_text=_("What the buttons do while you hold the Hypershift button"))
        self.t_norm.connect("toggled", lambda b: b.get_active() and self.set_layer("binds"))
        self.t_shift.connect("toggled", lambda b: b.get_active() and self.set_layer("binds_shift"))
        lbox.append(self.t_norm)
        lbox.append(self.t_shift)
        self.layer_grp.add(lbox)
        page.add(self.layer_grp)

        # --- knappar ---
        grp = Adw.PreferencesGroup(
            title=_("Side buttons 1–12 (MMO mice)"),
            description=_("Press a mouse button and its row lights up. Click a binding to choose a key, ") +
                        _("a macro, turbo or a script. ↺ = default."))
        for i, src in enumerate(SOURCES, 1):
            grp.add(self.make_row(src, _("Button {}").format(i)))
        page.add(grp)
        self.side_grp = grp
        grp2 = Adw.PreferencesGroup(title=_("Wheel and other buttons"),
                                    description=_("Binding scroll up/down replaces normal scrolling in that program."))
        for src, label in EXTRA:
            grp2.add(self.make_row(src, _(label)))
        page.add(grp2)
        self.extra_grp = grp2
        self.other_grp = Adw.PreferencesGroup(title=_("Other buttons on your mouse"),
                                              description=_("Buttons your mouse sends as keys (common on budget mice). Press one and it shows up here."))
        page.add(self.other_grp)
        bound_other = {k for pr in self.profiles for lay in ("binds", "binds_shift") for k in (pr.get(lay) or {}) if k not in ALL}
        for k in sorted((seen_buttons() | bound_other) - set(ALL)):
            self.other_grp.add(self.make_row(k, other_label(k)))
        self.no_btn = Adw.PreferencesGroup(description=_("Press a button on your mouse (or scroll) and it shows up here."))
        page.add(self.no_btn)

        # --- xremap ---
        # utseende
        ag = Adw.PreferencesGroup(title=_("Appearance"))
        themes = [("system", _("Follow system")), ("light", _("Light")), ("dark", _("Dark"))]
        trow = Adw.ComboRow(title=_("Theme"), model=Gtk.StringList.new([t[1] for t in themes]),
                            tooltip_text=_("Light or dark look"))
        trow.set_selected(next((i for i, t in enumerate(themes) if t[0] == SETTINGS.get("theme")), 0))

        def on_theme(r, _p):
            SETTINGS["theme"] = themes[r.get_selected()][0]
            apply_theme()
            self.persist(None)
        trow.connect("notify::selected", on_theme)
        ag.add(trow)
        langs = [("system", _("Follow system"))] + available()
        lrow = Adw.ComboRow(title=_("Language"), subtitle=_("Takes effect next time you open Hypermouse"),
                            model=Gtk.StringList.new([l[1] for l in langs]))
        lrow.set_selected(next((i for i, l in enumerate(langs) if l[0] == SETTINGS.get("language")), 0))

        def on_lang(r, _p):
            SETTINGS["language"] = langs[r.get_selected()][0]
            self.persist(None)
            systemctl("restart", TRAY_SERVICE)
        lrow.connect("notify::selected", on_lang)
        ag.add(lrow)
        page_set.add(ag)

        sgrp = Adw.PreferencesGroup(title=_("General"))
        nrow = Adw.SwitchRow(title=_("Notice when a profile becomes active"), active=SETTINGS.get("notify", True),
                             tooltip_text=_("A short message when you open a program that has its own profile"))
        nrow.connect("notify::active", self.on_notify_toggled)
        sgrp.add(nrow)
        self.setting_switch(sgrp, "tray", _("Show in tray"), _("Icon in the top bar with quick on/off"))
        arow = Adw.SwitchRow(title=_("Start at login"), subtitle=_("Turn mouse bindings on automatically when you log in"),
                             active=autostart_on())
        arow.connect("notify::active", lambda r, _: subprocess.run(
            ["systemctl", "--user", "enable" if r.get_active() else "disable", SERVICE]))
        sgrp.add(arow)
        if stop_key_label():
            srow = Adw.ActionRow(title=_("Emergency stop shortcut"), subtitle=_("Turns all mouse bindings off and on"))
            self.stop_btn = Gtk.Button(label=stop_key_label(), valign=Gtk.Align.CENTER)
            self.stop_btn.connect("clicked", self.on_change_stop_key)
            srow.add_suffix(self.stop_btn)
        else:
            srow = Adw.ActionRow(title=_("Emergency stop shortcut"),
                                 subtitle=_("Add a keyboard shortcut in your desktop settings that runs: hypermouse --toggle"),
                                 subtitle_selectable=True)
        sgrp.add(srow)
        page_set.add(sgrp)

        # RGB – av som standard så att OpenRGB/Polychromatic får vara i fred
        rgbd = self.rgb_devs if hasattr(self, "rgb_devs") else rgb_devices()
        rgrp = Adw.PreferencesGroup(title=_("Lighting (RGB)"),
                                    description=_("Leave it off if another app (OpenRGB, Polychromatic…) controls your lighting.")
                                    if rgbd else _("No mouse with adjustable lighting found."))
        modes = [("off", _("Off"), _("Hypermouse leaves your lighting alone")),
                 ("all", _("Whole computer"), _("Same light everywhere")),
                 ("program", _("Per program"), _("Each program can have its own light"))]
        mrow = Adw.ComboRow(title=_("Lighting"), model=Gtk.StringList.new([m[1] for m in modes]),
                            sensitive=bool(rgbd) or rgb_mode(SETTINGS) != "off",
                            tooltip_text="\n".join(f"{m[1]}: {m[2]}" for m in modes))
        mrow.set_selected(next(i for i, m in enumerate(modes) if m[0] == rgb_mode(SETTINGS)))
        mrow.set_subtitle(modes[mrow.get_selected()][2])
        def on_all(v):
            SETTINGS["rgb_all"] = v
            self.persist(None)
        self.all_ed = LightingRows(on_all)
        self.all_ed.set_value(SETTINGS.get("rgb_all") or "#00aaff")

        def on_mode(r, _p):
            SETTINGS["rgb_mode"] = modes[r.get_selected()][0]
            r.set_subtitle(modes[r.get_selected()][2])
            SETTINGS.pop("rgb", None)
            self.persist(None)
            self.refresh()
        mrow.connect("notify::selected", on_mode)
        rgrp.add(mrow)
        self.all_ed.add_to(rgrp)
        page_rgb.add(rgrp)
        page_rgb.add(self.rgb_grp)

        page_set.add(mice_grp)

        # avancerat
        advg = Adw.PreferencesGroup(title=_("Advanced"))
        adv = Adw.SwitchRow(title=_("Advanced features"),
                            subtitle=_("Hypershift, tap/hold, macros, turbo, scripts, DPI and more"),
                            active=bool(SETTINGS.get("advanced")))
        adv.connect("notify::active", self.on_advanced)
        advg.add(adv)
        page_set.add(advg)

        # feedback / donera
        about = Adw.PreferencesGroup(title=_("Help make Hypermouse better"))
        links = [("mail-send-symbolic", _("Send feedback"), _("Tell us what's missing or what didn't work"), FEEDBACK_URL)]
        if DONATE_URL:
            links.append(("emote-love-symbolic", _("Donate"), _("Hypermouse is free – a small gift keeps it going"),
                          DONATE_URL))
        self.ver_row = Adw.ActionRow(title=_("Version {}").format(VERSION), subtitle=_("Up to date"))
        self.ver_row.add_prefix(Gtk.Image(icon_name="software-update-available-symbolic"))
        self.ver_btn = Gtk.Button(label=_("Check for updates"), valign=Gtk.Align.CENTER,
                                  tooltip_text=_("Asks GitHub right now if there is a newer Hypermouse"))
        self.ver_btn.connect("clicked", self.on_check_update)
        self.ver_row.add_suffix(self.ver_btn)
        about.add(self.ver_row)
        for icon, title, sub, url in links:
            row = Adw.ActionRow(title=title, subtitle=sub, activatable=True, tooltip_text=sub)
            row.add_prefix(Gtk.Image(icon_name=icon))
            row.add_suffix(Gtk.Image(icon_name="insert-link-symbolic"))
            row.connect("activated", lambda _r, u=url: Gtk.UriLauncher(uri=u).launch(self, None, None, None))
            about.add(row)
        if self.dpi_devs:
            ngrp = Adw.PreferencesGroup(title=_("Normal mouse speed"))
            nr = Adw.SpinRow.new_with_range(0, max(d[3] for d in self.dpi_devs), 50)
            nr.set_title(_("Normal DPI"))
            nr.set_subtitle(_("Used outside profiles with their own DPI. 0 = remember what the mouse had."))
            nr.set_value(int(SETTINGS.get("dpi_normal") or 0))
            nr.connect("notify::value", lambda r, _: (SETTINGS.__setitem__("dpi_normal", int(r.get_value())),
                                                       self.persist(None)))
            ngrp.add(nr)
            page_set.add(ngrp)
            self.adv_widgets.append(ngrp)
        dgrp = Adw.PreferencesGroup(title=_("Defaults for new bindings"))
        for key, title, lo, hi, step in (("turbo_rate", _("Turbo presses per second"), 1, 30, 1),
                                         ("macro_delay", _("Macro pause between keys (ms)"), 0, 2000, 10)):
            r = Adw.SpinRow.new_with_range(lo, hi, step)
            r.set_title(title)
            r.set_tooltip_text(_("Used as the starting value for new bindings"))
            r.set_value(int(SETTINGS.get(key)))
            r.connect("notify::value", lambda r, _, k=key: (SETTINGS.__setitem__(k, int(r.get_value())), self.persist(None)))
            dgrp.add(r)
        page_set.add(dgrp)
        self.adv_widgets.append(dgrp)

        bgrp = Adw.PreferencesGroup(title=_("Backups"))
        brow = self.setting_switch(bgrp, "backups", _("Automatic backups"),
                                   _("Keeps the last 10 versions of your profiles. Restore with Import in the ⋮ menu."))
        ob = Gtk.Button(icon_name="folder-open-symbolic", tooltip_text=_("Open backup folder"), valign=Gtk.Align.CENTER)
        ob.add_css_class("flat")
        ob.connect("clicked", lambda *_: (os.makedirs(BACKUPS, exist_ok=True),
                                          Gtk.FileLauncher.new(Gio.File.new_for_path(BACKUPS)).launch(self, None, None)))
        brow.add_suffix(ob)
        page_set.add(bgrp)
        self.adv_widgets.append(bgrp)

        sgrp = Adw.PreferencesGroup(title=_("Service"))
        self.status = Adw.ActionRow(title="xremap", tooltip_text=_("The background part that makes your mouse buttons work"))
        sw = Gtk.Switch(valign=Gtk.Align.CENTER, active=service_active())
        sw.connect("notify::active", self.on_switch)
        self.status.add_suffix(sw)
        self.status.set_subtitle(_("Running") if sw.get_active() else _("Stopped"))
        sgrp.add(self.status)
        page_set.add(sgrp)
        self.adv_widgets.append(sgrp)
        page_set.add(about)  # last on the page

        self.toast.set_child(stack)
        tv.set_content(self.toast)
        stv = Adw.ToolbarView()
        stv.add_top_bar(Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Hypermouse")))
        stv.set_content(side)
        split = Adw.NavigationSplitView(min_sidebar_width=170, max_sidebar_width=210,
                                        sidebar=Adw.NavigationPage(child=stv, title="Hypermouse"),
                                        content=Adw.NavigationPage(child=tv, title="Hypermouse"))
        self.set_content(split)

        self.fill_profiles()
        self.update_button_rows()
        self.listen = threading.Event()
        self.connect("notify::is-active", lambda w, _p: self.listen.set() if w.is_active() else self.listen.clear())
        if self.is_active():
            self.listen.set()
        threading.Thread(target=watch_output, args=(self.highlight, self.listen), daemon=True).start()

    # ---------- hjälp ----------
    @property
    def prof(self):
        return self.profiles[self.cur]

    @property
    def lb(self):
        """binds i det lager som visas (normalt eller hypershift)."""
        if self.layer == "binds_shift" and self.prof.get("shift_btn"):
            return self.prof.setdefault("binds_shift", {})
        return self.prof["binds"]

    def on_fix_problem(self, banner, fix):
        banner.set_button_label(None)

        def work():
            try:
                if fix == "input":
                    import getpass
                    ok = subprocess.run(["pkexec", "usermod", "-aG", "input", getpass.getuser()]).returncode == 0
                    msg = _("Done – log out and in again to use the side keypad.")
                else:
                    ok = hm.install_gnome_ext()
                    msg = _("Done – log out and in again so GNOME loads the extension.")
            except Exception:
                ok = False
            GLib.idle_add(banner.set_title, msg if ok else _("That didn't work. Try again later."))
        threading.Thread(target=work, daemon=True).start()

    # ---------- updates ----------
    def on_check_update(self, *_a):
        self.ver_btn.set_sensitive(False)
        self.ver_row.set_subtitle(_("Checking…"))

        def done(ver):
            self.ver_btn.set_sensitive(True)
            self.ver_row.set_subtitle(_("Hypermouse {} is available").format(ver) if ver else _("Up to date"))
            self.show_update(ver)  # the bar at the top gets the Update button
            return False
        threading.Thread(target=lambda: GLib.idle_add(done, hm.newer_version(force=True)), daemon=True).start()

    def show_update(self, ver):
        if ver and hasattr(self, "ver_row"):
            self.ver_row.set_subtitle(_("Hypermouse {} is available").format(ver))
        if ver:
            self.new_ver = ver
            if hm.can_update():
                self.upd_banner.set_title(_("Hypermouse {} is available").format(ver))
                self.upd_banner.set_button_label(_("Update"))
                self.upd_banner.set_tooltip_text(_("Downloads and installs the new version. Your profiles are kept."))
            else:
                self.upd_banner.set_title(_("Hypermouse {} is available – update it with your package manager").format(ver))
            self.upd_banner.set_revealed(True)
        return False

    def on_update(self, *_a):
        self.upd_banner.set_revealed(False)
        d = Adw.AlertDialog(heading=_("Updating Hypermouse…"))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        lbl = Gtk.Label(label=_("Downloading…"), css_classes=["dim-label"])
        bar = Gtk.ProgressBar()
        box.append(lbl)
        box.append(bar)
        d.set_extra_child(box)
        d.set_can_close(False)
        d.present(self)
        pulse = {"on": False}

        def tick():
            if pulse["on"]:
                bar.pulse()
            return pulse["on"]

        def fail():
            pulse["on"] = False
            d.set_heading(_("Update failed"))
            lbl.set_label(_("Nothing was changed. Try again later or use the one-line installer."))
            bar.set_visible(False)
            d.add_response("close", _("Close"))
            d.set_can_close(True)
            return False

        def work():
            import tarfile, tempfile, urllib.request
            tmp = tempfile.mkdtemp(prefix="hypermouse-update-")
            kind = hm.package_kind()
            try:
                if kind == "deb":
                    url = f"https://github.com/{hm.REPO}/releases/download/v{self.new_ver}/hypermouse_{self.new_ver}_amd64.deb"
                elif kind == "rpm":
                    url = f"https://github.com/{hm.REPO}/releases/download/v{self.new_ver}/hypermouse-{self.new_ver}-1.x86_64.rpm"
                else:
                    url = f"https://github.com/{hm.REPO}/archive/refs/tags/v{self.new_ver}.tar.gz"
                req = urllib.request.Request(url, headers={"User-Agent": "Hypermouse"})
                tgz = os.path.join(tmp, os.path.basename(url) if kind else "src.tar.gz")
                with urllib.request.urlopen(req, timeout=30) as r, open(tgz, "wb") as f:
                    total, got = int(r.headers.get("Content-Length") or 0), 0
                    while chunk := r.read(65536):
                        f.write(chunk)
                        got += len(chunk)
                        GLib.idle_add(bar.set_fraction, got / total) if total else GLib.idle_add(bar.pulse)
                if kind:
                    os.chmod(tmp, 0o755)  # apt reads the file as its own sandbox user
                    if kind == "deb":
                        cmd = ["pkexec", "apt-get", "install", "-y", tgz]
                    elif shutil.which("zypper"):
                        cmd = ["pkexec", "zypper", "--non-interactive", "install", "--allow-unsigned-rpm", tgz]
                    else:
                        cmd = ["pkexec", "dnf", "install", "-y", tgz]
                else:
                    with tarfile.open(tgz) as t:
                        try:
                            t.extractall(tmp, filter="data")
                        except TypeError:  # Python without extraction filters
                            t.extractall(tmp)
                    src = next(os.path.join(tmp, n) for n in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, n)))
                    cmd = ["pkexec", "make", "-C", src, "PREFIX=/usr/local", "UDEVDIR=/etc/udev/rules.d",
                           "UNITDIR=/etc/systemd/user", "install"]
                GLib.idle_add(lbl.set_label, _("Installing… (type your password)"))
                pulse["on"] = True
                GLib.idle_add(lambda: GLib.timeout_add(120, tick) and False)
                rc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
                if rc != 0:
                    GLib.idle_add(fail)
                    return
                systemctl("daemon-reload")
                if service_active():
                    systemctl("restart", SERVICE)
                systemctl("restart", TRAY_SERVICE)
                # start the new version and close this one
                subprocess.Popen(["sh", "-c", f"sleep 1; exec gtk-launch {APP_ID}"], start_new_session=True)
                GLib.idle_add(lambda: self.get_application().quit() and False)
            except Exception:
                GLib.idle_add(fail)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        threading.Thread(target=work, daemon=True).start()

    def persist(self, msg=_("Saved")):
        try:
            if save(self.profiles) and service_active():
                # turbo slogs på/av: xremap behöver startas om för att öppna/stänga sin styrkanal
                subprocess.run(["systemctl", "--user", "restart", SERVICE])
            if msg:
                self.toast.add_toast(Adw.Toast(title=msg, timeout=1))
        except Exception as e:
            self.toast.add_toast(Adw.Toast(title=_("Could not save: {}").format(e)))

    def fill_profiles(self, select=None):
        self._filling = True
        self.model.splice(0, self.model.get_n_items(), [p["name"] for p in self.profiles])
        self._filling = False
        self.cur = select if select is not None else min(self.cur, len(self.profiles) - 1)
        self.combo.set_selected(self.cur)
        self.refresh()

    def refresh(self):
        adv = bool(SETTINGS.get("advanced"))
        for w in self.adv_widgets:
            w.set_visible(adv)
        self._filling_every = True
        self.on_row.set_active(not self.prof.get("off"))
        self.dpi_row.set_value(int(self.prof.get("dpi") or 0))
        self.rgb_ed.set_value(self.prof.get("rgb") or "#00aaff")
        self.rgb_row.set_active(bool(self.prof.get("rgb")))
        self.rgb_ed.set_visible(bool(self.prof.get("rgb")))
        self._filling_every = False
        self.dpi_grp.set_visible(adv and bool(self.dpi_devs))
        self.rgb_grp.set_visible(rgb_mode(SETTINGS) == "program" and bool(self.rgb_devs))
        if hasattr(self, "all_ed"):
            self.all_ed.set_visible(rgb_mode(SETTINGS) == "all")
        for k in self.rows:
            if k == self.prof.get("shift_btn"):
                self.buttons[k].set_label(_("Hypershift key"))
                self.buttons[k].set_sensitive(False)
            else:
                self.buttons[k].set_label(pretty(self.lb.get(k)))
                self.buttons[k].set_sensitive(True)
        self.refresh_resets()
        self.refresh_apps()
        self.update_layer_ui()
        self.del_btn.set_sensitive(len(self.profiles) > 1)

    def update_button_rows(self):
        """Visa bara knappar som faktiskt har tryckts på (appen lär sig), plus sådana som redan har en bind."""
        have = seen_buttons()
        bound = {k for pr in self.profiles for lay in ("binds", "binds_shift")
                 for k, v in (pr.get(lay) or {}).items() if v}
        for k, row in self.rows.items():
            row.set_visible(k in have or k in bound)
        self.side_grp.set_visible(any(self.rows[k].get_visible() for k in SOURCES))
        self.extra_grp.set_visible(any(self.rows[k].get_visible() for k, _ in EXTRA))
        self.other_grp.set_visible(any(row.get_visible() for k, row in self.rows.items() if k not in ALL))
        self.no_btn.set_visible(not self.side_grp.get_visible() and not self.extra_grp.get_visible()
                                and not self.other_grp.get_visible()
                                and not (hasattr(self, "welcome") and self.welcome.get_visible()))
        if hasattr(self, "welcome_count"):
            n = sum(1 for row in self.rows.values() if row.get_visible())
            self.welcome_count.set_label(_("Found {} buttons so far").format(n) if n else
                                         _("No buttons found yet – press one!"))

    def on_welcome_done(self, *_a):
        SETTINGS["welcomed"] = True
        self.welcome.set_visible(False)
        self.persist(None)

    def refresh_resets(self):
        for k, rs in self.resets.items():
            rs.set_visible(bool(self.lb.get(k)) and k != self.prof.get("shift_btn"))
        self.reset_all.set_sensitive(bool(self.lb))

    def on_advanced(self, row, _p):
        SETTINGS["advanced"] = row.get_active()
        self.persist(None)
        self.refresh()

    def on_profile_on(self, row, _p):
        if getattr(self, "_filling_every", False):
            return
        if row.get_active():
            self.prof.pop("off", None)
        else:
            self.prof["off"] = True
        self.persist(_("Profile on") if row.get_active() else _("Profile off"))

    def update_battery(self):
        # only while the window is in front – costs nothing when you're gaming
        if self.get_mapped() and not self.is_active() and self.batt.get_visible():
            return True
        if getattr(self, "_batt_busy", False):
            return True
        self._batt_busy = True

        def work():
            b = batteries()
            self._batt_busy = False
            GLib.idle_add(self.show_battery, b)
        threading.Thread(target=work, daemon=True).start()
        return True

    def show_battery(self, b):
        key = [(n, min(100, max(0, round(p / 10) * 10)), pl) for n, p, pl in b]
        if key == getattr(self, "_batt_shown", None):
            return False            # same as on screen: no rebuild
        self._batt_shown = key
        while (c := self.batt.get_first_child()) is not None:
            self.batt.remove(c)
        self.batt.set_visible(bool(b))
        for name, pct, plugged in b:
            short = re.sub(r"\s*\((wireless|wired|receiver)\)", "", re.sub(r"^Razer\s+", "", name), flags=re.I)
            lvl = min(100, max(0, round(pct / 10) * 10))
            box = Gtk.Box(spacing=5, tooltip_text=name)
            state = ("-charged" if lvl == 100 else "-charging") if plugged else ""
            box.append(Gtk.Image.new_from_gicon(Gio.ThemedIcon.new_from_names(
                [f"battery-level-{lvl}{state}-symbolic", "battery-symbolic"])))
            box.append(Gtk.Label(label=short, css_classes=["caption-heading"]))
            box.append(Gtk.Label(label=f"{pct} %", css_classes=["numeric", "caption-heading"] +
                                 (["error"] if pct <= 15 and not plugged else [])))
            box.append(Gtk.Label(label=_("Plugged in") if plugged else _("Unplugged"), css_classes=["dim-label", "caption"]))
            self.batt.append(box)
        return False

    def on_rgb_changed(self, *_p):
        if getattr(self, "_filling_every", False):
            return
        on = self.rgb_row.get_active()
        self.rgb_ed.set_visible(on)
        if on:
            self.prof["rgb"] = self.rgb_ed.value()
        else:
            self.prof.pop("rgb", None)
        self.persist(None)

    def on_dpi_changed(self, row, _p):
        if getattr(self, "_filling_every", False):
            return
        v = int(row.get_value())
        if v:
            self.prof["dpi"] = v
        else:
            self.prof.pop("dpi", None)
        if getattr(self, "_dpi_timer", None):
            GLib.source_remove(self._dpi_timer)
        self._dpi_timer = GLib.timeout_add(600, lambda: (self.persist(None), setattr(self, "_dpi_timer", None)) and False)

    def on_everywhere(self, row, _p):
        if getattr(self, "_filling_every", False):
            return
        if row.get_active():
            self.prof["everywhere"] = True
        else:
            self.prof.pop("everywhere", None)
        self.refresh_apps()
        self.persist(_("Applies to all programs") if row.get_active() else _("Applies to chosen programs"))

    def refresh_apps(self):
        for r in self.app_rows:
            self.agrp.remove(r)
        self.app_rows = []
        every = bool(self.prof.get("everywhere"))
        self._filling_every = True
        self.every_row.set_active(every)
        self._filling_every = False
        self.agrp.set_visible(not every)
        apps = self.prof["apps"]
        if not apps:
            r = Adw.ActionRow(title=_("No programs yet"), subtitle=_("Add one with + – otherwise the profile is not used"))
            r.add_css_class("dim-label")
            self.agrp.add(r)
            self.app_rows.append(r)
        for namn, klasser in group_apps(apps):
            r = Adw.ActionRow(title=namn, tooltip_text=", ".join(klasser))
            b = Gtk.Button(icon_name="list-remove-symbolic", tooltip_text=_("Remove program"), valign=Gtk.Align.CENTER)
            b.add_css_class("flat")
            b.connect("clicked", lambda _b, k=tuple(klasser): self.remove_app(k))
            r.add_suffix(b)
            self.agrp.add(r)
            self.app_rows.append(r)

    def make_row(self, src, title):
        row = Adw.ActionRow(title=title, css_classes=["hm-row"])
        btn = Gtk.Button(label=_("Default"), valign=Gtk.Align.CENTER, tooltip_text=_("Click to choose what this button does"))
        btn.connect("clicked", self.on_click, src)
        rs = Gtk.Button(icon_name="edit-undo-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Back to default"))
        rs.add_css_class("flat")
        rs.connect("clicked", lambda *_: self.set_bind(src, None))
        row.add_suffix(btn)
        row.add_suffix(rs)
        self.buttons[src], self.rows[src], self.resets[src] = btn, row, rs
        return row

    # ---------- profiler ----------
    def on_profile_selected(self, combo, _p):
        if getattr(self, "_filling", False):
            return
        i = combo.get_selected()
        if 0 <= i < len(self.profiles) and i != self.cur:
            self.cur = i
            self.refresh()

    def ask_text(self, heading, body, initial, ok_label, callback, presets=False):
        d = Adw.AlertDialog(heading=heading, body=body)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        entry = Gtk.Entry(text=initial, activates_default=True)
        box.append(entry)
        d.set_extra_child(box)
        d.add_response("cancel", _("Cancel"))
        d.add_response("ok", ok_label)
        d.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("ok")

        def done(dlg, res):
            if dlg.choose_finish(res) == "ok":
                t = entry.get_text().strip()
                if t:
                    callback(t, None)
        d.choose(self, None, done)
        entry.grab_focus()

    def on_new_profile(self, *_p):
        def create(name, apps):
            if any(p["name"].lower() == name.lower() for p in self.profiles):
                self.toast.add_toast(Adw.Toast(title=_("A profile with that name already exists")))
                return
            self.profiles.append({"name": name, "apps": list(apps or []), "binds": {}})
            self.fill_profiles(len(self.profiles) - 1)
            self.persist(_("Profile created – choose its programs under Programs"))
        self.ask_text(_("New profile"), _("What is the game or program called?"), "", _("Create"), create)

    def on_rename_profile(self, *_p):
        def rename(name, _apps):
            if any(p is not self.prof and p["name"].lower() == name.lower() for p in self.profiles):
                self.toast.add_toast(Adw.Toast(title=_("A profile with that name already exists")))
                return
            self.prof["name"] = name
            self.fill_profiles(self.cur)
            self.persist(_("Renamed"))
        self.ask_text(_("Rename"), _("New name for the profile:"), self.prof["name"], _("Rename"), rename)

    def on_delete_profile(self, *_p):
        if len(self.profiles) <= 1:
            return
        d = Adw.AlertDialog(heading=_("Delete profile {}?").format(self.prof['name']),
                            body=_("Its bindings are removed. The buttons work as usual in those programs."))
        d.add_response("cancel", _("Cancel"))
        d.add_response("ok", _("Delete"))
        d.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(dlg, res):
            if dlg.choose_finish(res) == "ok":
                del self.profiles[self.cur]
                self.fill_profiles(max(0, self.cur - 1))
                self.persist(_("Profile deleted"))
        d.choose(self, None, done)

    # ---------- program ----------
    def remove_app(self, klasser):
        self.prof["apps"] = [a for a in self.prof["apps"] if a not in klasser]
        self.refresh_apps()
        self.persist(_("Program removed"))

    def add_apps(self, names):
        added = [n for n in names if n and n not in self.prof["apps"]]
        if not added:
            return
        self.prof["apps"].extend(added)
        self.refresh_apps()
        self.persist(_("Program added"))

    def on_add_app(self, *_p):
        d = Adw.AlertDialog(heading=_("Add program"),
                            body=_("Pick from what is open right now. Start the game first if it is not listed.")
                            if can_list_windows() else
                            _("Type the program's window class (your desktop does not let Hypermouse list windows")
                            + (_(" – install kdotool on KDE") if desktop() == "kde" else "") + ").")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        wins = group_apps([w for w in open_windows() if w not in self.prof["apps"]])
        checks = []
        for namn, w in wins:
            r = Adw.ActionRow(title=namn, tooltip_text=_("Tick the programs this profile is for"))
            c = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            r.add_prefix(c)
            r.set_activatable_widget(c)
            lb.append(r)
            checks.append((w, c))
        if not wins:
            lb.append(Adw.ActionRow(title=_("No open windows found")))
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=320)
        sc.set_child(lb)
        box.append(sc)
        entry = Gtk.Entry(placeholder_text=_("Missing? Type the window name here"))
        box.append(entry)
        d.set_extra_child(box)
        d.add_response("cancel", _("Cancel"))
        if can_list_windows():
            d.add_response("pick", _("Pick window…"))
        d.add_response("ok", _("Add"))
        d.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def done(dlg, res):
            r = dlg.choose_finish(res)
            if r == "pick":
                self.pick_window()
                return
            if r != "ok":
                return
            names = [k for w, c in checks if c.get_active() for k in w]
            t = entry.get_text().strip()
            if t:
                names.append(t)
            self.add_apps(names)
        d.choose(self, None, done)

    def pick_window(self):
        prof = self.prof
        self.toast.add_toast(Adw.Toast(title=_("Click on the program's window now…"), timeout=3))

        def grab():
            cls = active_window()
            if not cls or cls in HIDE:
                self.toast.add_toast(Adw.Toast(title=_("No window picked – switch to the program within 3 seconds")))
                return False
            if cls not in prof["apps"]:
                prof["apps"].append(cls)
            self.refresh_apps()
            self.persist(_("Added: {}").format(app_name(cls)))
            self.present()
            return False
        GLib.timeout_add(3000, grab)

    # ---------- binds ----------
    def set_bind(self, src, value):
        if value:
            self.lb[src] = value
        else:
            self.lb.pop(src, None)
        self.buttons[src].set_label(pretty(value))
        self.refresh_resets()
        self.persist(_("Saved") if value else _("Back to default"))

    def on_reset_all(self, *_p):
        d = Adw.AlertDialog(heading=(_("Reset all bindings in {} (hypershift layer)?") if self.layer == "binds_shift" else _("Reset all bindings in {}?")).format(self.prof['name']),
                            body=_("Every button works as usual in this profile's programs again."))
        d.add_response("cancel", _("Cancel"))
        d.add_response("ok", _("Reset all"))
        d.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(dlg, res):
            if dlg.choose_finish(res) != "ok":
                return
            self.lb.clear()
            self.refresh()
            self.persist(_("All back to default"))
        d.choose(self, None, done)

    def highlight(self, src):
        if not isinstance(src, str) or not src:
            return False
        if src not in self.rows:
            # a key the mouse sends (budget mice) – but not the app's own output or plain clicks/modifiers
            if src in hm.NOT_BUTTONS or src in hm.output_keys(self.profiles):
                return False
            self.other_grp.add(self.make_row(src, other_label(src)))
            self.refresh()
            self.rows[src].set_visible(False)   # -> remembered and announced below
        row = self.rows[src]
        if not row.get_visible():
            try:
                remember_button(src)
            except Exception:
                pass
            self.update_button_rows()
            self.toast.add_toast(Adw.Toast(title=_("New button: {}").format(row.get_title()), timeout=2))
        row.add_css_class("hm-hit")
        if src in self.timers:
            GLib.source_remove(self.timers[src])

        def off():
            row.remove_css_class("hm-hit")
            self.timers.pop(src, None)
            return False
        self.timers[src] = GLib.timeout_add(350, off)   # held this long, then the CSS fade takes over
        return False

    # ---------- hypershift ----------
    def update_layer_ui(self):
        hs = self.prof.get("shift_btn")
        self.hs_btn.set_label(self.rows[hs].get_title() if hs in self.rows else _("Off"))
        self.layer_grp.set_visible(bool(hs) and bool(SETTINGS.get("advanced")))
        if hs:
            self.t_shift.set_label(_("Hypershift (hold {})").format(self.rows[hs].get_title()))
        if not hs and self.layer != "binds":
            self.layer = "binds"
            self.t_norm.set_active(True)

    def set_layer(self, layer):
        if layer != self.layer:
            self.layer = layer
            self.refresh()

    def on_pick_shift(self, *_p):
        d = Adw.AlertDialog(heading=_("Hypershift button"),
                            body=_("While you hold this button, the other buttons use their hypershift bindings. ") +
                                 _("The button itself stops doing anything else in this profile."))
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        cur = self.prof.get("shift_btn")
        first = Gtk.CheckButton()
        opts = [(None, _("Off"), first)]
        for k in self.rows:
            if k.startswith("X") or not self.rows[k].get_visible():
                continue
            opts.append((k, self.rows[k].get_title(), Gtk.CheckButton(group=first)))
        for k, title, c in opts:
            r = Adw.ActionRow(title=title)
            r.add_prefix(c)
            r.set_activatable_widget(c)
            c.set_active(k == cur)
            lb.append(r)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=360)
        sc.set_child(lb)
        d.set_extra_child(sc)
        d.add_response("cancel", _("Cancel"))
        d.add_response("ok", _("Use"))
        d.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def done(dlg, res):
            if dlg.choose_finish(res) != "ok":
                return
            new = next((k for k, _t, c in opts if c.get_active()), None)
            if new == cur:
                return
            if new:
                self.prof["shift_btn"] = new
                self.prof.setdefault("binds_shift", {})
            else:
                self.prof.pop("shift_btn", None)
            self.update_layer_ui()
            self.refresh()
            self.persist(_("Hypershift: {}").format(self.rows[new].get_title() if new else _("off")))
        d.choose(self, None, done)

    # ---------- spara / ladda profiler ----------
    def export(self, everything):
        profs = self.profiles if everything else [self.prof]
        name = "hypermouse" if everything else self.prof["name"].replace("/", "-")
        fd = Gtk.FileDialog(title=_("Export profiles"), initial_name=f"{name}.hypermouse.json")

        def done(d, res):
            try:
                f = d.save_finish(res)
            except GLib.Error:
                return
            try:
                with open(f.get_path(), "w") as fh:
                    json.dump(export_data(profs), fh, ensure_ascii=False, indent=1)
                self.toast.add_toast(Adw.Toast(title=_("Exported {} profile(s)").format(len(profs)), timeout=2))
            except Exception as e:
                self.toast.add_toast(Adw.Toast(title=_("Could not export: {}").format(e)))
        fd.save(self, None, done)

    def do_import(self):
        fd = Gtk.FileDialog(title=_("Import profiles"))

        def done(d, res):
            try:
                f = d.open_finish(res)
            except GLib.Error:
                return
            try:
                with open(f.get_path()) as fh:
                    data = json.load(fh)
                new = [p for p in data.get("profiles", []) if isinstance(p, dict) and p.get("name")]
                if data.get("format") not in ("hypermouse", "mouse-bindings") or not new:
                    raise ValueError("not a Hypermouse file")
                names = {p["name"].lower() for p in self.profiles}
                for p in new:
                    base, n = p["name"], 2
                    while p["name"].lower() in names:
                        p["name"] = f"{base} ({n})"
                        n += 1
                    names.add(p["name"].lower())
                    p.setdefault("apps", [])
                    p.setdefault("binds", {})
                    self.profiles.append(p)
                self.fill_profiles(len(self.profiles) - 1)
                self.update_button_rows()
                self.persist(_("Imported {} profile(s)").format(len(new)))
            except Exception as e:
                self.toast.add_toast(Adw.Toast(title=_("Could not import: {}").format(e)))
        fd.open(self, None, done)

    def setting_switch(self, grp, key, title, subtitle):
        r = Adw.SwitchRow(title=title, subtitle=subtitle, active=bool(SETTINGS.get(key, True)))

        def ch(row, _p):
            SETTINGS[key] = row.get_active()
            self.persist(None)
        r.connect("notify::active", ch)
        grp.add(r)
        return r

    def on_change_stop_key(self, *_p):
        d = Adw.AlertDialog(heading=_("Emergency stop shortcut"),
                            body=_("Press the new key combination (with Ctrl, Alt or Super). Esc cancels."))
        d.add_response("cancel", _("Cancel"))
        kc = Gtk.EventControllerKey()

        def key(c, keyval, keycode, state):
            mods = state & Gtk.accelerator_get_default_mod_mask()
            if keyval == Gdk.KEY_Escape and not mods:
                d.close()
                return True
            name = Gdk.keyval_name(keyval) or ""
            if name.startswith(("Control", "Alt", "Super", "Shift", "Meta", "ISO_")) or not mods:
                return True
            acc = Gtk.accelerator_name(keyval, mods)
            Gio.Settings.new_with_path(KB_SCHEMA + ".custom-keybinding", STOP_PATH).set_string("binding", acc)
            self.stop_btn.set_label(stop_key_label())
            self.toast.add_toast(Adw.Toast(title=_("Emergency stop: {}").format(stop_key_label()), timeout=2))
            d.close()
            return True
        kc.connect("key-pressed", key)
        d.add_controller(kc)
        d.present(self)

    def on_notify_toggled(self, row, _p):
        SETTINGS["notify"] = row.get_active()
        self.persist(None)

    def on_click(self, btn, src):
        title = self.rows[src].get_title()
        if self.layer == "binds_shift":
            title += " (hypershift)"
        dlg = BindDialog(title, self.lb.get(src), not src.startswith("X") and self.layer == "binds",
                         lambda v: self.set_bind(src, v))
        dlg.present(self)

    def add_mouse_row(self, n):
        if n in self.mouse_widgets:
            return
        r = Adw.SwitchRow(title=pretty_mouse(n), active=n in self.mouse_rows,
                          subtitle="" if n in self.connected else _("Not connected right now"))
        r.connect("notify::active", self.on_mouse_toggled, n)
        self.mgrp.add(r)
        self.mouse_widgets[n] = r

    def on_mouse_seen(self, name):
        self.connected.add(name)
        try:
            remember_mouse(name)
        except Exception:
            pass
        first = not os.path.exists(MICE) and not self.mouse_rows
        if first:
            # ingen mus vald än (ny användare): använd den här
            self.mouse_rows = {name}
            try:
                save_mice(self.mouse_rows)
                subprocess.run(["systemctl", "--user", "restart", SERVICE])
            except Exception:
                pass
        if name not in self.mouse_widgets:
            self.add_mouse_row(name)
            if first:
                self.mouse_widgets[name].set_active(True)
                self.update_button_rows()
            self.toast.add_toast(Adw.Toast(title=_("Found mouse: {}").format(pretty_mouse(name)), timeout=2))
        return False

    def on_mouse_toggled(self, row, _pspec, name):
        if row.get_active():
            self.mouse_rows.add(name)
        else:
            self.mouse_rows.discard(name)
        try:
            save_mice(self.mouse_rows)
        except Exception as e:
            self.toast.add_toast(Adw.Toast(title=_("Could not save: {}").format(e)))
            return
        if service_active() or self.mouse_rows:
            subprocess.run(["systemctl", "--user", "restart", SERVICE])
        self.update_button_rows()
        self.toast.add_toast(Adw.Toast(title=_("Mice updated") if self.mouse_rows else _("No mouse selected – bindings are off"), timeout=2))
        GLib.timeout_add(1500, lambda: self.status.set_subtitle(
            _("Running") if service_active() else _("Stopped")) and False)

    def on_switch(self, sw, _p):
        act = "start" if sw.get_active() else "stop"
        subprocess.run(["systemctl", "--user", act, SERVICE])
        GLib.timeout_add(500, lambda: self.status.set_subtitle(
            _("Running") if service_active() else _("Stopped")) and False)


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        quit_ = Gio.SimpleAction.new("quit", None)  # used by the tray's Quit
        quit_.connect("activate", lambda *_a: [w.close() for w in list(self.get_windows())])
        self.add_action(quit_)

    def do_activate(self):
        ensure_helpers()
        (self.props.active_window or Win(self)).present()


if __name__ == "__main__":
    sys.exit(App().run(sys.argv))
