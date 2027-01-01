#!/usr/bin/python3
"""CDE-style 22x22 tray icons for Liteqube's lq-tray: WiFi, cable, Tor, VPN and sound. Same palette and light (top left, black outline,
no anti-aliasing) as cde-tray-icons.py in arkenoi/cde-qubes, whose drawing helpers it uses.

    python3 -I liteqube-tray-icons.py CDE-TRAY-ICONS.PY OUTDIR    writes OUTDIR/NAME.xpm for lq-tray's `pictures=`

The files: 22x22, one character a pixel, colours only as #rrggbb or None.
State is shown by shape as well as by colour: a red cross is "not working", a question mark "no answer yet".
SPDX-License-Identifier: MIT"""
import importlib.util
import math
import os
import sys

spec = importlib.util.spec_from_file_location("cti", sys.argv[1])
cti = importlib.util.module_from_spec(spec); spec.loader.exec_module(cti)
Tiny = cti.Tiny


def put(t, cells):
    """cells {(x, y): colour}, with a black outline around them"""
    for (x, y) in cells:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y + dy) not in cells and 0 <= x + dx < 22 and 0 <= y + dy < 22:
                t.px(x + dx, y + dy, 'black')
    for (x, y), c in cells.items():
        t.px(x, y, c)


def cross(t):
    """the small red cross of 'off', bottom right"""
    cells = {}
    for i in range(6):
        for w in (0, 1):
            cells[(14 + i + w, 15 + i)] = 'red'
            cells[(19 - i + w, 15 + i)] = 'red'
    put(t, cells)


def question(t):
    """the small question mark of 'no answer yet', bottom right"""
    rows = (' ### ', '## ##', '   ##', '  ## ', '     ', '  ## ')
    put(t, {(15 + x, 15 + y): 'white' for y, row in enumerate(rows) for x, c in enumerate(row) if c == '#'})
    return t


def wifi(bars, light, lit=('white', 'g2')):
    """a light and three arcs; `bars` (0 to 3) arcs are lit, in the two colours `lit`"""
    t = Tiny()
    cells = {}
    for y in range(22):
        for x in range(22):
            dx, dy = x - 10.5, 18.5 - y
            r = math.hypot(dx, dy)
            if dy < abs(dx) * 0.95:
                continue
            for bar, inner in ((1, 4.6), (2, 8.8), (3, 13.0)):
                if inner <= r < inner + 2.7:
                    far = r > inner + 1.3
                    cells[(x, y)] = lit[not far] if bar <= bars else ('g5' if far else 'g6')
    put(t, cells)
    lamp = {(x, y): light for x in range(9, 13) for y in range(17, 21) if (x, y) not in ((9, 17), (12, 17), (9, 20), (12, 20))}
    put(t, lamp)
    t.px(10, 18, 'white' if light != 'g5' else 'g3')
    return t


def socket():
    """a network socket for a cable, its contacts lit: the cable carries the connection"""
    t = Tiny()
    cells = {(x, y): 'white' if (x == 1 or y == 2) and x < 20 and y < 19 else 'g5' if x == 20 or y == 19 else 'g2' for x in range(1, 21) for y in range(2, 20)}
    put(t, cells)
    t.pts([(0, 1), (21, 1), (0, 20), (21, 20)], 'black')
    for x0, x1, y0, y1 in ((4, 18, 5, 13), (7, 15, 13, 15), (9, 13, 15, 17)):
        t.pts([(x, y) for x in range(x0, x1) for y in range(y0, y1)], 'black')
    t.pts([(x, y) for x in (6, 9, 12, 15) for y in range(6, 10)], 'lime')
    return t


def onion(filled, sprout=True):
    """an onion, purple from below up to `filled` (0 to 1), grey above"""
    half = {2: 1, 3: 1, 4: 1, 5: 2, 6: 3, 7: 5, 8: 6, 9: 7, 10: 8, 11: 8, 12: 9, 13: 9, 14: 9, 15: 9, 16: 8, 17: 8, 18: 7, 19: 5, 20: 3}
    t = Tiny()
    cells = {}
    level = 20.5 - filled * 15.5
    for y, h in half.items():
        for x in range(11 - h, 11 + h):
            u = (x + .5 - 11) / h
            if y <= 4:
                c = 'lime' if x < 11 else 'green'
                if not sprout:
                    c = 'g3' if x < 11 else 'g5'
            else:
                shade = 0 if u < -.55 else 1 if u < .45 else 2
                c = (('#d9a6f0', '#a050c8', '#6a2c8c') if y > level else ('g1', 'g3', 'g5'))[shade]
                if y > 8 and min(abs(u + .55), abs(u - .45)) < .5 / h * 1.01:      # the skins
                    c = ('#5a2478' if y > level else 'g6')
            cells[(x, y)] = c
    put(t, cells)
    return t


def off(t):
    cross(t)
    return t


