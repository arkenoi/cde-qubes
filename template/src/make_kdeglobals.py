#!/usr/bin/python3
"""Write payload/share/xdg/kdeglobals: the CDE look for Qt 5 and Qt 6 apps on templates
without Qt 6's GTK plugin (Whonix 18, Debian without qt6-gtk-platformtheme).

Every Qt 5 and Qt 6 build has a built-in "kde" platform theme that, with
QT_QPA_PLATFORMTHEME=kde and KDE_SESSION_VERSION set, reads colours, font, icon theme
and widget style from kdeglobals in the XDG config dirs; no plugin or KDE needed.
Colours from payload/share/qt-palette.json (system palette; text fields and lists in
the slate of its TextLineEdit/ItemView palettes, as in the GTK theme).
  make_kdeglobals.py PALETTE_JSON OUT
SPDX-License-Identifier: MIT
"""
import json
import os
import sys


def colour(pals, pal, role):
    for e in pals[pal][role]:
        if e['ColorGroup'] in ('All', 'Normal', 'Active') and e['ColorScheme'] == 'Unknown':
            h = e['SourceData']['FixedBrush']['Color'].lstrip('#')
            return '%d,%d,%d' % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    raise KeyError((pal, role))


def main(src, out):
    p = json.load(open(src))['QtGtk3Palettes']
    S, V = 'SystemPalette', 'ItemViewPalette'
    sec = {
        'Colors:Window': [('BackgroundNormal', S, 'Window'), ('ForegroundNormal', S, 'WindowText')],
        'Colors:Button': [('BackgroundNormal', S, 'Button'), ('ForegroundNormal', S, 'ButtonText')],
        'Colors:View': [('BackgroundNormal', V, 'Base'), ('BackgroundAlternate', V, 'AlternateBase'),
                        ('ForegroundNormal', V, 'Text')],
        'Colors:Selection': [('BackgroundNormal', S, 'Highlight'), ('ForegroundNormal', S, 'HighlightedText')],
        'Colors:Tooltip': [('BackgroundNormal', S, 'ToolTipBase'), ('ForegroundNormal', S, 'ToolTipText')],
    }
    lines = ['# CDE look for Qt apps via Qt\'s built-in KDE theme (cde-qubes template installer)']
    for name, keys in sec.items():
        lines += ['', '[%s]' % name] + ['%s=%s' % (k, colour(p, pal, r)) for k, pal, r in keys]
        if name == 'Colors:View':      # links sit on the slate views here: light teal, readable
            lines += ['ForegroundLink=150,210,226', 'ForegroundVisited=198,178,168']
    # point size, not pixels: apps that scale fonts (pointSize() * 1.5) break on a pixel size
    lines += ['', '[General]', 'font=Charis SIL,10,-1,5,50,0,0,0,0,0',
              '', '[Icons]', 'Theme=NsCDE', '', '[KDE]', 'widgetStyle=Windows', 'SingleClick=false', '']
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w') as f:
        f.write('\n'.join(lines))


if __name__ == '__main__':
    main(*sys.argv[1:3])
