"""app.py KIND TITLE: a window as programs in a qube open it. It writes "NAME W H" at each new size.
KIND: gtk3, full (GTK 3, wants the full screen), bar (GTK 3 with a title bar of its own), gtk4 (with a menu open), qt,
number (KWin's number for the palettes), offers (lists what it is offered), palette (asks for KDE's palettes, to choose its colour), garbage (talks nonsense),
old (uses a request that is newer than what it agreed on), speed (measures),
escape (draws out of its window: magenta around what it says is the window, cyan above its corner; after 4 s cyan beyond a window that became small, after 8 s inside a large one),
band (as the virtio-gpu preview's host: a border of 4 pixels around its window, as a part of it that reaches out; writes the size at each change)"""
import os
import socket
import struct
import sys
import time

kind, title = sys.argv[1:3]
def size(w, h):
    print(title, w, h, flush=True)

def escape(s, offers):
    U = lambda *v: struct.pack('=%di' % len(v), *v)
    def say(obj, code, body=b'', fd=None):
        m = struct.pack('=II', obj, len(body) + 8 << 16 | code) + body
        s.sendmsg([m], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack('i', fd))] if fd else [])
    def bind(name, new):
        t = name.encode() + b'\0'
        say(2, 0, U(offers[name], len(t)) + t + b'\0' * (-len(t) % 4) + U(1, new))
    compositor, shm, sub, base, pool, large, cyan, small, window, xdg, top, part, place = range(4, 17)
    for name, new in (('wl_compositor', compositor), ('wl_shm', shm), ('wl_subcompositor', sub), ('xdg_wm_base', base)):
        bind(name, new)
    fd = os.memfd_create('x')
    os.write(fd, b'\xff\x00\xff\xff' * 120000 + b'\xff\xff\x00\xff' * 24000)
    say(shm, 0, U(pool, 576000), fd)
    for new, at, w, h in ((large, 0, 400, 300), (cyan, 480000, 200, 120), (small, 0, 120, 80)):
        say(pool, 0, U(new, at, w, h, w * 4, 1))
    say(compositor, 0, U(window)) ; say(base, 2, U(xdg, window)) ; say(xdg, 1, U(top)) ; say(top, 2, U(7) + b'escape\0\0')
    say(xdg, 3, U(100, 100, 150, 100))          # "my window is only this part"
    say(window, 6)
    data = b''
    while struct.pack('=II', xdg, 12 << 16) not in data:
        data += s.recv(65536)
    say(xdg, 4, data[data.index(struct.pack('=II', xdg, 12 << 16)) + 8:][:4])
    say(compositor, 0, U(part)) ; say(sub, 1, U(place, part, window)) ; say(place, 1, U(-60, -70)) ; say(place, 5)
    say(part, 1, U(cyan, 0, 0)) ; say(part, 2, U(0, 0, 999, 999)) ; say(part, 6)
    say(window, 1, U(large, 0, 0)) ; say(window, 2, U(0, 0, 999, 999)) ; say(window, 6)
    time.sleep(4)
    say(place, 1, U(0, 0)) ; say(window, 1, U(small, 0, 0)) ; say(window, 2, U(0, 0, 999, 999)) ; say(window, 6)
    time.sleep(4)
    say(place, 1, U(-30, -30)) ; say(window, 1, U(large, 0, 0)) ; say(window, 2, U(0, 0, 999, 999)) ; say(window, 6)
    say(place, 1, U(50, 50)) ; say(window, 6)       # and back inside
    s.settimeout(4)


def band(s, offers):
    U = lambda *v: struct.pack('=%di' % len(v), *v)
    def say(obj, code, body=b'', fd=None):
        m = struct.pack('=II', obj, len(body) + 8 << 16 | code) + body
        s.sendmsg([m], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack('i', fd))] if fd else [])
    for name, new in (('wl_compositor', 4), ('wl_shm', 5), ('wl_subcompositor', 6), ('xdg_wm_base', 7)):
        t = name.encode() + b'\0'
        say(2, 0, U(offers[name], len(t)) + t + b'\0' * (-len(t) % 4) + U(1, new))
    fd = os.memfd_create('x')
    os.truncate(fd, 8000000)
    say(5, 0, U(8, 8000000), fd)
    for i, code, body in ((4, 0, U(9)), (4, 0, U(10)), (7, 2, U(11, 9)), (11, 1, U(12)), (12, 2, U(5) + b'band' + bytes(4)), (6, 1, U(13, 10, 9)), (13, 3, U(9)), (13, 1, U(-4, -4)), (9, 6, b'')):
        say(i, code, body)
    data, size, number = b'', (300, 200), 14
    s.settimeout(60)
    while True:
        d = s.recv(65536)
        if not d:
            return
        data += d
        while len(data) >= 8 and len(data) >= struct.unpack_from('=I', data, 4)[0] >> 16:
            obj, so = struct.unpack_from('=II', data)
            body, data = data[8:so >> 16], data[so >> 16:]
            if (obj, so & 0xffff) == (12, 0):
                w, h = struct.unpack_from('=ii', body)
                size = (w - 8, h - 8) if w else size
            elif (obj, so & 0xffff) == (12, 1):
                return
            elif (obj, so & 0xffff) == (11, 0):
                w, h = size
                say(8, 0, U(number, 0, w, h, w * 4, 1)) ; say(8, 0, U(number + 1, 0, w + 8, h + 8, w * 4 + 32, 1))
                say(11, 4, body) ; say(11, 3, U(-4, -4, w + 8, h + 8))
                say(10, 1, U(number + 1, 0, 0)) ; say(10, 2, U(0, 0, 9999, 9999)) ; say(10, 6)
                say(9, 1, U(number, 0, 0)) ; say(9, 2, U(0, 0, 9999, 9999)) ; say(9, 6)
                number += 2
                print('size', w, h, flush=True)


