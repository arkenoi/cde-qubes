"""CDE-style 22x22 tray icons for the Qubes widgets (qui-*), drawn pixel by pixel in the
CDE icon palette like the 48x48 set (cdeicons.py): lit from the top left, black outline,
soft drop shadow down-left, no anti-aliasing. 22x22 is the CDE panel tray's icon size.

They replace the widgets' own icons by name (the widgets ask GTK's icon theme for
'qui-domains-scalable', 'qubes-devices', ...), so the names are the upstream ones.

    python3 cde-tray-icons.py OUTDIR   writes OUTDIR/{22x22,24x24,48x48}/NAME.png
                                        and OUTDIR/scalable/NAME.svg
SPDX-License-Identifier: MIT"""
import os
import sys

from PIL import Image, ImageDraw

G = {  # the CDE icon palette (as in cde-icons.py)
    'white': '#ffffff', 'g1': '#dedede', 'g2': '#bdbdbd', 'g3': '#adadad', 'g4': '#949494',
    'g5': '#737373', 'g6': '#636363', 'g7': '#424242', 'g8': '#212121', 'black': '#000000',
    'red': '#ff0000', 'green': '#008000', 'lime': '#00ff00', 'blue': '#0000ff', 'yellow': '#ffff00',
}


def hexrgb(h, a=255):
    h = G.get(h, h)
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), a)

S = 22


class Tiny:
    def __init__(self, size=S):
        self.n = size
        self.im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.mask = Image.new('L', (size, size), 0)
        self.md = ImageDraw.Draw(self.mask)

    def poly(self, pts, fill, outline='black'):
        self.d.polygon(pts, fill=hexrgb(fill), outline=hexrgb(outline) if outline else None)
        self.md.polygon(pts, fill=255, outline=255)

    def rect(self, x0, y0, x1, y1, fill, outline='black'):
        self.d.rectangle((x0, y0, x1, y1), fill=hexrgb(fill), outline=hexrgb(outline) if outline else None)
        self.md.rectangle((x0, y0, x1, y1), fill=255)

    def line(self, pts, col, shadow=True):
        self.d.line(pts, fill=hexrgb(col), width=1)
        if shadow:
            self.md.line(pts, fill=255, width=1)

    def px(self, x, y, col, shadow=False):
        self.d.point((x, y), fill=hexrgb(col))
        if shadow:
            self.md.point((x, y), fill=255)

    def pts(self, pts, col, shadow=False):
        for x, y in pts:
            self.px(x, y, col, shadow)

    def bevel(self, x0, y0, x1, y1, face='g2', light='white', dark='g5', outline='black'):
        self.rect(x0, y0, x1, y1, face, outline)
        self.line((x0 + 1, y0 + 1, x1 - 1, y0 + 1), light, False)
        self.line((x0 + 1, y0 + 1, x0 + 1, y1 - 1), light, False)
        self.line((x0 + 1, y1 - 1, x1 - 1, y1 - 1), dark, False)
        self.line((x1 - 1, y0 + 1, x1 - 1, y1 - 1), dark, False)

    def finish(self, dx=-2, dy=2, alpha=84):
        n = self.n
        shifted = Image.new('L', (n, n), 0)
        shifted.paste(self.mask.point(lambda v: alpha if v else 0), (dx, dy))
        sh = Image.new('RGBA', (n, n), (0, 0, 0, 255))
        sh.putalpha(shifted)
        return Image.alpha_composite(sh, self.im)


def cube(t, cx, top, s, top_c='g1', left_c='g2', right_c='g5'):
    h = s // 2
    T, L, R, C = (cx, top), (cx - s, top + h), (cx + s, top + h), (cx, top + 2 * h)
    L2, R2, B = (cx - s, top + h + s), (cx + s, top + h + s), (cx, top + 2 * h + s)
    t.poly([T, R, C, L], top_c)
    t.poly([L, C, B, L2], left_c)
    t.poly([C, R, R2, B], right_c)
    t.line((L[0] + 1, L[1], T[0] - 1, T[1] + 1), 'white', False)       # lit edges
    t.line((L[0] + 1, L[1] + 1, L2[0] + 1, L2[1] - 1), 'white', False)
    return dict(T=T, L=L, R=R, C=C, L2=L2, R2=R2, B=B)


