"""between.py: one window that does what it reads, a line at a time, and says which keys it hears of.
copy TEXT | long BYTES | picture | stuck: has that in the clipboard; paste: says what it finds there"""
import sys
import time
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk


def say(*a):
    print(*a, flush=True)


def do(channel, _):
    what, _, t = sys.stdin.readline().rstrip('\n').partition(' ')
    c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    if what == 'copy':
        c.set_text(t, -1)
    elif what == 'long':
        c.set_text('x' * int(t), -1)
    elif what == 'picture':
        c.set_image(GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 9, 9))
    elif what == 'stuck':       # a program that doesn't answer
        w.stuck = True
        c.set_text('late', -1)
        GLib.timeout_add(300, lambda: time.sleep(11))
    elif what == 'paste':
        c.request_text(lambda _, s: say('pasted', repr(s) if s is None or len(s) < 99 else len(s)))
        return True
    say('done', what)
    return bool(what)


w = Gtk.Window(title='between')
w.set_default_size(200, 100)
w.connect('key-press-event', lambda _, e: say('press', Gdk.keyval_name(e.keyval)))
w.connect('key-release-event', lambda _, e: say('release', Gdk.keyval_name(e.keyval)))
w.show_all()
GLib.io_add_watch(0, GLib.IO_IN, do)
Gtk.main()