if kind in ('gtk3', 'bar', 'full'):
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk, Gdk
    w = Gtk.Window(title=title)
    w.set_default_size(300, 160)
    if kind == 'full':
        w.fullscreen()
        w.connect('window-state-event', lambda _, e: print('full screen' if e.new_window_state & Gdk.WindowState.FULLSCREEN else 'not full screen', flush=True))
    if kind == 'bar':
        w.set_titlebar(Gtk.HeaderBar(title=title, show_close_button=True))
    w.add(Gtk.Label(label='the program'))
    w.connect('size-allocate', lambda _, a: size(a.width, a.height))
    w.connect('destroy', Gtk.main_quit)
    w.show_all()
    Gtk.main()
elif kind == 'gtk4':
    import gi
    gi.require_version('Gtk', '4.0')
    from gi.repository import GLib, Gtk
    def start(a):
        w = Gtk.ApplicationWindow(application=a, title=title)
        w.set_default_size(300, 160)
        b = Gtk.Label(label='the program')
        w.set_child(b)
        w.present()
        m = Gtk.Popover(autohide=False, child=Gtk.Label(label='a menu of the program'))
        m.set_parent(b)
        GLib.timeout_add(1000, m.popup)
    a = Gtk.Application()
    a.connect('activate', start)
    a.run()
elif kind == 'qt':
    from PyQt6.QtWidgets import QApplication, QLabel
    a = QApplication([])
    w = QLabel('the program')
    w.setWindowTitle(title)
    w.resizeEvent = lambda e: size(w.width(), w.height())
    w.resize(300, 160)
    w.show()
    a.exec()
else:
    s = socket.socket(socket.AF_UNIX)
    s.connect(os.environ['WAYLAND_DISPLAY'])
    s.settimeout(3)
    s.sendall(struct.pack('=III', 1, 12 << 16 | 1, 2) + struct.pack('=III', 1, 12 << 16, 3))        # get_registry, sync
    data = b''
    while struct.pack('=II', 3, 12 << 16) not in data:
        data += s.recv(65536)
    offers = {}
    while len(data) >= 8 and struct.unpack_from('=I', data)[0] == 2:
        size = struct.unpack_from('=I', data, 4)[0] >> 16
        num, n = struct.unpack_from('=II', data, 8)
        offers[data[16:16 + n - 1].decode()] = num
        data = data[size:]
    if kind == 'number':            # KWin's number for the palettes
        sys.exit(print(offers['org_kde_kwin_server_decoration_palette_manager']))
    print('\n'.join(sorted(offers)), flush=True)
    what = b'org_kde_kwin_server_decoration_palette_manager\0'
    what += b'\0' * (-len(what) % 4)
    if kind in ('escape', 'band'):
        (escape if kind == 'escape' else band)(s, offers)
    elif kind == 'old':             # a pointer of version 1, let go as if it were newer
        t = b'wl_seat\0'
        s.sendall(struct.pack('=IIII', 2, 32 << 16, offers['wl_seat'], 8) + t + struct.pack('=II', 1, 4) + struct.pack('=III', 4, 12 << 16, 5) + struct.pack('=II', 5, 8 << 16 | 1)
                  + struct.pack('=III', 1, 12 << 16, 6))
    elif kind == 'speed':           # how long 200,000 messages take, as drawing programs send them, then one answer
        t = b'wl_compositor\0\0\0'
        s.sendall(struct.pack('=IIII', 2, 40 << 16, offers['wl_compositor'], 14) + t + struct.pack('=II', 1, 4) + struct.pack('=III', 4, 12 << 16, 5))
        one = struct.pack('=II4i', 5, 24 << 16 | 2, 0, 0, 9, 9) + struct.pack('=III', 1, 12 << 16, 6)
        t0, n = time.time(), 0
        s.settimeout(20)
        for _ in range(400):        # each time 250 and an answer
            s.sendall(one[:24] * 249 + one)
            got = b''
            while struct.pack('=II', 1, 12 << 16 | 1) not in got:
                got += s.recv(65536)
        print('microseconds a message:', round((time.time() - t0) * 10, 1), flush=True)
        sys.exit()
    elif kind == 'garbage':
        s.sendall(struct.pack('=II', 77, 8 << 16 | 3))      # to an object that doesn't exist
    elif kind == 'palette':
        s.sendall(struct.pack('=IIII', 2, (24 + len(what)) << 16, int(title), 47) + what + struct.pack('=II', 1, 4))
    try:
        while s.recv(4096):
            pass
        print('was hung up on', flush=True)
    except ConnectionError:
        print('was hung up on', flush=True)
    except TimeoutError:
        print('still connected', flush=True)
