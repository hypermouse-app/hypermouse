#!/usr/bin/env python3
"""Hypermouse tray + guard.
 * tray icon (if the desktop supports it): active profile, bindings on/off, notices, open the app
 * notice when a profile becomes active (can be turned off)
 * when you leave a profile's program: stops turbo and resets hypershift."""
import os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk
import json
import hm_common as hm
from hm_i18n import _, set_language
set_language((hm.read_store().get("settings") or {}).get("language"))

try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AI
except (ValueError, ImportError):
    try:
        gi.require_version("AppIndicator3", "0.1")
        from gi.repository import AppIndicator3 as AI
    except (ValueError, ImportError):
        AI = None

cache = {"mtime": None, "data": {}}
st = {"last": None, "notified": None, "left_at": 0.0}


def store():
    try:
        m = os.path.getmtime(hm.STORE)
        if m != cache["mtime"]:
            cache["data"] = hm.read_store()
            cache["mtime"] = m
    except OSError:
        pass
    return cache["data"]


def settings():
    return {**hm.SETTINGS, **(store().get("settings") or {})}


def write_setting(key, val):
    data = hm.read_store()
    data.setdefault("settings", {})[key] = val
    with open(hm.STORE + ".tmp", "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(hm.STORE + ".tmp", hm.STORE)


ind = None
if AI:
    ind = AI.Indicator.new("hypermouse", hm.APP_ID, AI.IndicatorCategory.APPLICATION_STATUS)
    ind.set_title("Hypermouse")
    ind.set_status(AI.IndicatorStatus.ACTIVE)
    menu = Gtk.Menu()
    i_prof = Gtk.MenuItem(label=_("No profile active"))
    i_prof.set_sensitive(False)
    i_on = Gtk.CheckMenuItem(label=_("Mouse bindings on"))
    i_notify = Gtk.CheckMenuItem(label=_("Profile notices"))
    i_open = Gtk.MenuItem(label=_("Open"))
    busy = {"v": False}

    def toggled_on(item):
        if not busy["v"] and item.get_active() != hm.service_active():
            hm.toggle()

    def toggled_notify(item):
        if not busy["v"]:
            write_setting("notify", item.get_active())

    i_on.connect("toggled", toggled_on)
    i_notify.connect("toggled", toggled_notify)
    def open_app(*_a):
        subprocess.Popen(["gtk-launch", hm.APP_ID])
        return False

    i_open.connect("activate", open_app)

    # Double-click on the icon opens Hypermouse. The tray library has no handler for the
    # "Activate" call the panel sends on double-click, so we watch for it on the bus ourselves.
    def on_bus_message(_conn, msg, incoming):
        if incoming and msg.get_message_type() == Gio.DBusMessageType.METHOD_CALL \
                and msg.get_member() == "Activate" and msg.get_interface() == "org.kde.StatusNotifierItem":
            GLib.idle_add(open_app)
        return msg

    try:
        Gio.bus_get_sync(Gio.BusType.SESSION).add_filter(on_bus_message)
    except GLib.Error:
        pass
    i_quit = Gtk.MenuItem(label=_("Quit"))

    def quit_all(*_a):
        # Bindings and tray stop until the next login or until Hypermouse is opened again.
        if hm.service_active():
            subprocess.run(hm.runner("release-all"), stderr=subprocess.DEVNULL)  # let go of held keys first
            hm.systemctl("stop", hm.SERVICE)
        subprocess.run(["pkill", "-f", "hm-turbo.py"], stderr=subprocess.DEVNULL)
        write_setting("quit", True)  # opening Hypermouse again turns the bindings back on
        try:  # close the Hypermouse window too, if it is open (it would start the tray again)
            Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
                hm.APP_ID, "/" + hm.APP_ID.replace(".", "/"), "org.freedesktop.Application", "ActivateAction",
                GLib.Variant("(sava{sv})", ("quit", [], {})), None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None)
        except GLib.Error:
            pass
        hm.systemctl("stop", "--no-block", hm.TRAY_SERVICE)
        Gtk.main_quit()

    i_quit.connect("activate", quit_all)
    for w in (i_prof, Gtk.SeparatorMenuItem(), i_on, i_notify, Gtk.SeparatorMenuItem(), i_open, i_quit):
        menu.append(w)
    menu.show_all()
    ind.set_menu(menu)
    ind.set_secondary_activate_target(i_open)  # middle-click opens it too


_shown = {"key": None}