def domains():
    """Qubes Domains: a grey qube with a green 'running' light on its right face."""
    t = Tiny()
    cube(t, 12, 1, 9)
    t.rect(15, 12, 17, 13, 'lime')
    t.px(15, 12, '#aaffaa')
    return t.finish()


def devices():
    """Devices: a USB plug, metal tip up, grey grip, cable down."""
    t = Tiny()
    t.rect(10, 15, 13, 21, 'g6')                         # cable
    t.line((11, 16, 11, 21), 'g4', False)
    t.bevel(7, 8, 16, 16, 'g3', 'g1', 'g6')              # grip
    for y in (11, 13):
        t.line((10, y, 13, y), 'g5', False)
        t.line((10, y + 1, 13, y + 1), 'g1', False)
    t.bevel(8, 1, 15, 8, 'g1', 'white', 'g4')            # metal tip
    t.rect(10, 3, 11, 4, 'black', None)
    t.rect(13, 3, 13, 4, 'black', None)
    t.px(12, 3, 'black')
    t.px(12, 4, 'black')
    return t.finish()


def _drive(t, x0, y0, x1, y1):
    """A CDE disk drive box: lit top face, front with slot and green light."""
    d = 3
    t.poly([(x0 + d, y0), (x1, y0), (x1 - d, y0 + d), (x0, y0 + d)], 'g1')          # top
    t.poly([(x1, y0), (x1, y1 - d), (x1 - d, y1), (x1 - d, y0 + d)], 'g6')          # side
    t.bevel(x0, y0 + d, x1 - d, y1, 'g2', 'white', 'g5')                             # front
    sy = (y0 + d + y1) // 2
    t.line((x0 + 3, sy, x1 - d - 7, sy), 'g7', False)                               # slot
    t.line((x0 + 3, sy + 1, x1 - d - 7, sy + 1), 'white', False)
    t.rect(x1 - d - 5, sy, x1 - d - 3, sy + 1, 'lime', None)                         # light
    t.px(x1 - d - 5, sy, '#aaffaa')


def disk_space():
    t = Tiny()
    _drive(t, 2, 5, 20, 16)
    return t.finish()


def _warn(t, x0, y0, x1, y1, fill, mark, hi):
    """A warning triangle with an exclamation mark."""
    cx = (x0 + x1) // 2
    t.poly([(cx, y0), (x1, y1), (x0, y1)], fill)
    # lit left edge
    for y in range(y0 + 2, y1 - 1):
        x = cx - (y - y0) * (cx - x0) // (y1 - y0) + 1
        t.px(x, y, hi)
    t.rect(cx, y0 + 5, cx, y1 - 5, mark, None)
    t.rect(cx, y1 - 3, cx, y1 - 2, mark, None)


def disk_space_warn():
    t = Tiny()
    _drive(t, 0, 2, 16, 12)
    _warn(t, 8, 6, 20, 20, 'yellow', 'black', '#ffffcc')
    t.rect(14, 11, 14, 15, 'black', None)
    t.rect(14, 17, 14, 18, 'black', None)
    return t.finish()


def red_warn():
    t = Tiny()
    _warn(t, 1, 1, 21, 20, 'red', 'white', '#ff8080')
    t.rect(10, 7, 12, 14, 'white', None)                 # a bolder mark at this size
    t.rect(11, 7, 11, 14, 'white', None)
    t.rect(10, 16, 12, 18, 'white', None)
    t.rect(10, 7, 10, 14, 'white', None)
    t.rect(12, 7, 12, 14, 'white', None)
    t.rect(11, 6, 11, 6, 'red', None)
    return t.finish()


