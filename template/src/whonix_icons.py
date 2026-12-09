#!/usr/bin/python3
"""CDE-style replacements for the Whonix / Kicksecure tools' own icon files.

Whonix's menu entries name their icons by absolute path (/usr/share/icons/icon-pack-dist/
torbrowser.png, ...), so no icon theme can restyle them; setup.sh swaps the files
themselves with dpkg-divert (reversible, survives package upgrades). Drawn like the dom0
CDE icon set: whole pixels, CDE greys, black outlines, light from the top left, small
pure-colour accents only (never a whole icon in a colour, which would read as a qube
label), soft drop shadow down-left on the 48 px menu icons. The sdwdate-gui tray icons
are 22 px (the dom0 tray's icon size, so never scaled), without a shadow and closed by
a black outline (the dom0 tray keys out white that touches a qube icon's edge).

  whonix_icons.py OUTDIR
writes OUTDIR/usr/share/... at the real paths; .ico targets are written as single-image
ICO files. SPDX-License-Identifier: MIT
"""
import math
import os
import sys

from PIL import Image, ImageDraw

G = {'white': '#ffffff', 'g1': '#dedede', 'g2': '#bdbdbd', 'g3': '#adadad', 'g4': '#949494',
     'g5': '#737373', 'g6': '#636363', 'g7': '#424242', 'g8': '#212121', 'black': '#000000',
     'red': '#ff0000', 'green': '#008000', 'lime': '#00ff00', 'blue': '#0000ff',
     'yellow': '#ffff00', 'cyan': '#00ffff', 'magenta': '#ff00ff'}


def rgb(h, a=255):
    h = G.get(h, h)
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), a)


class Icon:
    def __init__(self, size=48):
        self.n = size
        self.im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.mask = Image.new('L', (size, size), 0)
        self.md = ImageDraw.Draw(self.mask)

    def poly(self, pts, fill, outline='black'):
        self.d.polygon(pts, fill=rgb(fill), outline=rgb(outline) if outline else None)
        self.md.polygon(pts, fill=255, outline=255)

    def rect(self, x0, y0, x1, y1, fill, outline='black'):
        self.d.rectangle((x0, y0, x1, y1), fill=rgb(fill), outline=rgb(outline) if outline else None)
        self.md.rectangle((x0, y0, x1, y1), fill=255)

    def ellipse(self, box, fill, outline='black', w=1):
        self.d.ellipse(box, fill=rgb(fill) if fill else None, outline=rgb(outline) if outline else None, width=w)
        self.md.ellipse(box, fill=255)

    def line(self, pts, col, w=1):
        self.d.line(pts, fill=rgb(col), width=w)
        self.md.line(pts, fill=255, width=w)

    def px(self, x, y, col):
        self.d.point((x, y), fill=rgb(col))
        self.md.point((x, y), fill=255)

    def arc(self, box, a0, a1, col, w=1):
        self.d.arc(box, a0, a1, fill=rgb(col), width=w)
        self.md.arc(box, a0, a1, fill=255, width=w)

    def bevel(self, x0, y0, x1, y1, face='g2', light='white', dark='g5', outline='black', depth=1):
        self.rect(x0, y0, x1, y1, face, outline)
        for i in range(1, depth + 1):
            self.d.line((x0 + i, y0 + i, x1 - i, y0 + i), fill=rgb(light))
            self.d.line((x0 + i, y0 + i, x0 + i, y1 - i), fill=rgb(light))
            self.d.line((x0 + i, y1 - i, x1 - i, y1 - i), fill=rgb(dark))
            self.d.line((x1 - i, y0 + i, x1 - i, y1 - i), fill=rgb(dark))

    def sunken(self, x0, y0, x1, y1, face='g5'):
        self.d.rectangle((x0, y0, x1, y1), fill=rgb(face))
        self.d.line((x0, y0, x1, y0), fill=rgb('g7'))
        self.d.line((x0, y0, x0, y1), fill=rgb('g7'))
        self.d.line((x0, y1, x1, y1), fill=rgb('white'))
        self.d.line((x1, y0, x1, y1), fill=rgb('white'))
        self.md.rectangle((x0, y0, x1, y1), fill=255)

    def finish(self, shadow=True, dx=-3, dy=3, alpha=84):
        if not shadow:
            return self.im
        n = self.n
        shifted = Image.new('L', (n, n), 0)
        shifted.paste(self.mask.point(lambda v: alpha if v else 0), (dx, dy))
        sh = Image.new('RGBA', (n, n), (0, 0, 0, 255))
        sh.putalpha(shifted)
        return Image.alpha_composite(sh, self.im)


