#!/usr/bin/python3
# scene.py OUTDIR: windows as Qubes' GUI daemon makes them (name in the title, label file in
# _KDE_NET_WM_COLOR_SCHEME), one picture with the editor inactive and the dialog active per label.
import os, subprocess, sys, time
from Xlib import X, Xatom, Xutil, display
out, here = sys.argv[1], os.path.dirname(os.path.abspath(__file__))
QUBES = [("work", "red"), ("untrusted", "yellow"), ("vault", "black"), ("sys-net", "blue"),
         ("personal", "green"), ("mail", "orange"), ("lab", "purple"), ("old", "gray"), ("", "")]
d = display.Display(); s = d.screen(); A = d.intern_atom

def window(title, label, x, y, w, h, fill=0x4992a7, dialog=False):
    win = s.root.create_window(x, y, w, h, 0, s.root_depth, background_pixel=fill, event_mask=X.StructureNotifyMask)
    win.set_wm_name(title)
    win.set_wm_class(title, title)
    win.set_wm_normal_hints(flags=Xutil.PPosition | Xutil.USPosition, x=x, y=y)
    if label:
        win.change_property(A("_KDE_NET_WM_COLOR_SCHEME"), Xatom.STRING, 8,
                            (os.environ["XDG_DATA_HOME"] + "/qubes-kde/" + label + ".colors").encode())
    win.map(); d.sync()
    return win

def shot(name):
    subprocess.run(["import", "-display", os.environ["OUTER"], "-window", "root", f"{out}/{name}.png"], check=True)

def paint(win, name):
    from PIL import Image
    try: im = Image.open(f"{here}/{name}.png").convert("RGB")
    except OSError: return
    win.put_pil_image(win.create_gc(), 0, 0, im); d.sync()

for qube, label in QUBES:
    pre = f"[{qube}] " if qube else ""
    a = window(pre + "Text Editor", label, 8, 8, 380, 210, 0xc6b2a8); time.sleep(.5)
    b = window(pre + "Question", label, 158, 138, 271, 115); time.sleep(.5)
    paint(a, "editor"); paint(b, "dialog"); time.sleep(.3)
    shot(label or "dom0")
    a.destroy(); b.destroy(); d.sync(); time.sleep(.2)
# narrow windows and a long title: the name has to stay
w = [window("[untrusted] A very long title that a web page has chosen for itself and that does not fit", "red", 10, 10, 300, 40),
     window("[untrusted] narrow", "yellow", 10, 120, 150, 40), window("[untrusted] narrower", "green", 200, 120, 90, 40),
     window("[a] tiny", "blue", 320, 120, 40, 40), window("[work] big", "orange", 400, 10, 300, 40)]
time.sleep(1); shot("narrow")
m = window("[work] maximized", "red", 50, 50, 300, 200); time.sleep(.5)
from Xlib.protocol import event
e = event.ClientMessage(window=m, client_type=A("_NET_WM_STATE"),
                        data=(32, [1, A("_NET_WM_STATE_MAXIMIZED_VERT"), A("_NET_WM_STATE_MAXIMIZED_HORZ"), 2, 0]))
s.root.send_event(e, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask); d.sync()
time.sleep(1); shot("maximized")
