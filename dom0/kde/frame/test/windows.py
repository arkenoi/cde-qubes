#!/usr/bin/python3
# windows.py: a red qube's window and one of dom0's, for kit.sh; they stay until they are killed.
import os, time
from Xlib import X, Xatom, Xutil, display
d = display.Display(); s = d.screen()
for title, label, y in (("[work] Editor", "red", 20), ("Terminal", "", 200)):
    w = s.root.create_window(20, y, 300, 100, 0, s.root_depth, background_pixel=0x4992a7)
    w.set_wm_name(title); w.set_wm_normal_hints(flags=Xutil.PPosition | Xutil.USPosition, x=20, y=y)
    if label:
        w.change_property(d.intern_atom("_KDE_NET_WM_COLOR_SCHEME"), Xatom.STRING, 8,
                          (os.environ["XDG_DATA_HOME"] + f"/qubes-kde/{label}.colors").encode())
    w.map(); d.sync()
while True: time.sleep(5); d.sync()
