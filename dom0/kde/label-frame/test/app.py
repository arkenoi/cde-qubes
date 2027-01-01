"""app.py KIND TITLE: a window as programs in a qube open it. It writes "NAME W H" at each new size.
KIND: gtk3, bar (GTK 3 with a title bar of its own), gtk4 (with a menu open), qt, garbage (talks nonsense after its window is up)"""
import os
import socket
import struct
import sys

kind, title = sys.argv[1:3]
def size(w, h):
    print(title, w, h, flush=True)

if kind in ('gtk3', 'bar'):
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk
    w = Gtk.Window(title=title)
    w.set_default_size(300, 160)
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
elif kind == 'garbage':
    s = socket.socket(socket.AF_UNIX)
    s.connect(os.environ['WAYLAND_DISPLAY'])
    s.sendall(struct.pack('=II', 77, 8 << 16 | 3))      # to an object that doesn't exist
    s.settimeout(10)
    while s.recv(4096):
        pass
    print(title, 'was hung up on', flush=True)
