#!/usr/bin/python3
# clicks.py: do the frame's buttons work? Real pointer events through the outer X server.
import os, subprocess, sys, time
from Xlib import X, Xutil, display
from Xlib.protocol import event
d = display.Display(); s = d.screen(); A = d.intern_atom
w = s.root.create_window(100, 100, 400, 200, 0, s.root_depth, background_pixel=0x4992a7, event_mask=X.StructureNotifyMask)
w.set_wm_name("[work] clicks"); w.set_wm_protocols([A("WM_DELETE_WINDOW")])
w.set_wm_normal_hints(flags=Xutil.PPosition | Xutil.USPosition, x=100, y=100)
w.map(); d.sync(); time.sleep(1)
def mouse(*a): subprocess.run(["xdotool", *map(str, a)], env={"DISPLAY": os.environ["OUTER"], "PATH": "/usr/bin"}, check=True)
def shot(name): subprocess.run(["import", "-display", os.environ["OUTER"], "-window", "root", f"{sys.argv[1]}/{name}.png"], check=True)
def click(x, y, times=1):
    mouse("mousemove", x, y, "sleep", "0.3", "click", "--repeat", times, "--delay", 80, 1); time.sleep(1); d.sync()
def state():
    p = w.get_full_property(A("_NET_WM_STATE"), X.AnyPropertyType)
    return {d.get_atom_name(a) for a in (p.value if p else [])}
def asked_to_close():
    closed = False
    while d.pending_events():
        e = d.next_event(); closed |= e.type == X.ClientMessage and e.data[1][0] == A("WM_DELETE_WINDOW")
    return closed
bad = 0
def expect(what, ok):
    global bad; bad += not ok; print("ok " if ok else "BAD", what, flush=True)
# frame: 412 wide from x=100, 6 of border; buttons 17 by 17: menu on the left; minimize, maximize, close on the right
Y = 100 + 6 + 8; LEFT = 100 + 6 + 8; RIGHT = 512 - 6 - 9
MINIMIZE, MAXIMIZE, CLOSE = RIGHT - 34, RIGHT - 17, RIGHT
mouse("mousemove", MAXIMIZE, Y, "mousedown", 1); time.sleep(.5); shot("pressed")
mouse("mousemove", 700, 500, "mouseup", 1); time.sleep(.5); d.sync()
expect("let go elsewhere: nothing happens", "_NET_WM_STATE_MAXIMIZED_VERT" not in state())
click(MAXIMIZE, Y); expect("maximize", "_NET_WM_STATE_MAXIMIZED_VERT" in state())
click(800 - 17 - 9, 8); expect("restore", "_NET_WM_STATE_MAXIMIZED_VERT" not in state())
click(MINIMIZE, Y); expect("minimize", "_NET_WM_STATE_HIDDEN" in state())
w.map(); d.sync(); time.sleep(1)
s.root.send_event(event.ClientMessage(window=w, client_type=A("_NET_ACTIVE_WINDOW"), data=(32, [2, 0, 0, 0, 0])),
                  event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask); d.sync(); time.sleep(1)
asked_to_close()
click(CLOSE, Y); expect("close button, where switched on", asked_to_close())
click(LEFT, Y, 2); expect("double click on the menu button closes", asked_to_close())
# the border resizes: drag each corner and edge 20 pixels outwards, and the side it belongs to has to move
def frame():
    g = w.get_geometry(); o = w.translate_coords(s.root, 0, 0)
    return -o.x - 6, -o.y - 23, -o.x + g.width + 6, -o.y + g.height + 6
for name, sides in (("upper left corner", "LT"), ("upper right corner", "RT"), ("lower left corner", "LB"), ("lower right corner", "RB"),
                    ("upper edge", "T"), ("left edge", "L"), ("right edge", "R"), ("lower edge", "B")):
    l, t, r, b = old = frame()
    x = l + 2 if "L" in sides else r - 3 if "R" in sides else (l + r) // 2
    y = t + 2 if "T" in sides else b - 3 if "B" in sides else (t + b) // 2
    dx = -20 if "L" in sides else 20 if "R" in sides else 0
    dy = -20 if "T" in sides else 20 if "B" in sides else 0
    mouse("mousemove", x, y, "sleep", "0.1", "mousedown", 1, "sleep", "0.1", "mousemove", x + dx // 2, y + dy // 2, "sleep", "0.1",
          "mousemove", x + dx, y + dy, "sleep", "0.1", "mouseup", 1); time.sleep(.4); d.sync()
    moved = "".join(k for k, i in (("L", 0), ("R", 2), ("T", 1), ("B", 3)) if abs(abs(frame()[i] - old[i]) - 20) <= 1)
    expect(f"resize by the {name}", sorted(moved) == sorted(sides))
sys.exit(bad > 0)