def sync_tray(cur, on):
    if not ind:
        return
    s = settings()
    key = (cur, on, s.get("tray", True), s.get("notify", True))
    if key == _shown["key"]:
        return          # nothing changed: don't send the panel a new label and icon twice a second
    _shown["key"] = key
    want = AI.IndicatorStatus.ACTIVE if s.get("tray", True) else AI.IndicatorStatus.PASSIVE
    if ind.get_status() != want:
        ind.set_status(want)
    busy["v"] = True
    i_on.set_active(on)
    i_notify.set_active(s.get("notify", True))
    busy["v"] = False
    i_prof.set_label(_("Active: {}").format(cur) if on and cur else (_("Mouse bindings are OFF") if not on else _("No profile active")))
    ind.set_icon_full(hm.APP_ID if on else "action-unavailable-symbolic",
                      "Hypermouse on" if on else "Hypermouse off")


dpi_state = {"ours": False, "devs": None}


def apply_dpi(p, on):
    """DPI per profile: set it in a profile that has one; put the normal DPI back afterwards.
    Never touches the DPI if no profile uses it (so other tools keep working)."""
    want = int((p or {}).get("dpi") or 0) if on else 0
    if not want and not dpi_state["ours"]:
        return
    if dpi_state["devs"] is None:
        dpi_state["devs"] = hm.dpi_devices()
    devs = dpi_state["devs"]
    if not devs:
        return
    if want:
        if not dpi_state["ours"] and not settings().get("dpi_normal"):
            normal = hm.get_dpi(devs[0])
            if normal:
                write_setting("dpi_normal", normal)
        for d in devs:
            hm.set_dpi(d, want)
        dpi_state["ours"] = True
    else:
        normal = int(settings().get("dpi_normal") or 0)
        if normal:
            for d in devs:
                hm.set_dpi(d, normal)
        dpi_state["ours"] = False


rgb_state = {"cur": "?", "devs": None}


def rgb_want(p, on):
    s = settings()
    mode = hm.rgb_mode(s)
    if mode == "all":
        return s.get("rgb_all") or "#00aaff"
    if mode == "program" and on:
        return (p or {}).get("rgb")
    return None


def apply_rgb(p, on):
    """One colour for the whole computer, or a colour per profile. Your own lighting is saved
    first (also across restarts) and put back exactly when Hypermouse stops colouring."""
    want = rgb_want(p, on)
    if want == rgb_state["cur"]:
        return
    if want is None and rgb_state["cur"] == "?" and not os.path.exists(hm.RGB_SAVED):
        rgb_state["cur"] = None
        return
    if rgb_state["devs"] is None:
        rgb_state["devs"] = hm.rgb_devices()
    devs = rgb_state["devs"]
    if want:
        if not os.path.exists(hm.RGB_SAVED):
            saved = {}
            for d in devs:
                g = hm.get_rgb(d)
                if g:
                    saved[str(d[1])] = [g[0], g[1].hex()]
            with open(hm.RGB_SAVED, "w") as f:
                json.dump(saved, f)
        for d in devs:
            hm.set_rgb(d, want)
    else:
        try:
            with open(hm.RGB_SAVED) as f:
                saved = json.load(f)
        except (OSError, ValueError):
            saved = {}
        for d in devs:
            if str(d[1]) in saved:
                eff, hx = saved[str(d[1])]
                hm.restore_rgb(d, (eff, bytes.fromhex(hx)))
        try:
            os.remove(hm.RGB_SAVED)
        except OSError:
            pass
    rgb_state["cur"] = want


svc = {"on": False, "at": -99.0}


def service_on():
    """Is the mouse service running? Asked at most every 2 seconds."""
    if time.monotonic() - svc["at"] > 2:
        svc["on"], svc["at"] = hm.service_active_fast(), time.monotonic()
    return svc["on"]


def tick():
    on = service_on()
    p = hm.profile_for(hm.active_window(), store().get("profiles") or [])
    cur = p["name"] if p else None
    if cur != st["last"]:
        if st["last"] and not cur:
            st["left_at"] = time.monotonic()
        if st["last"]:
            # left a profile: nothing may keep running
            subprocess.run([sys.executable, "-I", hm.TURBO, "release-all"], stderr=subprocess.DEVNULL)
            if os.path.exists(hm.SOCKET):
                subprocess.run([hm.xremap_bin() or "xremap", "--socket", hm.SOCKET, "set-mode", "default"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if cur and on and not p.get("everywhere") and settings().get("notify", True):
            if cur != st["notified"] or time.monotonic() - st["left_at"] > 120:
                hm.notify(_("{} profile active").format(cur), _("Your mouse bindings for this program are on."), 2500)
                st["notified"] = cur
        st["last"] = cur
        apply_dpi(p, on)
    apply_rgb(p, on)
    sync_tray(cur, on)
    return True


tick()
GLib.timeout_add(500, tick)
Gtk.main()
