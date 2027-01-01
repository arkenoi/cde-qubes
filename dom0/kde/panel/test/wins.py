#!/usr/bin/python3
# wins.py: windows with the properties that Qubes' GUI daemon sets, as stand-ins for those of three qubes
import os
import time

from PIL import Image
from Xlib import X, Xatom, Xutil, display

PICTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../frame/test')
d = display.Display()
s = d.screen()
windows = []
for i, (title, label, x, y, w, h, picture) in enumerate((
        ('[vault] Passwords', 'black', 690, 70, 420, 220, ''),
        ('[work] Text Editor', 'red', 90, 80, 380, 210, 'editor'),
        ('[personal] Question', 'green', 330, 330, 271, 115, 'dialog'))):
    qube = title[1:].split(']')[0]
    win = s.root.create_window(x, y, w, h, 0, s.root_depth, background_pixel=0xc6b2a8)
    win.set_wm_name(title)
    win.set_wm_class(qube + ':app', 'App')
    win.set_wm_normal_hints(flags=Xutil.PPosition | Xutil.USPosition, x=x, y=y)
    for name, kind, size, value in (
            ('_KDE_NET_WM_COLOR_SCHEME', Xatom.STRING, 8, (os.environ['XDG_DATA_HOME'] + '/qubes-kde/%s.colors' % label).encode()),
            ('_QUBES_LABEL', Xatom.CARDINAL, 32, [i + 1]),
            ('_QUBES_VMNAME', Xatom.STRING, 8, qube.encode())):
        win.change_property(d.intern_atom(name), kind, size, value)
    win.map()
    d.sync()
    time.sleep(0.3)
    if picture:
        windows.append((win, Image.open('%s/%s.png' % (PICTURES, picture)).convert('RGB')))
while True:
    for win, picture in windows:
        win.put_pil_image(win.create_gc(), 0, 0, picture)
    d.sync()
    time.sleep(1)