def padlock(closed, body):
    """a padlock; `body` is its light, middle and dark colour"""
    t = Tiny()
    cells = {}
    up = 0 if closed else -2
    for y in range(3 + up, 11):
        for x in range(5, 17):
            dx, dy = x - 10.5, (8 + up) - y
            r = math.hypot(dx, max(dy, 0))
            if 3.0 <= r < 5.6 and not (not closed and dx > 0 and y > 8 + up):
                cells[(x, y)] = ('white' if dx < -4 else 'g2' if dx < 0 else 'g3' if dx < 4 else 'g5')
    put(t, cells)
    light, middle, dark = body
    cells = {}
    for y in range(11, 21):
        for x in range(4, 18):
            cells[(x, y)] = light if x == 4 or y == 11 else dark if x == 17 or y == 20 else middle
    put(t, cells)
    t.pts([(10, 14), (11, 14), (10, 15), (11, 15), (10, 16), (11, 16), (10, 17), (11, 17), (9, 14), (12, 14), (9, 15), (12, 15)], 'black')
    return t


GOLD = ('#fff6a0', '#e8c020', '#94740c')
GREY = ('g1', 'g3', 'g5')


def speaker(bars, body=('white', 'g2', 'g4')):
    """a loudspeaker and three arcs; `bars` arcs are lit, None leaves the arcs out"""
    t = Tiny()
    light, middle, dark = body
    cells = {}
    for x in range(1, 11):
        h = 3 if x < 5 else x - 1
        for y in range(11 - h, 11 + h):
            cells[(x, y)] = light if y < 11 - h + 1 + (x > 4) or x == 1 else dark if y >= 11 + h - 1 - (x > 4) else middle
    put(t, cells)
    for y in range(8, 14):
        t.px(5, y, 'g6')                                             # where the cone begins
    if bars is not None:
        cells = {}
        for y in range(22):
            for x in range(12, 22):
                dx, dy = x - 7.5, y - 10.5
                r = math.hypot(dx, dy)
                for bar, inner in ((1, 4.9), (2, 8.2), (3, 11.5)):
                    if inner <= r < inner + 2.1 and abs(dy) <= dx * 0.85:
                        cells[(x, y)] = ('white' if dy < 0 else 'g2') if bar <= bars else ('g5' if dy < 0 else 'g6')
        put(t, cells)
    return t


ICONS = {
    'wifi-unknown': lambda: question(wifi(0, 'g5')),
    'wifi-off': lambda: off(wifi(0, 'g5')),
    'wifi-down': lambda: wifi(0, 'g5'),
    'wifi-connecting': lambda: wifi(1, 'yellow', ('yellow', '#c8b400')),
    'wifi-0': lambda: wifi(3, 'lime', ('#58c858', 'green')),        # connected, level not known
    'wifi-1': lambda: wifi(0, 'lime'),
    'wifi-2': lambda: wifi(1, 'lime'),
    'wifi-3': lambda: wifi(2, 'lime'),
    'wifi-4': lambda: wifi(3, 'lime'),
    'wired': socket,
    'tor-unknown': lambda: question(onion(0, False)),
    'tor-inactive': lambda: onion(0, False),                        # its qube is off
    'tor-down': lambda: off(onion(0, False)),
    'tor-connecting': lambda: onion(.5),
    'tor-up': lambda: onion(1),
    'vpn-unknown': lambda: question(padlock(False, GREY)),
    'vpn-down': lambda: off(padlock(False, GREY)),
    'vpn-connecting': lambda: padlock(False, GOLD),
    'vpn-up': lambda: padlock(True, GOLD),
    'sound-unknown': lambda: question(speaker(None, GREY)),
    'sound-muted': lambda: off(speaker(None)),
    'sound-0': lambda: speaker(0),
    'sound-1': lambda: speaker(1),
    'sound-2': lambda: speaker(2),
    'sound-3': lambda: speaker(3),
}


def xpm(name, im):
    assert im.size == (22, 22) and {a for _, a in im.getchannel('A').getcolors()} <= {0, 255}
    chars = {}
    rows = []
    for y in range(22):
        row = ''
        for x in range(22):
            r, g, b, a = im.getpixel((x, y))
            colour = f'#{r:02x}{g:02x}{b:02x}' if a else 'None'
            row += chars.setdefault(colour, ' ' if not a else '.+@#$%&*=-;>,)!~{]^/(_:<[}|1234567890'[len(chars)])
        rows.append(row)
    lines = [f'22 22 {len(chars)} 1'] + [f'{c} c {colour}' for colour, c in chars.items()] + rows
    return f'/* XPM */\nstatic char *{name.replace("-", "_")}[] = {{\n' + ',\n'.join(f'"{l}"' for l in lines) + '\n};\n'


if __name__ == '__main__':
    os.makedirs(sys.argv[2], exist_ok=True)
    for name, draw in ICONS.items():
        with open(f'{sys.argv[2]}/{name}.xpm', 'w') as f:
            f.write(xpm(name, draw().finish()))
