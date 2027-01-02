"""copy.py KIND copy|paste TEXT: one window; copies TEXT to both clipboards, or writes down what it can paste from each. KIND: gtk3, qt"""
import sys
kind, what, t = sys.argv[1:4]
if kind == 'gtk3':
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    from gi.repository import Gdk, GLib, Gtk
    w = Gtk.Window(title='copy')
    w.set_default_size(200, 100)
    w.show_all()
    c = [Gtk.Clipboard.get(x) for x in (Gdk.SELECTION_CLIPBOARD, Gdk.SELECTION_PRIMARY)]
    done = []
    def go():
        if done:
            return
        done.append(1)
        if what == 'copy':
            for x, n in zip(c, ('copied', 'marked')):
                x.set_text(t + ' ' + n, -1)
        else:       # one after the other
            c[0].request_text(lambda _, s: (print('copied', repr(s), flush=True), c[1].request_text(lambda _, s: print('marked', repr(s), flush=True))))
    w.add_events(Gdk.EventMask.ALL_EVENTS_MASK)
    w.connect('button-press-event', lambda *_: go())
    Gtk.main()
else:
    from PyQt6.QtGui import QClipboard
    from PyQt6.QtWidgets import QApplication, QWidget
    a = QApplication([])
    c = a.clipboard()
    class W(QWidget):
        def mousePressEvent(self, _):
            for m, n in ((QClipboard.Mode.Clipboard, 'copied'), (QClipboard.Mode.Selection, 'marked')):
                if what == 'copy':
                    c.setText(t + ' ' + n, m)
                else:
                    print(n, repr(c.text(m)), flush=True)
    w = W()
    w.resize(200, 100)
    w.show()
    a.exec()
