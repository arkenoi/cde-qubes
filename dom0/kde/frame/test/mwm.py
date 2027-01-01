#!/usr/bin/python3
# mwm.py OUTDIR [FONT]: the same two windows as scene.py in Motif's own window manager, one picture per label colour.
# Needs mwm, Xvfb, xrdb, xsetroot, xdotool, ImageMagick. The reference pictures in mwm/ come from here (mwm 2.3.8).
import os, subprocess, sys, time
from multiprocessing import Process
from Xlib import X, Xutil, display
out = sys.argv[1]; font = sys.argv[2] if len(sys.argv) > 2 else "fixed"
L = dict(red="#cc0000", orange="#f57900", yellow="#edd400", green="#73d216", gray="#555753", blue="#3465a4", purple="#75507b", black="#000000")
def run(*a, **k): subprocess.run(a, check=True, **k)
def shot(name): run("import", "-window", "root", f"{out}/{name}.png")
def one(number, name, c):
    os.environ["DISPLAY"] = screen = f":{number}"
    half = "#%02x%02x%02x" % tuple(int(c[i:i + 2], 16) // 2 for i in (1, 3, 5))
    x = subprocess.Popen(["Xvfb", screen, "-noreset", "-screen", "0", "800x600x24"], stderr=subprocess.DEVNULL); time.sleep(1)
    run("xrdb", "-nocpp", "-load", "-", input=f"""Mwm*client*background: {half}
Mwm*client*activeBackground: {c}
Mwm*client*activeBackgroundPixmap: unspecified_pixmap
Mwm*client*backgroundPixmap: unspecified_pixmap
Mwm*resizeBorderWidth: 6
Mwm*client*title*fontList: {font}
Mwm*client*title*renderTable: {font}
Mwm*startupKeyFocus: True
Mwm*clientAutoPlace: False
Mwm*positionIsFrame: True
""".encode())
    run("xsetroot", "-solid", "#7a8496")
    w = subprocess.Popen(["mwm"], stderr=subprocess.DEVNULL); time.sleep(1.2)
    d = display.Display(); s = d.screen()
    for t, x0, y0, W, H in (("[work] Text Editor", 8, 8, 380, 210), ("[work] Question", 158, 138, 271, 115)):
        n = s.root.create_window(x0, y0, W, H, 0, s.root_depth, background_pixel=0x4992a7)
        n.set_wm_name(t); n.set_wm_normal_hints(flags=Xutil.USPosition | Xutil.PPosition, x=x0, y=y0)
        n.set_wm_hints(flags=Xutil.InputHint, input=1); n.map(); d.sync(); time.sleep(.6)
    shot(name)
    if name == "blue":
        run("xdotool", "mousemove", "425", "152", "mousedown", "1"); time.sleep(.4); shot("pressed")
    d.close(); w.kill(); x.kill(); x.wait()
jobs = [Process(target=one, args=(20 + i, *item)) for i, item in enumerate(L.items())]
for j in jobs: j.start()
for j in jobs: j.join()
sys.exit(any(j.exitcode for j in jobs))
