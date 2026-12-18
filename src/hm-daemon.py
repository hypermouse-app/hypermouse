#!/usr/bin/env python3
"""Hypermouse daemon: waits until a chosen mouse is connected, then runs xremap on exactly
those devices (by path, so a keyboard with a similar name is never grabbed)."""
import os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evdev
from hm_common import CONFIG, MICE, read_lines, load, save, xremap_bin

xremap = xremap_bin()
if not xremap:
    sys.exit("xremap is not installed – see the Hypermouse README")
if not os.path.exists(CONFIG):
    save(load())
said = False
while True:
    names = read_lines(MICE)
    paths = []
    for p in evdev.list_devices():
        try:
            if evdev.InputDevice(p).name in names:
                paths.append(p)
        except OSError:
            pass
    if paths:
        break
    if not said:
        print("waiting for a chosen mouse:", ", ".join(sorted(names)) or "(none chosen yet – open Hypermouse)", flush=True)
        said = True
    time.sleep(3)
args = [xremap, "--mouse", "--watch=config"]
for p in sorted(paths):
    args += ["--device", p]
args.append(CONFIG)
print("starting for", ", ".join(sorted(names)), sorted(paths), flush=True)
os.execv(xremap, args)
