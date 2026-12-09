#!/usr/bin/env python3
"""Turn the top Xfce panel in dom0 into a small CDE "tray box" (top-right corner).

  traybox.py apply      keep only tray-like plugins (tray, status icons, sound,
                        power, notifications, clock) on the top panel and snap it
                        to the top-right corner as a compact box
  traybox.py show       print what apply would keep / drop
  traybox.py notray     the CDE panel is the tray: take the tray plugins off every
                        Xfce panel (so none of them grabs the tray icons at login);
                        with a single panel also auto-hide it and print "quit"
                        (the CDE panel's autostart then quits xfce4-panel)
  traybox.py restore FILE.xml
                        replace the whole xfce4-panel config with a saved
                        xfconf channel file (quit the panel first)

The other plugins' settings stay in xfconf, so restoring the saved
xfce4-panel.xml (uninstall-dom0.sh does that) brings the full panel back.
SPDX-License-Identifier: MIT
"""
import re
import subprocess
import sys

CH = "xfce4-panel"
KEEP = {"systray", "statusnotifier", "notification-plugin", "pulseaudio",
        "power-manager-plugin", "clock", "datetime", "separator"}
TOP = {2, 6, 9, 11}        # snap positions NE, NW, NC, N (xfce4-panel enum)


def q(*args):
    r = subprocess.run(["xfconf-query", "-c", CH, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def array(prop):
    out = q("-p", prop)
    if not out:
        return []
    # "Value is an array with N items:\n\n1\n2\n..."
    return [int(x) for x in out.splitlines() if x.strip().lstrip("-").isdigit()]


def top_panel():
    for pid in array("/panels"):
        pos = q("-p", f"/panels/panel-{pid}/position") or ""
        m = re.match(r"p=(\d+);", pos)
        mode = q("-p", f"/panels/panel-{pid}/mode") or "0"
        if m and int(m.group(1)) in TOP and mode == "0":
            return pid
    ids = array("/panels")
    return ids[0] if ids else None


def plan(pid):
    keep, drop = [], []
    for plug in array(f"/panels/panel-{pid}/plugin-ids"):
        kind = q("-p", f"/plugins/plugin-{plug}") or "?"
        (keep if kind in KEEP else drop).append((plug, kind))
    # no separators at the ends or doubled up
    cleaned = []
    for p in keep:
        if p[1] == "separator" and (not cleaned or cleaned[-1][1] == "separator"):
            continue
        cleaned.append(p)
    while cleaned and cleaned[-1][1] == "separator":
        cleaned.pop()
    return cleaned, drop


XFTYPES = {"int": "int", "uint": "uint", "bool": "bool", "string": "string",
           "double": "double", "float": "double", "int64": "int64", "uint64": "uint64"}


def restore(xml_path):
    """Reset the channel and replay every property from a saved channel file.
    Goes through xfconfd, so there is no race with the daemon saving its state."""
    import xml.etree.ElementTree as ET
    root = ET.parse(xml_path).getroot()
    sets = []

    def walk(node, path):
        for p in node.findall("property"):
            full = f"{path}/{p.get('name')}"
            t = p.get("type")
            if t == "array":
                args = ["-p", full, "-n", "-a"]
                for v in p.findall("value"):
                    args += ["-t", XFTYPES.get(v.get("type"), "string"), "-s", v.get("value", "")]
                if len(args) > 4:
                    sets.append(args)
            elif t in XFTYPES:
                sets.append(["-p", full, "-n", "-t", XFTYPES[t], "-s", p.get("value", "")])
            walk(p, full)
    walk(root, "")
    subprocess.run(["xfconf-query", "-c", CH, "-p", "/", "-r", "-R"], capture_output=True)
    failed = [a[1] for a in sets if q(*a) is None]
    print(f"restored {len(sets) - len(failed)} panel settings" + (f", failed: {failed}" if failed else ""))


TRAYS = {"systray", "statusnotifier"}


def notray():
    panels = array("/panels")
    had_power = False
    for pid in panels:
        ids = array(f"/panels/panel-{pid}/plugin-ids")
        kinds = {plug: (q("-p", f"/plugins/plugin-{plug}") or "?") for plug in ids}
        had_power |= "power-manager-plugin" in kinds.values()
        keep = [plug for plug in ids if kinds[plug] not in TRAYS]
        if keep != ids:
            if keep:
                args = ["-p", f"/panels/panel-{pid}/plugin-ids", "-n", "-a"]
                for plug in keep:
                    args += ["-t", "int", "-s", str(plug)]
                q(*args)
            else:
                q("-p", f"/panels/panel-{pid}/plugin-ids", "-r")
    if len(panels) == 1:
        # it gets quit at login; hide it meanwhile so it doesn't flash
        q("-p", f"/panels/panel-{panels[0]}/autohide-behavior", "-n", "-t", "uint", "-s", "2")
    print(("quit" if len(panels) == 1 else "keep") + (" power" if had_power else ""))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "restore":
        restore(sys.argv[2])
        return
    if cmd == "notray":
        notray()
        return
    pid = top_panel()
    if pid is None:
        sys.exit("no Xfce panel found")
    keep, drop = plan(pid)
    if cmd == "show":
        print(f"panel-{pid}: keep {[k for _, k in keep]}, drop {[k for _, k in drop]}")
        return
    if not any(k in ("systray", "statusnotifier") for _, k in keep):
        sys.exit(f"panel-{pid} has no tray plugin; leaving it alone")
    args = ["-p", f"/panels/panel-{pid}/plugin-ids", "-n", "-a"]
    for plug, _ in keep:
        args += ["-t", "int", "-s", str(plug)]
    q(*args)
    font = sys.argv[2] if len(sys.argv) > 2 else (subprocess.run(
        ["xfconf-query", "-c", "xsettings", "-p", "/Gtk/FontName"],
        capture_output=True, text=True).stdout.strip() or "Sans 10")
    for plug, kind in keep:
        if kind == "clock":         # clock has its own font settings; use the desktop font
            for f in ("digital-time-font", "digital-date-font"):
                q("-p", f"/plugins/plugin-{plug}/{f}", "-n", "-t", "string", "-s", font)
        if kind == "separator":     # an expanding separator would stretch the box
            q("-p", f"/plugins/plugin-{plug}/expand", "-n", "-t", "bool", "-s", "false")
            q("-p", f"/plugins/plugin-{plug}/style", "-n", "-t", "uint", "-s", "1")
    p = f"/panels/panel-{pid}"
    q("-p", f"{p}/position", "-n", "-t", "string", "-s", "p=2;x=0;y=0")   # top-right
    q("-p", f"{p}/position-locked", "-n", "-t", "bool", "-s", "true")
    q("-p", f"{p}/mode", "-n", "-t", "uint", "-s", "0")
    q("-p", f"{p}/length", "-n", "-t", "uint", "-s", "1")
    q("-p", f"{p}/length-adjust", "-n", "-t", "bool", "-s", "true")
    q("-p", f"{p}/size", "-n", "-t", "uint", "-s", "30")
    q("-p", f"{p}/icon-size", "-n", "-t", "uint", "-s", "18")
    q("-p", f"{p}/autohide-behavior", "-n", "-t", "uint", "-s", "0")
    q("-p", f"{p}/disable-struts", "-n", "-t", "bool", "-s", "false")
    q("-p", f"{p}/background-style", "-n", "-t", "uint", "-s", "0")
    print(f"panel-{pid} is now the tray box: {', '.join(k for _, k in keep)}")


if __name__ == "__main__":
    main()