# ------------------------------------------------------------------ parts
def disc_shade(ic, cx, cy, r, face, light='white', dark='g5'):
    """A raised round face: lit rim top-left, dark rim bottom-right."""
    ic.ellipse((cx - r, cy - r, cx + r, cy + r), face)
    ic.d.arc((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), 135, 315, fill=rgb(dark))
    ic.d.arc((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), 315, 495, fill=rgb(light))


def globe(ic, cx, cy, r):
    """A grey CDE globe: meridians and parallels, lit top-left."""
    ic.ellipse((cx - r, cy - r, cx + r, cy + r), 'g2')
    for k in (0.45, 0.85):                                  # meridians
        a = int(r * k)
        ic.d.ellipse((cx - a, cy - r, cx + a, cy + r), outline=rgb('g5'))
    ic.d.line((cx, cy - r + 1, cx, cy + r - 1), fill=rgb('g5'))
    for f in (-0.5, 0, 0.5):                               # parallels
        y = int(round(cy + f * r))
        half = int(math.sqrt(max(0, r * r - (y - cy) ** 2)))
        ic.d.line((cx - half + 1, y, cx + half - 1, y), fill=rgb('g5'))
    ic.d.arc((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), 160, 290, fill=rgb('white'), width=2)
    ic.d.arc((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), 340, 470, fill=rgb('g5'), width=2)
    ic.d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=rgb('black'))


def _tear(cx, top, s, h, k=1.0, n=48):
    """Points of an onion outline: pointed top at (cx, top), round bottom, height h,
    half width about s (scaled by k)."""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = cx + k * s * 1.3 * math.sin(t) * math.sin(t / 2) ** 1.6
        y = top + h * (1 - math.cos(t)) / 2
        pts.append((round(x), round(y)))
    out = []
    for p in pts:
        if not out or out[-1] != p:
            out.append(p)
    return out


def onion(ic, cx, top, s, face='g1'):
    """An onion: a teardrop with a pointed top, layer lines from tip to root,
    lit left side, and a small green sprout at the tip. s = half width."""
    h = int(s * 2.5)
    out = _tear(cx, top, s, h)
    ic.poly(out, face)
    for k in (0.35, 0.7):                                  # layers
        inner = _tear(cx, top, s, h, k)
        ic.d.line(inner + [inner[0]], fill=rgb('g4'))
    left = [p for p in _tear(cx, top + 1, s, h - 2, 0.9) if p[0] < cx and p[1] < top + h * 0.75]
    if len(left) > 1:
        ic.d.line(left, fill=rgb('white'))
    right = [p for p in _tear(cx, top + 1, s, h - 2, 0.9) if p[0] > cx and p[1] > top + h * 0.45]
    if len(right) > 1:
        ic.d.line(right, fill=rgb('g4'))
    ic.d.line(out + [out[0]], fill=rgb('black'))
    ic.d.line((cx - 2, top + h, cx + 2, top + h), fill=rgb('g5'))          # root
    # sprout
    ic.line([(cx, top), (cx + 1, top - 3)], 'green', 1)
    ic.poly([(cx + 1, top - 3), (cx + 5, top - 6), (cx + 3, top - 1)], 'green')


def crate(ic, x0, y0, x1, y1, label=True):
    """A cardboard-grey package box with open flaps (the Whonix box)."""
    ic.poly([(x0, y0), (x0 - 4, y0 - 5), (x0 + 9, y0 - 5), (x0 + 12, y0)], 'g3')      # left flap
    ic.poly([(x1, y0), (x1 + 3, y0 - 6), (x1 - 10, y0 - 6), (x1 - 13, y0)], 'g4')     # right flap
    ic.bevel(x0, y0, x1, y1, 'g3', 'g1', 'g6', 'black', 1)
    if label:
        mx = (x0 + x1) // 2
        ic.rect(mx - 7, y0 + 6, mx + 7, y0 + 11, 'white')
        for x in range(mx - 5, mx + 6, 2):
            ic.px(x, y0 + 8, 'g5')
            ic.px(x + 1, y0 + 9, 'g5')


