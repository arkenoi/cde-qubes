#!/usr/bin/python3
# A pretend UPower on the system bus: one battery, 63 %, in use, 2:10 hours left. As root, in the test container only.
from gi.repository import Gio, GLib
XML = '''<node><interface name="org.freedesktop.UPower.Device">
<property name="IsPresent" type="b" access="read"/><property name="Percentage" type="d" access="read"/><property name="State" type="u" access="read"/>
<property name="TimeToEmpty" type="x" access="read"/><property name="TimeToFull" type="x" access="read"/></interface></node>'''
V = dict(IsPresent=GLib.Variant('b', True), Percentage=GLib.Variant('d', 63.0), State=GLib.Variant('u', 2),
         TimeToEmpty=GLib.Variant('x', 7800), TimeToFull=GLib.Variant('x', 0))
def acquired(bus, name):
    bus.register_object('/org/freedesktop/UPower/devices/DisplayDevice', Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], None, lambda *a: V[a[4]], None)
Gio.bus_own_name(Gio.BusType.SYSTEM, 'org.freedesktop.UPower', Gio.BusNameOwnerFlags.REPLACE, acquired, None, lambda *a: print('no name', flush=True))
GLib.MainLoop().run()
