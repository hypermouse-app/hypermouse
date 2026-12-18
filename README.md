<div align="center">

<img src="docs/logo.svg" width="112" alt="Hypermouse logo">

# Hypermouse

**Give every mouse button a new job – per game, per program – on Linux, Windows and macOS.**

Keys, shortcuts, macros, turbo, tap/hold, hypershift, DPI and scripts in one clean app.
Works with any mouse, from a 5-button office mouse to a 12-button MMO mouse.

<img src="docs/demo.gif" width="780" alt="Hypermouse – press a mouse button and its row lights up">

</div>

---

## Why Hypermouse?

Gaming mice come with heavy vendor software – or none at all if it's a budget mouse. On Linux and macOS you usually get nothing.
Hypermouse gives you the features of Razer Synapse, Logitech G Hub and X-Mouse Button Control –
**for any mouse, in one simple window**.

| | Hypermouse | No app / editing configs by hand |
|---|:---:|:---:|
| Bindings switch automatically per program | ✅ | ⚙️ |
| Learns your mouse – press a button and it shows up | ✅ | ❌ |
| Macros with your own timing, turbo, tap/hold | ✅ | ⚙️ |
| Hypershift (a second layer for every button) | ✅ | ⚙️ |
| DPI per game (Razer, Logitech and more – Linux) | ✅ | ❌ |
| RGB per program or for the whole computer (Linux) | ✅ | ❌ |
| Mouse battery and plugged in / unplugged (Linux) | ✅ | ❌ |
| Emergency stop, tray icon, backups | ✅ | ❌ |

## Features

Simple by default – everything extra lives behind **Settings → Advanced features**.

**Everyone**
- 🎮 **Profiles per program** – bindings follow the focused window. Or make a profile for *all programs*.
- 🖱️ **Learns your mouse** – press a button and its row appears; only real mice are listed.
- 🎯 **Pick window** – click *Pick window…*, switch to the game, done.
- ⚡ **Common actions** – copy, paste, back/forward, tabs, play/pause, volume, screenshot …
- ⌨️ **Any key or shortcut**, **mouse clicks** (incl. double click), or **disable** a button.
- 🛑 **Emergency stop** – one shortcut turns everything off and on (`Ctrl+Alt+End` on GNOME).
- 🔔 **Tray icon** and a short notice when a profile becomes active.
- 🌍 **8 languages**, light and dark theme.

**Advanced**
- ⏱️ **Tap / hold** – a quick press does one thing, holding does another.
- 🔒 **Hold down** – press once to keep a key held (auto-walk), press again to let go.
- 📼 **Macros** – keys in order, with a fixed pause or **your own recorded timing**.
- 🔁 **Turbo** – hold the button and the key repeats, 1–30 times per second.
- 🧬 **Hypershift** – hold one button and every other button gets a second binding.
- 🔀 **Switch profile** with a mouse button.
- 🎚️ **DPI per profile** – back to normal when you leave the game (OpenRazer / libratbag).
- 🎨 **Lighting** – one colour everywhere or a colour per program; static, breathing, rainbow, wave
  and ready-made colours. Your own lighting comes back when you turn it off (Linux, off by default).
- 🔋 **Battery** – each wireless mouse's battery and whether it's plugged in, right in the title bar (Linux).
- 📝 **Type text** and **run commands or scripts**.
- 💾 **Export / import** profiles to share them, plus **automatic backups**.

## Screenshots

| Tap / hold on one button | Profiles per program, hypershift and DPI | Settings |
|:---:|:---:|:---:|
| <img src="docs/screenshots/2-tap-hold-dialog.png" width="300"> | <img src="docs/screenshots/3-programs.png" width="300"> | <img src="docs/screenshots/4-settings.png" width="300"> |

## Install

[View all releases](../../releases)

| Platform | Download | Run |
|----------|----------|-----|
| **Windows x64** | [Hypermouse-Windows-x64.7z](../../releases) | Run installer → launch Hypermouse |
| **Linux x64** | [Hypermouse-Linux-x64.run](../../releases) | `chmod +x` → run installer |
| **macOS Apple Silicon** | [Hypermouse-macOS-arm64.dmg](../../releases) | Open DMG → drag to Applications |

**Windows:** SmartScreen may warn because the app is new and unsigned: click **More info → Run anyway**.
Mice whose side buttons send *keyboard keys* (many MMO and budget mice) need the free
Interception driver – Hypermouse offers to install it under **Settings → Mice**.

**macOS (13 or newer):** The app is not notarized yet: the first time, **right-click → Open → Open**
(or System Settings → Privacy & Security → **Open Anyway**).
Allow Hypermouse under **System Settings → Privacy & Security → Accessibility**,
and under **Input Monitoring** if your mouse sends keys. The app shows you where.
It lives in the menu bar.

### Linux compatibility

Hypermouse needs **libadwaita 1.5 or newer** – Ubuntu 24.04+, Linux Mint 22+, Fedora 40+, Debian 13+,
openSUSE Tumbleweed, Arch / Manjaro / EndeavourOS / CachyOS and other up-to-date distributions.

| Desktop | Status | Window detection |
|---|---|---|
| GNOME (Wayland) | ✅ tested | xremap GNOME extension (installed for you) |
| KDE Plasma | 🧪 should work – please report | `kdotool` if installed, otherwise from xremap |
| Hyprland | 🧪 should work – please report | `hyprctl` |
| Sway / wlroots | 🧪 should work – please report | `swaymsg` |
| niri | 🧪 should work – please report | `niri msg` |
| X11 (Xfce, Cinnamon, MATE …) | 🧪 should work – please report | `xprop` |

> **MMO mice** (Razer Naga, Logitech G600 …): the installer adds you to the `input` group so the side keypad works.

## How it works

**Windows:** a low-level mouse hook catches the buttons and sends keys with `SendInput`. Profiles: `%APPDATA%\Hypermouse\profiles.json`.
**macOS:** a Quartz event tap (Accessibility permission) does the same. Profiles: `~/Library/Application Support/Hypermouse/profiles.json`.
The profile file format is the same everywhere, so you can export on one system and import on another.

**Linux:** your profiles live in `~/.config/hypermouse/profiles.json`. Hypermouse turns them into an xremap config
and runs xremap as a user service on **only the mice you chose** – your keyboard is never touched.
A small helper shows the tray icon, sets DPI, and makes sure turbo, held keys and hypershift stop
when you leave a program.

```sh
hypermouse --toggle        # emergency stop: all bindings off / on
hypermouse --next-profile  # switch to the next profile for the current program
```

## A note on online games

Changing which key a button sends is harmless. **Macros, turbo and hold-down** do several things per
press and can break the rules of some online games – check the game's rules first.

## License

GPL-3.0-or-later