def sprout(ic, x, ytop, ybot):
    ic.line([(x, ybot), (x, ytop)], 'green', 2)
    ic.poly([(x + 1, ytop + 4), (x + 9, ytop - 1), (x + 3, ytop + 7)], 'green')
    ic.poly([(x, ytop + 8), (x - 8, ytop + 4), (x - 2, ytop + 11)], 'green')


def padlock(ic, x0, y0, w):
    """CDE padlock (as on the panel's lock button). (x0, y0) = body top-left."""
    h = w * 4 // 5
    ic.arc((x0 + 2, y0 - w + 3, x0 + w - 2, y0 + 5), 180, 360, 'black', 3)
    ic.d.arc((x0 + 3, y0 - w + 4, x0 + w - 3, y0 + 4), 180, 360, fill=rgb('g2'), width=1)
    ic.bevel(x0, y0, x0 + w, y0 + h, 'g3', 'white', 'g5', 'black', 1)
    m = x0 + w // 2
    ic.rect(m - 1, y0 + h // 3, m + 1, y0 + h // 3 + 4, 'black', None)


def clock(ic, cx, cy, r, face='white'):
    disc_shade(ic, cx, cy, r, 'g2')
    ic.ellipse((cx - r + 3, cy - r + 3, cx + r - 3, cy + r - 3), face, 'g6')
    for k in range(12):
        a = k * math.pi / 6
        x, y = cx + (r - 5) * math.cos(a), cy + (r - 5) * math.sin(a)
        ic.px(round(x), round(y), 'black' if k % 3 == 0 else 'g4')
    ic.line([(cx, cy), (cx, cy - r + 6)], 'black', 2 if r > 12 else 1)
    ic.line([(cx, cy), (cx + (r - 8) * 0.8, cy + (r - 8) * 0.45)], 'black', 2 if r > 12 else 1)
    ic.px(cx, cy, 'red')


def bricks(ic, x0, y0, x1, y1):
    """A brick wall in CDE greys (a firewall; grey, so it never reads as a qube colour)."""
    ic.rect(x0, y0, x1, y1, 'g6')
    bh, bw = 5, 10
    for row, y in enumerate(range(y0 + 1, y1, bh)):
        off = 0 if row % 2 == 0 else -bw // 2
        for x in range(x0 + 1 + off, x1, bw):
            a, b = max(x, x0 + 1), min(x + bw - 2, x1 - 1)
            yb = min(y + bh - 2, y1 - 1)
            if b - a < 1 or yb - y < 1:
                continue
            ic.d.rectangle((a, y, b, yb), fill=rgb('g3'))
            ic.d.line((a, y, b, y), fill=rgb('g1'))
            ic.d.line((a, y, a, yb), fill=rgb('g1'))
            ic.d.line((a, yb, b, yb), fill=rgb('g5'))
    ic.d.rectangle((x0, y0, x1, y1), outline=rgb('black'))


def flame(ic, cx, by, s):
    ic.poly([(cx, by - 2 * s), (cx + s // 2, by - s), (cx + s, by - s - 2), (cx + s, by - s // 3),
             (cx + s // 2, by), (cx - s // 2, by), (cx - s, by - s // 3), (cx - s, by - s),
             (cx - s // 2, by - s // 2)], 'red')
    ic.poly([(cx, by - s), (cx + s // 2, by - s // 3), (cx, by - 1), (cx - s // 2, by - s // 3)], 'yellow', None)


def ring_arrow(ic, cx, cy, r, col='lime', w=3, start=200, end=520, head=4):
    """A circular 'refresh' arrow (as on the dom0 Qubes Update icon)."""
    ic.arc((cx - r, cy - r, cx + r, cy + r), start, end, 'black', w + 2)
    ic.d.arc((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), start, end, fill=rgb(col), width=w)
    ic.poly([(cx - r - head, cy - 1), (cx - r + head, cy - 1), (cx - r, cy + head + 1)], col)


def sliders(ic, x0, y0, x1, y1, n=3):
    ic.bevel(x0, y0, x1, y1, 'g2', 'white', 'g5', 'black', 1)
    step = (y1 - y0) // (n + 1)
    for i in range(n):
        y = y0 + step * (i + 1)
        ic.sunken(x0 + 3, y - 1, x1 - 3, y + 1, 'g6')
        x = x0 + 5 + ((i * 7 + 3) % max(1, (x1 - x0 - 10)))
        ic.bevel(x - 2, y - 3, x + 2, y + 3, 'g1', 'white', 'g5', 'black', 1)


def sheet(ic, x0, y0, x1, y1, lines=True):
    ic.bevel(x0, y0, x1, y1, 'white', 'white', 'g3', 'black', 1)
    if lines:
        for y in range(y0 + 5, y1 - 3, 4):
            ic.d.line((x0 + 4, y, x1 - 4, y), fill=rgb('g4'))


def badge_x(ic, cx, cy, r=4):
    ic.ellipse((cx - r, cy - r, cx + r, cy + r), 'red')
    ic.d.line((cx - 2, cy - 2, cx + 2, cy + 2), fill=rgb('white'))
    ic.d.line((cx - 2, cy + 2, cx + 2, cy - 2), fill=rgb('white'))


def check(ic, x, y, col='green'):
    """A bold tick, black-outlined, lower-left corner at (x, y)."""
    pts = [(x, y - 4), (x + 3, y - 1), (x + 9, y - 7), (x + 11, y - 5), (x + 3, y + 3), (x - 2, y - 2)]
    ic.poly(pts, col)


def warn(ic, cx, top, s=10):
    ic.poly([(cx, top), (cx + s // 2 + 1, top + s), (cx - s // 2 - 1, top + s)], 'yellow')
    ic.d.line((cx, top + 3, cx, top + s - 4), fill=rgb('black'))
    ic.px(cx, top + s - 2, 'black')


def stop_sign(ic, cx, cy, r):
    a = r * 5 // 12
    pts = [(cx - a, cy - r), (cx + a, cy - r), (cx + r, cy - a), (cx + r, cy + a),
           (cx + a, cy + r), (cx - a, cy + r), (cx - r, cy + a), (cx - r, cy - a)]
    ic.poly(pts, 'red')
    ic.d.rectangle((cx - r + 3, cy - 1, cx + r - 3, cy + 1), fill=rgb('white'))


# ------------------------------------------------------------------ 48 px menu icons
def i_torbrowser():
    ic = Icon(); globe(ic, 21, 22, 18); onion(ic, 36, 22, 8); return ic.finish()


def i_tbupdate():
    ic = Icon(); globe(ic, 19, 19, 15)
    ic.bevel(22, 37, 46, 45, 'g3', 'g1', 'g6', 'black', 1)
    ic.sunken(25, 40, 43, 42, 'g7')
    ic.poly([(31, 13), (39, 13), (39, 26), (43, 26), (35, 35), (27, 26), (31, 26)], 'yellow')
    return ic.finish()


def i_whonix():
    ic = Icon(); crate(ic, 8, 24, 42, 44); sprout(ic, 25, 6, 23); return ic.finish()


def i_whonixlock():
    ic = Icon(); crate(ic, 4, 20, 34, 40); padlock(ic, 27, 27, 17); return ic.finish()


def i_timesync():
    ic = Icon(); clock(ic, 20, 20, 17)
    sheet(ic, 28, 26, 45, 44, lines=False)
    ic.d.rectangle((29, 27, 44, 30), fill=rgb('red'))
    for y in (33, 37, 41):
        for x in (31, 35, 39):
            ic.d.rectangle((x, y, x + 1, y + 1), fill=rgb('g5'))
    return ic.finish()


def i_restart_tor_gui():           # restart.ico: Restart Tor GUI
    ic = Icon(); onion(ic, 20, 8, 14)
    ic.poly([(38, 2), (32, 15), (37, 15), (33, 27), (44, 11), (39, 11), (43, 2)], 'yellow')
    return ic.finish()


def i_nyx():
    ic = Icon()
    ic.bevel(3, 6, 44, 40, 'g2', 'white', 'g5', 'black', 1)
    ic.sunken(7, 10, 40, 33, 'g8')
    for y in (15, 21, 27):
        ic.d.line((8, y, 39, y), fill=rgb('#3a3a3a'))
    ys = [28, 26, 27, 22, 24, 18, 20, 15, 19, 17, 23, 21]
    ic.d.line([(8 + i * 3, y) for i, y in enumerate(ys)], fill=rgb('lime'))
    ys2 = [31, 30, 29, 30, 27, 28, 25, 27, 26, 29, 28, 26]
    ic.d.line([(8 + i * 3, y) for i, y in enumerate(ys2)], fill=rgb('cyan'))
    ic.rect(8, 35, 12, 37, 'g3')
    ic.d.line((16, 36, 38, 36), fill=rgb('g4'))
    onion(ic, 40, 28, 6)
    return ic.finish()


def i_reload_tor():                # power_restart.ico
    ic = Icon(); onion(ic, 20, 10, 13); ring_arrow(ic, 37, 12, 8); return ic.finish()


def i_reload_firewall():           # quick_restart.ico
    ic = Icon(); bricks(ic, 3, 17, 36, 44); ring_arrow(ic, 37, 12, 8); return ic.finish()


def i_stop_tor():                  # Saki-NuoveXT-2-Actions-stop.ico
    ic = Icon(); onion(ic, 20, 8, 14); stop_sign(ic, 37, 33, 9); return ic.finish()


def i_forum():
    ic = Icon()
    ic.poly([(16, 4), (45, 4), (45, 24), (40, 24), (40, 30), (34, 24), (16, 24)], 'g2')
    ic.d.line((17, 5, 44, 5), fill=rgb('white')); ic.d.line((17, 5, 17, 23), fill=rgb('white'))
    ic.poly([(3, 14), (32, 14), (32, 36), (15, 36), (8, 43), (9, 36), (3, 36)], 'white')
    for y in (20, 25, 30):
        ic.d.line((7, y, 28, y), fill=rgb('g4'))
    return ic.finish()


def i_firewall_user():             # nerolinux.ico: User Firewall Settings
    ic = Icon(); bricks(ic, 3, 4, 34, 34); sliders(ic, 20, 20, 45, 44); return ic.finish()


def i_firewall_global():           # firewall.png: Global Firewall Settings
    ic = Icon(); bricks(ic, 3, 12, 44, 44); flame(ic, 24, 30, 10); return ic.finish()


def i_contribute():
    ic = Icon(); globe(ic, 21, 25, 18)
    cx, cy = 37, 10
    ic.poly([(cx, cy - 9), (cx + 2, cy - 3), (cx + 9, cy - 3), (cx + 3, cy + 1), (cx + 6, cy + 8),
             (cx, cy + 4), (cx - 6, cy + 8), (cx - 3, cy + 1), (cx - 9, cy - 3), (cx - 2, cy - 3)], 'yellow')
    return ic.finish()


def i_donate():
    ic = Icon()
    for i, y in enumerate((38, 33, 28, 23)):
        ic.ellipse((6, y - 4, 32, y + 4), 'g2')
        ic.d.arc((7, y - 3, 31, y + 3), 180, 360, fill=rgb('white'))
        ic.d.line((11, y, 27, y), fill=rgb('g4'))
    # heart
    ic.poly([(36, 30), (27, 20), (27, 14), (30, 11), (33, 11), (36, 14), (39, 11), (42, 11),
             (45, 14), (45, 20)], 'red')
    ic.d.line((29, 14, 30, 13), fill=rgb('white'))
    return ic.finish()


def newspaper(ic):
    ic.bevel(4, 6, 40, 44, 'white', 'white', 'g3', 'black', 1)
    ic.d.rectangle((8, 10, 36, 13), fill=rgb('black'))
    ic.d.rectangle((8, 17, 20, 28), fill=rgb('g4'))
    for y in range(17, 41, 3):
        ic.d.line((23 if y <= 28 else 8, y, 36, y), fill=rgb('g4'))


def i_featureblog():
    ic = Icon(); newspaper(ic); ic.rect(30, 30, 46, 46, 'g2'); ic.d.line((31, 31, 45, 31), fill=rgb('white'))
    cx, cy = 38, 38
    ic.poly([(cx, cy - 6), (cx + 2, cy - 2), (cx + 6, cy - 2), (cx + 3, cy + 1), (cx + 4, cy + 6),
             (cx, cy + 3), (cx - 4, cy + 6), (cx - 3, cy + 1), (cx - 6, cy - 2), (cx - 2, cy - 2)], 'yellow')
    return ic.finish()


def i_importantblog():
    ic = Icon(); newspaper(ic); warn(ic, 37, 28, 16); return ic.finish()


def tools(ic):
    # screwdriver (back), wrench (front), crossed
    ic.poly([(9, 39), (28, 20), (31, 23), (12, 42)], 'g2')
    ic.poly([(28, 20), (38, 6), (44, 4), (42, 10), (31, 23)], 'red')
    ic.d.line((29, 20, 39, 7), fill=rgb('#ff8080'))
    # wrench
    ic.poly([(34, 41), (16, 19), (19, 16), (41, 34), (44, 38), (41, 44), (37, 44)], 'g3')
    ic.d.line((17, 18, 19, 17), fill=rgb('white'))
    ic.ellipse((5, 5, 21, 21), 'g3')
    ic.d.arc((6, 6, 20, 20), 135, 315, fill=rgb('white'))
    ic.poly([(9, 3), (15, 9), (13, 15), (7, 15), (3, 9)], 'g1', None)    # jaw opening (cut out below)
    ic.d.polygon([(10, 4), (14, 9), (12, 13), (8, 13), (5, 9)], fill=(0, 0, 0, 0))
    ic.md.polygon([(10, 4), (14, 9), (12, 13), (8, 13), (5, 9)], fill=0)
    ic.d.line([(10, 4), (5, 9), (8, 13), (12, 13), (14, 9)], fill=rgb('black'))


def i_tools():                     # advancedsettings.ico
    ic = Icon(); tools(ic); return ic.finish()


def i_tor_control_panel():         # onion64.png
    ic = Icon(); onion(ic, 18, 6, 14); sliders(ic, 26, 24, 46, 46, 3); return ic.finish()


# ------------------------------------------------------------------ 22 px tray icons (sdwdate-gui)
def t_clock(state):
    ic = Icon(22)
    ic.ellipse((1, 1, 20, 20), 'g2')
    ic.d.arc((2, 2, 19, 19), 135, 315, fill=rgb('white'))
    ic.d.arc((2, 2, 19, 19), 315, 495, fill=rgb('g5'))
    ic.ellipse((4, 4, 17, 17), 'white', 'g6')
    for (x, y) in ((10, 5), (16, 10), (10, 16), (5, 10)):
        ic.px(x, y, 'black')
    ic.d.line((10, 10, 10, 6), fill=rgb('black'))
    ic.d.line((10, 10, 13, 12), fill=rgb('black'))
    if state == 'success':
        ic.poly([(12, 15), (14, 17), (19, 12), (21, 14), (14, 21), (10, 17)], 'green')
    elif state == 'wait':
        ic.ellipse((13, 13, 21, 21), 'yellow')
        for x in (15, 17, 19):
            ic.px(x, 17, 'black')
    elif state == 'stopped':
        ic.rect(12, 12, 21, 21, 'red')
        for i in range(6):
            ic.px(14 + i, 14 + i, 'white'); ic.px(19 - i, 14 + i, 'white')
    return ic.finish(shadow=False)


def t_onion(state):
    ic = Icon(22)
    onion(ic, 8, 3, 6)
    if state == 'ok':
        ic.poly([(12, 15), (14, 17), (19, 12), (21, 14), (14, 21), (10, 17)], 'green')
    else:
        ic.poly([(16, 10), (21, 20), (11, 20)], 'yellow')
        ic.d.line((16, 13, 16, 17), fill=rgb('black')); ic.px(16, 19, 'black')
    return ic.finish(shadow=False)


def t_error():
    ic = Icon(22)
    ic.ellipse((1, 1, 20, 20), 'g2')
    ic.d.arc((2, 2, 19, 19), 135, 315, fill=rgb('white'))
    ic.d.arc((2, 2, 19, 19), 315, 495, fill=rgb('g5'))
    ic.rect(6, 6, 15, 15, 'red')
    for i in range(6):
        ic.px(8 + i, 8 + i, 'white'); ic.px(13 - i, 8 + i, 'white')
    return ic.finish(shadow=False)


# ------------------------------------------------------------------ 16 px menu-item icons (sdwdate-gui)
def m_log():
    ic = Icon(16); ic.bevel(2, 1, 13, 14, 'white', 'white', 'g3')
    for y in (4, 7, 10):
        ic.d.line((4, y, 11, y), fill=rgb('g5'))
    return ic.finish(shadow=False)


def m_restart():
    ic = Icon(16)
    ic.arc((2, 2, 13, 13), 200, 520, 'black', 4)
    ic.d.arc((3, 3, 12, 12), 200, 520, fill=rgb('lime'), width=2)
    ic.poly([(0, 7), (5, 7), (2, 11)], 'lime')
    return ic.finish(shadow=False)


def m_stop():
    ic = Icon(16); ic.rect(2, 2, 13, 13, 'g2'); ic.d.line((3, 3, 12, 3), fill=rgb('white'))
    ic.d.line((3, 3, 3, 12), fill=rgb('white')); ic.rect(5, 5, 10, 10, 'red')
    return ic.finish(shadow=False)


def m_exit():
    ic = Icon(16)
    ic.rect(1, 1, 9, 14, 'g4'); ic.d.line((2, 2, 8, 2), fill=rgb('g2')); ic.px(7, 8, 'yellow')
    ic.poly([(9, 5), (12, 5), (12, 2), (15, 7), (12, 12), (12, 9), (9, 9)], 'yellow')
    return ic.finish(shadow=False)


# ------------------------------------------------------------------ targets
IPD = '/usr/share/icons/icon-pack-dist/'
SDW = '/usr/share/sdwdate-gui/icons/'
#: target path -> drawing (or 'file:<name>' = a CDE icon from src/cde-icons, as on the dom0 panel)
TARGETS = {
    IPD + 'torbrowser.png': i_torbrowser,                      # Tor Browser
    IPD + 'tbupdate.ico': i_tbupdate,                          # Tor Browser Downloader
    IPD + 'whonix.png': i_whonix,                              # System Check, Setup Wizard
    IPD + 'whonixlock.png': i_whonixlock,                      # Repository
    IPD + 'timesync.ico': i_timesync,                          # sdwdate-gui
    IPD + 'restart.ico': i_restart_tor_gui,                    # Restart Tor GUI
    IPD + 'nyx.ico': i_nyx,                                    # Nyx (gateway)
    IPD + 'power_restart.ico': i_reload_tor,                   # Reload Tor (gateway)
    IPD + 'quick_restart.ico': i_reload_firewall,              # Reload Firewall
    IPD + 'Saki-NuoveXT-2-Actions-stop.ico': i_stop_tor,       # Stop Tor (gateway)
    IPD + 'text_x_makefile.ico': 'file:cdemotif-text-editor.png',          # Tor User Config / Examples
    IPD + 'readme.ico': 'file:cdemotif-help.png',                          # Documentation
    IPD + 'forum.ico': i_forum,                                # Forum
    IPD + 'nerolinux.ico': i_firewall_user,                    # User Firewall Settings
    IPD + 'firewall.png': i_firewall_global,                   # Global Firewall Settings
    IPD + 'contribute.png': i_contribute,
    IPD + 'donate.png': i_donate,
    IPD + 'featureblog.ico': i_featureblog,
    IPD + 'importantblog.png': i_importantblog,                # Blog, Telegram News
    IPD + 'advancedsettings.ico': i_tools,
    '/usr/share/anon-connection-wizard/advancedsettings.ico': i_tools,   # Anon Connection Wizard
    '/usr/share/tor-control-panel/onion64.png': i_tor_control_panel,     # Tor Control Panel
    SDW + 'sdwdate-success.png': lambda: t_clock('success'),   # tray
    SDW + 'sdwdate-wait.png': lambda: t_clock('wait'),
    SDW + 'sdwdate-stopped.png': lambda: t_clock('stopped'),
    SDW + 'tor-ok.png': lambda: t_onion('ok'),
    SDW + 'tor-warning.png': lambda: t_onion('warning'),
    SDW + 'error.png': t_error,
    SDW + 'advancedsettings.ico': i_tools,                     # tray menu items
    SDW + 'sdwdate-log.png': m_log,
    SDW + 'restart-sdwdate.png': m_restart,
    SDW + 'stop-sdwdate.png': m_stop,
    SDW + 'application-exit.png': m_exit,
}


HERE = os.path.dirname(os.path.abspath(__file__))


def render(target):
    f = TARGETS[target]
    if isinstance(f, str):
        return Image.open(os.path.join(HERE, 'cde-icons', f.split(':', 1)[1])).convert('RGBA')
    return f()


def write_all(outdir):
    for t in TARGETS:
        im = render(t)
        p = os.path.join(outdir, t.lstrip('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if p.endswith('.ico'):
            im.save(p, format='ICO', sizes=[im.size])     # one image: Qubes' icon fetch reads one frame
        else:
            im.save(p, format='PNG')
    return len(TARGETS)


if __name__ == '__main__':
    print(write_all(sys.argv[1]), 'files')
