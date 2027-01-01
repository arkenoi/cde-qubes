# a stand-in for one of the Qubes widgets: a GTK StatusIcon with the widget's icon name, as qui does it
import os, sys
os.environ["GDK_BACKEND"] = "x11"
import gi; gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
i = Gtk.StatusIcon(); i.set_from_icon_name(dict(domains="qui-domains-scalable", devices="qubes-devices", updates="qui-updates", clipboard="qui-clipboard")[sys.argv[1][4:]])
i.set_tooltip_text(sys.argv[1]); Gtk.main()
