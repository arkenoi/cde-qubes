"""menu.py gtk3|gtk4: one window with a text field, whose menu menus.sh opens."""
import sys
import gi
gi.require_version('Gtk', {'gtk3': '3.0', 'gtk4': '4.0'}[sys.argv[1]])
from gi.repository import Gtk
if sys.argv[1] == 'gtk4':
    def go(app):
        w = Gtk.ApplicationWindow(application=app, title='menu', default_width=600, default_height=400)
        w.set_child(Gtk.TextView())
        w.present()
    a = Gtk.Application()
    a.connect('activate', go)
    a.run([])
else:
    w = Gtk.Window(title='menu')
    w.set_default_size(600, 400)
    w.add(Gtk.TextView())
    w.show_all()
    Gtk.main()