def updates():
    """Updates: two arrows chasing round a circle, grey like the other widget icons (a
    coloured icon would read as a qube's label colour), with a small yellow light in
    the middle: the widget shows only when updates are waiting. The second arrow is
    the first turned half round, so both are pixel-identical; each arc ends in a flat
    cut with its arrowhead standing just past it."""
    import math
    t = Tiny()
    c, r0, r1 = 10.5, 3.6, 8.4                      # centre between pixels: exact 180 deg turn
    ring = {(x, y) for y in range(S) for x in range(S) if r0 <= math.hypot(x - c, y - c) <= r1}
    arc = {(x, y) for (x, y) in ring if y <= 10 and not (x <= 10 and y >= 6)}     # 10 to 3 o'clock
    head = set()
    for i, (x0, x1) in enumerate(((13, 20), (14, 19), (15, 18), (16, 17))):        # pointing down, wider than the ring
        head |= {(x, 11 + i) for x in range(x0, x1 + 1)}
    one = arc | head
    shape = one | {(S - 1 - x, S - 1 - y) for (x, y) in one}

    def is_edge(x, y):
        return (x, y) in shape and any((x + ex, y + ey) not in shape
                                       for ex, ey in ((1, 0), (-1, 0), (0, 1), (0, -1)))

    def outer(x, y):        # outline on the outside of the ring (the hole's rim stays plain)
        return (x, y) not in ring or math.hypot(x - c, y - c) > (r0 + r1) / 2

    for (x, y) in shape:
        t.mask.putpixel((x, y), 255)
        if is_edge(x, y):
            col = 'black'
        else:               # CDE bevel: light under the outline above/left, dark below/right
            ul = any(is_edge(x + ex, y + ey) and outer(x + ex, y + ey) for ex, ey in ((-1, 0), (0, -1)))
            dr = any(is_edge(x + ex, y + ey) and outer(x + ex, y + ey) for ex, ey in ((1, 0), (0, 1)))
            col = 'white' if ul and not dr else 'g5' if dr and not ul else 'g2'
        t.px(x, y, col)
    t.rect(9, 9, 12, 12, 'yellow', None)          # the 'waiting' light, lit like the drive LEDs
    t.pts([(9, 9), (10, 9), (9, 10)], '#ffffcc')
    t.pts([(12, 11), (12, 12), (11, 12)], '#b8b800')
    return t.finish()


def clipboard():
    """Clipboard: grey board, white sheet with lines, metal clip."""
    t = Tiny()
    t.bevel(3, 3, 18, 21, 'g4', 'g2', 'g6')              # board
    t.rect(5, 6, 16, 19, 'white', 'g7')                  # sheet
    for y in (10, 12, 14, 16):
        t.line((7, y, 14 if y != 16 else 11, y), 'g4', False)
    t.bevel(7, 1, 14, 6, 'g1', 'white', 'g5')            # clip
    t.rect(9, 2, 12, 3, 'g5', 'black')
    t.line((10, 2, 11, 2), 'g7', False)
    return t.finish()


TRAY = {
    'qui-domains-scalable': domains,
    'qubes-devices': devices,
    'qui-disk-space': disk_space,
    'qui-disk-space-warn': disk_space_warn,
    'qui-updates': updates,
    'qui-red-warn': red_warn,
    'qui-clipboard': clipboard,
}


def build_tray():
    return {n: f() for n, f in TRAY.items()}


def to_svg(im):
    """A pixel-exact SVG (one rect per run of equal pixels, crisp edges)."""
    w, h = im.size
    px = im.load()
    rects = []
    for y in range(h):
        x = 0
        while x < w:
            p = px[x, y]
            if p[3] == 0:
                x += 1
                continue
            x1 = x
            while x1 + 1 < w and px[x1 + 1, y] == p:
                x1 += 1
            op = '' if p[3] == 255 else ' fill-opacity="%.3f"' % (p[3] / 255)
            rects.append('<rect x="%d" y="%d" width="%d" height="1" fill="#%02x%02x%02x"%s/>'
                         % (x, y, x1 - x + 1, p[0], p[1], p[2], op))
            x = x1 + 1
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
            'shape-rendering="crispEdges">\n%s\n</svg>\n' % (w, h, w, h, '\n'.join(rects)))


def padded(im, size):
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def doubled(im, size):
    big = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
    return padded(big, size)


def write_all(outdir):
    for n, im in build_tray().items():
        for sz, f in ((22, lambda i: i), (24, lambda i: padded(i, 24)), (48, lambda i: doubled(i, 48))):
            d = os.path.join(outdir, '%dx%d' % (sz, sz))
            os.makedirs(d, exist_ok=True)
            f(im).save(os.path.join(d, n + '.png'))
        d = os.path.join(outdir, 'scalable')
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, n + '.svg'), 'w') as fh:
            fh.write(to_svg(im))


if __name__ == '__main__':
    write_all(sys.argv[1])
