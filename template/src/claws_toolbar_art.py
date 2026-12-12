#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Original 24x24 toolbar icons for the Claws Mail "CDE" pixmap theme, drawn in the manner
of the Sun Solaris CDE Mailer (dtmail) toolbar.

Every pixel is placed by the code below (rectangles, 45-degree bands and small hand-written
pixel maps). Nothing is copied, traced or sampled from any screenshot or from Sun's or
CDE's icon files; the Solaris toolbar was studied only for its idiom (the study notes are
not part of this repository).

  claws_toolbar_art.py [OUTDIR]
writes the 36 toolbar PNGs into OUTDIR (default: ./out next to this script), replacing
claws_theme.py's NsCDE toolbar icons of the same names in the CDE theme:
  claws_toolbar_art.py template/payload/share/claws-mail-themes/CDE
It checks every size against claws_theme.py's SIZES when that file is next to it.

Style rules (the "dtmail idiom"):
  * Palette: only the CDE icon colours, iconGray1..8 plus pure white, blue, red, magenta,
    yellow and green (PALETTE below). No black, no cyan, no gradients; at most two tones
    per facet. Large areas are white or grey; colour is a small accent.
  * Light from the top left. Objects separate from the button by tone, not by an outline:
    a light edge (iconGray1/2) on the top and left, a dark edge (iconGray5..7) on the bottom
    and right. Where a grey object would vanish on a dark palette, its lit side gets a
    1 px rim (iconGray4 on the basket and the printer); no black outline. Never a light
    rim against the button: it reads as a ragged cut-out edge.
  * One cast-shadow rule (shade()): a mark standing off its ground (pencil, red cross,
    check marks, ban sign, clock) throws a 1 px shadow down/right that is iconGray5 on the
    button and iconGray2 on paper.
  * Shared vocabulary, the same size in every icon where it appears:
      - envelope: 16x10 white, light top/left, dark bottom/right, a shallow closed-flap V
        (iconGray2 lit arm, iconGray4 shaded arm), a 3x3 red stamp with a magenta centre
        below the right arm, one dotted iconGray5 address line under the flap's point;
        a tilted envelope (trash) keeps the stamp (as a plus) and the dotted line;
      - main-window envelope (receive, reply, forward): the same drawing at 18x12 with a
        4x3 stamp and two dotted address lines (envelope_l), so it fills the button like
        the other figures there;
      - person: 8x20 iconGray7 standing figure with an iconGray6 sheen and an iconGray5
        edge on its left side (no hood over the head); it means "a correspondent";
      - wastebasket (delete): round wire basket seen a little from above, a 21 px rim
        ellipse with dark wires showing through the mouth, iconGray1/2 wire stripes, one
        hoop half way down;
      - reply family: Reply = person + arrow + envelope; Reply to Sender = person + arrow;
        Reply to All = two persons (the one behind a tone lighter) + arrow; Reply to List =
        a bulleted sheet where the person would be + arrow + envelope;
      - stroke arrows (reply, forward, send, wrap): pure blue, 2 px, 6-row heads,
        bends softened by iconGray4 corner pixels; flat blue with no light rim, as Sun's
        (a light rim was tried and looked like a ragged cut-out);
      - block arrows (next, previous, receive): flat solid pure blue, the head narrowing
        1 px per side per row to a 1 px point;
      - paper: white sheet, iconGray2 top/left edge, iconGray5 bottom/right edge (the
        bottom-left corner iconGray4, the top-right iconGray1), 1 px iconGray5 text lines;
      - pencil: 45-degree yellow shaft with iconGray2/iconGray6 facets, red ferrule,
        magenta eraser at the top right, wood and iconGray7 graphite point at the bottom
        left, and the shade() shadow;
      - clock (queue): 11x11 white face, red rim, iconGray7 hands at three o'clock (the idea of
        the NsCDE Queue folder's red clock, drawn anew).
  * Composition: actor (person) left, arrow top right, object bottom right; overlaps are
    hard occlusion with no halo. 45-degree diagonals in 1 px steps.
  * Canvas 24x24, RGBA, alpha only 0 or 255. Claws shows theme PNGs at their own size,
    never scaled, and draws the button itself, so no bevel is painted into the icon.

  claws_toolbar_art.py [OUTDIR]     (default: out/ next to this script)
writes OUTDIR/<claws stock name>.png for every name in ICONS, then checks the result:
size, binary alpha, palette-only colours, no two icons identical, and, when claws_theme.py
is found (next to this script, or at $CLAWS_THEME_PY), that every name is a 24x24 entry
of its SIZES table. Deterministic: same Pillow/zlib, same bytes. Needs only PIL.
"""
import ast
import hashlib
import os
import sys

from PIL import Image

W = H = 24

#: The fixed palette: CDE symbolic icon colours with their default values.
PALETTE = {
    'W': '#ffffff',   # iconColor2 white: paper, envelope body
    '1': '#dedede',   # iconGray1: light edges, light stripes
    '2': '#bdbdbd',   # iconGray2: second light tone, paper edge, shadow on paper
    '3': '#adadad',   # iconGray3: mid fill
    '4': '#949494',   # iconGray4: lit-side rim, bend corners
    '5': '#737373',   # iconGray5: dark edges, text lines, shadow on the button face
    '6': '#636363',   # iconGray6: rims, deep shadow, person sheen
    '7': '#424242',   # iconGray7: person, graphite, printer base
    '8': '#212121',   # iconGray8: slots, deepest holes (a few pixels)
    'B': '#0000ff',   # iconColor5 blue: arrows, writing
    'R': '#ff0000',   # iconColor3 red: stamp, ferrule, flag, "no" marks
    'M': '#ff00ff',   # iconColor8 magenta: stamp, eraser
    'Y': '#ffff00',   # iconColor6 yellow: pencil, padlock, bolt
    'G': '#00ff00',   # iconColor4 green: printer LED, "good" check
}
RGBA = {k: (int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16), 255) for k, v in PALETTE.items()}


class Canvas:
    """A 24x24 grid of palette keys (None = transparent)."""

    def __init__(self):
        self.p = [[None] * W for _ in range(H)]

    def px(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.p[y][x] = c

    def get(self, x, y):
        return self.p[y][x] if 0 <= x < W and 0 <= y < H else None

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.px(x, y, c)

    def hline(self, x0, x1, y, c):
        self.rect(x0, y, x1, y, c)

    def vline(self, x, y0, y1, c):
        self.rect(x, y0, x, y1, c)

    def sprite(self, rows, x, y, mirror=False, flip=False):
        """Paint a pixel map; '.' leaves the pixel alone, ' ' clears it."""
        rows = list(rows)
        if flip:
            rows = rows[::-1]
        for j, row in enumerate(rows):
            if mirror:
                row = row[::-1]
            for i, ch in enumerate(row):
                if ch == '.':
                    continue
                self.px(x + i, y + j, None if ch == ' ' else ch)

    def image(self):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        for y in range(H):
            for x in range(W):
                c = self.p[y][x]
                if c:
                    im.putpixel((x, y), RGBA[c])
        return im


# ---------------------------------------------------------------- shared vocabulary

ENV_W, ENV_H = 16, 10


def dotted(c, x0, x1, y, col='5'):
    """A dotted 1 px line: every other pixel from x0 to x1."""
    for x in range(x0, x1 + 1, 2):
        c.px(x, y, col)


def envelope(c, x, y, stamp=True, addr=True):
    """The envelope: 16x10, white, lit top/left, dark bottom/right; a shallow closed-flap V
    from the top corners to a point at its middle (lit arm iconGray2, shaded arm iconGray4);
    a 3x3 red stamp with a magenta centre tucked under the right arm; one dotted address
    line under the flap's point."""
    w, h = ENV_W, ENV_H
    c.rect(x, y, x + w - 1, y + h - 1, 'W')
    c.hline(x, x + w - 2, y, '1')
    c.vline(x, y, y + h - 2, '1')
    c.hline(x + 1, x + w - 1, y + h - 1, '5')
    c.vline(x + w - 1, y + 1, y + h - 1, '5')
    c.px(x + w - 1, y, '4')
    c.px(x, y + h - 1, '4')
    for k in range(7):                          # the flap: rows 1..4, 7 px per arm
        yy = y + 1 + k * 4 // 7
        c.px(x + 1 + k, yy, '2')
        c.px(x + w - 2 - k, yy, '4')
    if stamp:
        c.sprite(('RRR', 'RMR', 'RRR'), x + w - 5, y + 2)
    if addr:
        dotted(c, x + 4, x + 10, y + 7)


def envelope_l(c, x, y, w=18, h=12, stamp=True, addr=True):
    """The toolbar-size envelope (main window), 18x12: white, light top/left, dark bottom/right, flap V in iconGray4 on
    both arms, a 4x3 stamp, two dotted address lines."""
    c.rect(x, y, x + w - 1, y + h - 1, 'W')
    c.hline(x, x + w - 2, y, '1')
    c.vline(x, y, y + h - 2, '1')
    c.hline(x + 1, x + w - 1, y + h - 1, '6')
    c.vline(x + w - 1, y + 1, y + h - 1, '6')
    c.hline(x + 2, x + w - 2, y + h - 2, '2')
    half = (w - 2) // 2
    for k in range(half):
        yy = y + 1 + k * 4 // half
        c.px(x + 1 + k, yy, '3')
        c.px(x + w - 2 - k, yy, '4')
    if stamp:
        c.sprite(('RRRR', 'RMMR', 'RRRR'), x + w - 6, y + 2)
    if addr:
        dotted(c, x + 5, x + 11, y + 7)
        dotted(c, x + 5, x + 13, y + 9)


def envelope_back(c, x, y):
    """An envelope standing behind another one; the same drawing without the address line,
    since only its top rows (flap and stamp) show."""
    envelope(c, x, y, stamp=True, addr=False)


# 8x20 standing person: an iconGray5 edge on the left, sheen (6) left of centre.
PERSON = (
    '..5677..',
    '.556777.',
    '.567777.',
    '.567777.',
    '..5677..',
    '...67...',
    '.5667777',
    '55667777',
    '55667777',
    '55667777',
    '55667777',
    '55667777',
    '5.6677.7',
    '.566777.',
    '.566777.',
    '.566777.',
    '.56..77.',
    '.56..77.',
    '.56..77.',
    '.55..66.',
)


BACK = {'7': '5', '6': '4', '5': '4'}


def person(c, x, y, rows=None, back=False):
    """The person; `back` draws a figure standing behind another one a tone lighter."""
    rows_ = PERSON[:rows] if rows else PERSON
    if back:
        rows_ = [''.join(BACK.get(ch, ch) for ch in r) for r in rows_]
    c.sprite(rows_, x, y)


# The reply ("return") arrow: head at the top left pointing back at the person, the stroke
# runs right, turns down round the right side and comes back left along the bottom.
REPLY_ARROW = (
    '...B..........',
    '..BB..........',
    '.BBBBBBBBBB4..',
    'BBBBBBBBBBBBB.',
    '.BBBBBBBBBBBBB',
    '..BB.....4BBBB',
    '...B......4BBB',
    '...........BBB',
    '..........4BBB',
    '.....BBBBBBBBB',
    '.....BBBBBBBB4',
    '.....BBBBBBB4.',
)

# A 6-row, 3-deep arrowhead pointing right (mirrored for left).
HEAD_R = ('B..', 'BB.', 'BBB', 'BBB', 'BB.', 'B..')


def head_right(c, x, y):
    """Head whose base column is x, rows y..y+5 (shaft rows are y+2, y+3)."""
    c.sprite(HEAD_R, x, y)


def head_left(c, x, y):
    c.sprite(HEAD_R, x - 2, y, mirror=True)


def stroke_right(c, x0, x1, y):
    """Horizontal 2 px blue stroke ending in a right head; y = upper stroke row."""
    c.rect(x0, y, x1 - 1, y + 1, 'B')
    head_right(c, x1, y - 2)


def block_arrow(c, cx, top, shaft_w, shaft_h, head_w, down=True):
    """Flat solid blue block arrow centred on column cx, rows top..top+shaft_h+head_w//2.
    The head narrows 1 px per side per row to a 1 px point."""
    hs = shaft_w // 2
    rows = [(cx - hs, cx + hs)] * shaft_h
    hw = head_w // 2
    rows += [(cx - hw + i, cx + hw - i) for i in range(hw + 1)]
    if not down:
        rows = rows[::-1]
    for j, (a, b) in enumerate(rows):
        c.hline(a, b, top + j, 'B')


def sheet(c, x0, y0, x1, y1, fold=0, fill='W'):
    """Paper: white, iconGray2 top/left, iconGray5 bottom/right, an iconGray1 top-right and
    iconGray4 bottom-left corner; optional dog-ear: the corner beyond the diagonal is cut
    away, the turned-down flap shows as iconGray1."""
    c.rect(x0, y0, x1, y1, fill)
    c.hline(x0, x1 - 1, y0, '2')
    c.vline(x0, y0, y1 - 1, '2')
    c.hline(x0 + 1, x1, y1, '5')
    c.vline(x1, y0 + 1, y1, '5')
    c.px(x1, y0, '1')
    c.px(x0, y1, '4')
    if fold:
        fx = x1 - fold + 1
        for j in range(fold):
            for i in range(fold):
                x, y = fx + i, y0 + j
                if i > j:
                    c.px(x, y, None)
                elif i == j:
                    c.px(x, y, '5')
                elif i == 0 or j == fold - 1:
                    c.px(x, y, '4')
                else:
                    c.px(x, y, '1')


def text_lines(c, x0, x1, ys, col='5', breaks=()):
    for i, y in enumerate(ys):
        end = x1 - (i * 2 % 5)
        c.hline(x0, end, y, col)
        for b in breaks:
            if x0 < x0 + b < end:
                c.px(x0 + b, y, '2' if col == '5' else 'W')


def shade(c, x, y, paper=None):
    """The one cast-shadow rule: iconGray5 where the shadow falls on the button (an empty
    pixel), iconGray2 where it falls on paper (white, or iconGray1 inside `paper`, a
    (x0, y0, x1, y1) box); anything else is left alone."""
    cur = c.get(x, y)
    if cur is None:
        c.px(x, y, '5')
    elif cur == 'W' or (paper and cur == '1' and paper[0] < x < paper[2] and paper[1] < y < paper[3]):
        c.px(x, y, '2')


def pencil(c, tx, ty, length, paper=None):
    """A pencil at 45 degrees, graphite point at (tx, ty), eraser up and to the right.
    `paper` is the sheet's box, so the shadow there is iconGray2 even on a light edge."""
    plan = []                                   # (a_min, a_max, {b: colour})
    body = {-2: '2', -1: 'Y', 0: 'Y', 1: '6'}
    plan.append((0, 1, {0: '7', -1: '7'}))                      # graphite
    plan.append((2, 3, {-1: '1', 0: '2'}))                      # wood, narrow
    plan.append((4, 5, {-2: '1', -1: '1', 0: '2', 1: '4'}))     # wood, full
    plan.append((6, length - 6, body))
    plan.append((length - 5, length - 4, {-2: 'R', -1: 'R', 0: 'R', 1: '6'}))
    plan.append((length - 3, length, {-2: 'M', -1: 'M', 0: 'M', 1: '6'}))
    shadow = []
    for y in range(H):
        for x in range(W):
            a = (x - y) - (tx - ty)
            b = (x + y) - (tx + ty)
            for lo, hi, cols in plan:
                if lo <= a <= hi and b in cols:
                    c.px(x, y, cols[b])
            if b == 2 and 6 <= a <= length - 2:
                shadow.append((x, y))
    for x, y in shadow:
        shade(c, x, y, paper)


def red_x(c, x, y, n=7):
    """A 2 px red cross n wide, with a shade() run along its lower right."""
    pts = set()
    for i in range(n):
        pts |= {(x + i, y + i), (x + i + 1, y + i), (x + n - i, y + i), (x + n - 1 - i, y + i)}
    for px_, py in pts:
        c.px(px_, py, 'R')
    for i in range(n):
        if (x + i + 2, y + i) not in pts:
            shade(c, x + i + 2, y + i)


def check_mark(c, x, y, col='G'):
    """A 2 px check mark 11x8 with a shade() run below its strokes."""
    pts = set()
    for i in range(4):
        pts |= {(x + i, y + 4 + i), (x + i, y + 3 + i)}
    for i in range(8):
        pts |= {(x + 3 + i, y + 7 - i), (x + 3 + i, y + 6 - i)}
    for (px_, py) in pts:
        c.px(px_, py, col)
    for (px_, py) in sorted(pts):
        if (px_, py + 1) not in pts:
            shade(c, px_, py + 1)


def disc(cx, cy, r):
    """Pixels of a disc of radius r around the pixel centre (cx, cy), with their distance."""
    out = {}
    n = int(r) + 1
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            d = (dx * dx + dy * dy) ** 0.5
            if d <= r:
                out[(cx + dx, cy + dy)] = d
    return out


def ban_sign(c, cx, cy):
    """'Not wanted': an 11x11 red ring with a slash from top left to bottom right, its
    inside left open, and a shade() shadow on its lower right."""
    pts = {p: d for p, d in disc(cx, cy, 5.5).items() if d >= 3.6}
    for (x, y), d in disc(cx, cy, 4.2).items():
        if abs((x - cx) - (y - cy)) <= 1 and (x - cx) + (y - cy) in range(-8, 9):
            if (x - cx) - (y - cy) in (0, 1):
                pts[(x, y)] = d
    for (x, y) in pts:
        c.px(x, y, 'R')
    for (x, y) in sorted(pts):
        if (x + 1, y + 1) not in pts and (x - cx) + (y - cy) > 0:
            shade(c, x + 1, y + 1)


def clock(c, cx, cy):
    """'Later': an 11x11 clock, white face, red rim, iconGray2 inner shade on the lower
    right, iconGray4 hour ticks, iconGray7 hands at three o'clock, a shade() shadow."""
    face = disc(cx, cy, 5.5)
    for (x, y), d in face.items():
        c.px(x, y, 'R' if d > 4.2 else 'W')
    for (x, y), d in face.items():
        dx, dy = x - cx, y - cy
        if 3.4 < d <= 4.2 and dx + dy > 1:
            c.px(x, y, '2')
    for dx, dy in ((0, -3), (3, 0), (0, 3), (-3, 0)):
        c.px(cx + dx, cy + dy, '4')
    c.vline(cx, cy - 3, cy, '7')                    # long hand at twelve
    c.hline(cx, cx + 2, cy, '7')                    # short hand at three
    for (x, y), d in sorted(face.items()):
        if d > 4.2 and (x + 1, y + 1) not in face and (x - cx) + (y - cy) > 0:
            shade(c, x + 1, y + 1)


# ---------------------------------------------------------------- the icons

def ic_trash():
    """Delete (move to trash): the wire wastebasket with an envelope dropped in, tilted."""
    c = Canvas()
    basket_back(c)
    tilted_envelope(c, 15, 27, -1, 19)
    basket_front(c)
    return c


def ic_delete():
    """Delete for good: the empty wastebasket with a red cross over it."""
    c = Canvas()
    basket_back(c)
    basket_front(c)
    red_x(c, 13, 0, 7)
    return c


# The wastebasket: round, wire, seen a little from above. The rim is an ellipse 21 px wide
# (columns 1..21) on rows RIM_T..RIM_T+4; the body tapers from 17 to 13 px at row 23.
RIM_T = 7


def basket_back(c):
    """The back half of the rim and the inside wall seen through the mouth (dark wires).
    Drawn before whatever drops into the basket."""
    t = RIM_T
    c.hline(6, 16, t, '5')
    c.hline(3, 5, t + 1, '5')
    c.hline(17, 19, t + 1, '5')
    c.hline(1, 2, t + 2, '4')
    c.hline(20, 21, t + 2, '6')
    for y, lo, hi in ((t + 1, 6, 16), (t + 2, 3, 19), (t + 3, 4, 18)):
        for x in range(lo, hi + 1):
            c.px(x, y, '6' if x % 2 else '7')


def basket_front(c):
    """The front half of the rim (lit on the left) and the body: alternating iconGray1/2
    wires, iconGray4 left edge, iconGray5/6 right edge, the rim's shadow, one hoop half
    way down and an iconGray6 base."""
    t = RIM_T
    c.hline(1, 2, t + 2, '4')
    c.hline(20, 21, t + 2, '6')
    c.hline(2, 5, t + 3, '1')
    c.hline(17, 20, t + 3, '4')
    c.px(2, t + 3, '4')
    c.px(20, t + 3, '5')
    c.hline(5, 15, t + 4, '1')
    c.hline(16, 17, t + 4, '2')
    top = t + 5

    def side(y):
        if y == top:
            return 4, 18
        inset = (y - t - 2) * 4 // 14
        return 2 + inset, 20 - inset

    for y in range(top, H):
        x0, x1 = side(y)
        for x in range(x0, x1 + 1):
            c.px(x, y, '1' if x % 2 == 0 else '2')
        c.px(x0, y, '4')
        c.px(x1, y, '6')
        c.px(x1 - 1, y, '5')
        c.px(x1 - 2 if (x1 - 2) % 2 else x1 - 3, y, '3')
    for x in range(5, 18):
        c.px(x, top, '3' if x % 2 == 0 else '4')
    x0, x1 = side(18)
    for x in range(x0 + 1, x1):
        c.px(x, 18, '3' if x % 2 == 0 else '4')
    x0, x1 = side(H - 1)
    c.hline(x0 + 1, x1 - 1, H - 1, '6')


def tilted_envelope(c, u0, u1, v0, v1):
    """An envelope turned 45 degrees, diving down-left: the band u0..u1 in u = x+y and
    v0..v1 in v = x-y. Lit edges are the two upper ones; the stamp (the envelope's red
    stamp with a magenta centre, turned: a plus) sits near the top corner, and one dotted
    address line runs along the long axis."""
    for yy in range(H):
        for xx in range(W):
            u, v = xx + yy, xx - yy
            if u0 <= u <= u1 and v0 <= v <= v1:
                if u == u0 or v == v1:
                    col = '1'
                elif u == u1 or v == v0:
                    col = '5'
                else:
                    col = 'W'
                c.px(xx, yy, col)
    su, sv = u0 + 5, v1 - 4                  # stamp centre, inside the top corner
    sx, sy = (su + sv) // 2, (su - sv) // 2
    c.sprite(('.R.', 'RMR', '.R.'), sx - 1, sy - 1)
    for k in range(0, 9, 2):                 # the dotted line, mostly inside the basket
        c.px(sx - 2 - k, sy + 3 + k, '5')


def ic_down():
    c = Canvas()
    block_arrow(c, 12, 2, 9, 10, 19, down=True)
    return c


def ic_up():
    c = Canvas()
    block_arrow(c, 12, 2, 9, 10, 19, down=False)
    return c


def ic_reply():
    c = Canvas()
    person(c, 0, 2)
    c.sprite(REPLY_ARROW, 10, 0)
    envelope_l(c, 6, 12)
    return c


def ic_reply_author():
    c = Canvas()
    person(c, 1, 2)
    c.sprite(REPLY_ARROW, 10, 5)
    return c


def ic_reply_all():
    """Reply to all: two persons side by side (the one behind a tone lighter) and the reply
    arrow; no envelope, so the pair of heads is what sets it apart from Reply."""
    c = Canvas()
    person(c, 5, 4, back=True)
    person(c, 0, 3)
    c.sprite(REPLY_ARROW, 10, 0)
    return c


def ic_reply_list():
    """Reply to the mailing list: the list (a sheet with blue bullets) where Reply has the
    person, the reply arrow and the envelope; a white figure where the others are dark."""
    c = Canvas()
    sheet(c, 0, 1, 12, 22)
    for y in (4, 8, 12, 16, 20):
        c.rect(2, y, 3, y + 1, 'B')              # bullet
        c.hline(5, 10 - (y // 4) % 2 * 2, y, '5')   # entry
    c.sprite(REPLY_ARROW, 10, 0)
    envelope_l(c, 6, 12)
    return c


def ic_forward():
    c = Canvas()
    envelope_l(c, 0, 1)
    x = 11                                       # 3 px stroke: down, round, right, head
    c.rect(x, 13, x + 2, 18, 'B')
    c.rect(x, 18, 19, 20, 'B')
    c.px(x, 20, '4')
    for i in range(4):                           # head: 7 tall, 4 deep
        c.vline(20 + i, 16 + i, 22 - i, 'B')
    return c


def ic_compose():
    c = Canvas()
    box = (1, 0, 17, 23)
    sheet(c, *box)
    pencil(c, 9, 21, 28, paper=box)
    return c


def ic_draft():
    c = Canvas()
    box = (1, 1, 15, 22)
    sheet(c, *box, fold=4)
    text_lines(c, 3, 12, (6, 8, 10, 12, 14), breaks=(4,))
    pencil(c, 9, 20, 22, paper=box)
    return c


def ic_printer():
    c = Canvas()
    sheet(c, 5, 0, 16, 8)                    # paper out of the feed slot
    c.hline(7, 13, 2, '5'); c.hline(7, 14, 4, '5'); c.hline(7, 12, 6, '5')
    c.rect(3, 8, 17, 8, '6')                     # feed slot
    c.rect(1, 9, 22, 12, '1')                    # lid
    c.hline(2, 21, 9, 'W')
    c.vline(1, 9, 12, '4'); c.vline(22, 9, 12, '5')
    c.rect(16, 10, 21, 12, '6')                  # panel + green light
    c.rect(17, 11, 19, 11, 'G')
    c.rect(0, 13, 23, 19, '2')                   # front face
    c.hline(0, 23, 13, '1')
    c.vline(0, 13, 20, '4'); c.vline(23, 13, 20, '6')
    c.hline(2, 21, 15, '5')                      # seam
    c.hline(3, 20, 17, '8')                      # exit slot
    c.hline(3, 20, 18, '1')
    c.rect(0, 20, 23, 21, '7')                   # base
    c.hline(1, 22, 20, '5')
    c.rect(1, 22, 4, 22, '7'); c.rect(19, 22, 22, 22, '8')   # feet
    return c


def ic_receive():
    c = Canvas()
    envelope_l(c, 3, 11)
    block_arrow(c, 12, 0, 7, 3, 13, down=True)       # rows 0..9, a 1 px gap below
    return c


def ic_receive_all():
    c = Canvas()
    envelope_l(c, 6, 8, addr=False)                  # the one behind: flap and stamp show
    envelope_l(c, 1, 12)
    block_arrow(c, 9, 0, 5, 1, 11, down=True)        # rows 0..6, a 1 px gap above the mail
    return c


def ic_send():
    c = Canvas()
    envelope(c, 0, 4)
    stroke_right(c, 4, 21, 17)
    return c


def ic_send_queue():
    """Send later / send the queue: two envelopes waiting, and the clock."""
    c = Canvas()
    envelope_back(c, 5, 1)
    envelope(c, 0, 5)
    clock(c, 17, 17)
    return c


def ic_spam():
    """Learn spam: the envelope with a red ban sign (not the delete cross)."""
    c = Canvas()
    envelope(c, 0, 4)
    ban_sign(c, 16, 16)
    return c


def ic_ham():
    c = Canvas()
    envelope(c, 0, 4)
    check_mark(c, 11, 12)
    return c


def ic_delete_dup():
    c = Canvas()
    envelope(c, 0, 1)
    envelope(c, 4, 8)
    red_x(c, 13, 13, 8)
    return c


def ic_go_folders():
    """Open Mailbox, simplified: a big barrel-topped mailbox seen from the side, its lit
    front end with a closed door and handle, red flag up, on a post."""
    c = Canvas()
    c.rect(11, 15, 14, 23, '6')                  # post
    c.vline(11, 15, 23, '4'); c.vline(14, 15, 23, '7')
    c.hline(5, 19, 3, '2')                       # barrel top
    c.hline(3, 20, 4, '1')
    for y in range(5, 14):                       # ribbed side
        c.hline(3, 20, y, '1' if y % 2 else '2')
    c.vline(21, 4, 14, '6')
    c.hline(3, 21, 14, '6')
    c.hline(4, 20, 15, '7')
    c.rect(0, 5, 3, 13, '4')                     # front end (door), a step lighter rim
    c.hline(1, 3, 4, '3')
    c.vline(0, 5, 13, '3')
    c.rect(1, 6, 2, 12, '5')
    c.rect(1, 8, 1, 10, '8')                     # door handle
    c.hline(0, 3, 14, '6')
    c.vline(18, 0, 13, '7')                      # flag pole + flag
    c.vline(17, 0, 13, '4')
    c.rect(19, 0, 23, 3, 'R')
    c.hline(19, 23, 4, '6')
    return c


def ic_open_mail():
    """Open a message: an opened envelope (flap up) with the letter half out."""
    c = Canvas()
    # back of the envelope and the open flap (a triangle pointing up)
    for k in range(7):
        c.hline(4 + k, 19 - k, 12 - k, '2')
    for k in range(7):
        c.px(4 + k, 12 - k, '1'); c.px(19 - k, 12 - k, '5')
    c.rect(4, 12, 19, 22, '3')
    # the letter, sticking out
    sheet(c, 6, 1, 17, 18)
    text_lines(c, 8, 14, (4, 6, 8, 10), breaks=(3,))
    # front of the envelope (pocket) with the V of the side flaps
    c.rect(2, 13, 21, 22, 'W')
    c.hline(2, 20, 13, '1')
    c.vline(2, 13, 21, '1')
    c.hline(3, 21, 22, '5')
    c.vline(21, 14, 22, '5')
    for k in range(6):
        c.px(3 + k, 14 + k, '2')
        c.px(20 - k, 14 + k, '4')
    c.hline(9, 14, 19, '4')
    return c


def ic_exec():
    """Execute: CDE's yellow lightning bolt (the Dtexec idiom), redrawn small."""
    c = Canvas()
    # build an original zigzag: two parallelogram strokes joined by a bar
    for y in range(0, 10):
        x = 15 - y
        c.hline(x, x + 3, y + 1, 'Y')
        c.px(x - 1, y + 1, '1')
        c.px(x + 4, y + 1, '6')
    c.hline(6, 18, 10, 'Y'); c.px(5, 10, '1'); c.px(19, 10, '6')
    c.hline(6, 17, 11, 'Y')
    c.px(18, 11, '6')
    c.hline(7, 13, 12, '6')
    for y in range(12, 23):
        x = 14 - (y - 12)
        c.hline(x, x + 3, y, 'Y')
        c.px(x + 4, y, '6')
        c.px(x - 1, y, '1')
    c.hline(3, 5, 23, '6')
    c.px(2, 23, '1')
    # lit-side rim so yellow holds on light faces
    for y in range(H):
        for x in range(W):
            if c.get(x, y) == '1':
                c.px(x, y, '4')
    return c


def ic_preferences():
    """Preferences: a panel of three Motif scales, knobs at different heights (CDE Style
    Manager's colour editor uses red/green/blue scales)."""
    c = Canvas()
    c.rect(1, 1, 22, 22, '2')
    c.hline(1, 21, 1, '1'); c.vline(1, 1, 21, '1')
    c.hline(2, 22, 22, '6'); c.vline(22, 2, 22, '6')
    c.hline(2, 21, 21, '5'); c.vline(21, 2, 21, '5')
    for i, (x, k, col) in enumerate(((5, 13, 'R'), (11, 6, 'G'), (17, 10, 'B'))):
        c.vline(x, 4, 19, '6')                  # sunken trough
        c.vline(x + 1, 4, 19, '1')
        c.px(x, 19, '1')
        c.rect(x - 2, k, x + 2, k + 3, '1')     # knob
        c.hline(x - 2, x + 2, k, 'W'); c.vline(x - 2, k, k + 3, 'W')
        c.hline(x - 1, x + 2, k + 3, '6'); c.vline(x + 2, k, k + 3, '6')
        c.hline(x - 1, x + 1, k + 1, col)
        c.hline(x - 1, x + 1, k + 2, '5')
    return c


def ic_insert_file():
    """Insert file: a document with a folded corner, a blue arrow going into it."""
    c = Canvas()
    box = (8, 1, 22, 22)
    sheet(c, *box, fold=5)
    text_lines(c, 11, 19, (9, 11, 13, 15, 17, 19), breaks=(3,))
    stroke_right(c, 0, 9, 11)
    return c


def ic_attach():
    """Attach: the envelope with a document (folded corner) laid over its lower right."""
    c = Canvas()
    envelope(c, 0, 2)
    sheet(c, 11, 8, 21, 22, fold=4)
    text_lines(c, 13, 18, (14, 16, 18, 20), breaks=(2,))
    return c


def ic_sign():
    """Insert signature: a page of text with a blue signature over a rule."""
    c = Canvas()
    box = (3, 0, 19, 23)
    sheet(c, *box)
    text_lines(c, 6, 15, (3, 5, 7, 9, 11), breaks=(4,))
    sig = ((6, 17), (7, 16), (8, 15), (9, 16), (9, 17), (10, 18), (11, 17), (12, 16),
           (13, 15), (13, 16), (14, 17), (15, 18), (16, 17), (16, 16), (17, 15))
    for x, y in sig:
        c.px(x, y, 'B')
    c.hline(5, 17, 20, '4')
    return c


def ic_address_book():
    """Address book: a grey card file book with a person on the cover."""
    c = Canvas()
    # pages (seen at the right and the bottom) then the cover
    c.rect(5, 2, 21, 22, 'W')
    c.vline(21, 3, 22, '5'); c.hline(5, 21, 22, '5')
    c.vline(20, 3, 21, '2'); c.hline(5, 20, 21, '2')
    c.rect(3, 1, 19, 20, '2')
    c.hline(3, 19, 1, '1'); c.vline(3, 1, 20, '1')
    c.hline(4, 19, 20, '5'); c.vline(19, 2, 20, '5')
    c.rect(3, 1, 5, 20, '4')                  # spine
    c.vline(3, 1, 20, '3')
    c.vline(6, 2, 19, '1')
    for y in (4, 8, 13, 17):
        c.hline(3, 5, y, '6')
    # label with a person bust
    c.rect(8, 5, 17, 16, 'W')
    c.hline(8, 17, 5, '4'); c.vline(8, 5, 16, '4')
    c.sprite(('.467.',
              '46777',
              '46777',
              '.677.',
              '..7..',
              '46777',
              '67777',
              '67777'), 10, 7)
    c.vline(9, 13, 14, 'W')
    c.hline(10, 16, 15, 'W')
    return c


GLYPHS = {
    'A': ('.7.', '7.7', '777', '7.7', '7.7'),
    'B': ('77.', '7.7', '77.', '7.7', '77.'),
    'C': ('.77', '7..', '7..', '7..', '.77'),
}


def ic_spelling():
    """Check spelling: 'ABC' on a page, with a blue check over the lower right."""
    c = Canvas()
    box = (1, 1, 16, 22)
    sheet(c, *box)
    for i, ch in enumerate('ABC'):
        c.sprite(GLYPHS[ch], 4 + 4 * i, 4)
    text_lines(c, 4, 13, (12, 14, 16, 18), breaks=(4,))
    pts = set()
    for i in range(5):
        pts |= {(10 + i, 15 + i), (10 + i, 14 + i)}
    for i in range(10):
        pts |= {(14 + i, 19 - i), (14 + i, 18 - i)}
    for x, y in pts:
        c.px(x, y, 'B')
    for x, y in sorted(pts):
        if (x, y + 1) not in pts:
            shade(c, x, y + 1, paper=box)
    return c


def ic_edit_extern():
    """External editor: a small CDE window with text, and the pencil across it."""
    c = Canvas()
    c.rect(0, 2, 18, 21, '2')                 # frame
    c.hline(0, 17, 2, '1'); c.vline(0, 2, 20, '1')
    c.hline(1, 18, 21, '6'); c.vline(18, 3, 21, '6')
    c.rect(2, 4, 16, 6, '4')                  # title bar
    c.hline(2, 16, 4, '3')
    c.rect(3, 5, 4, 5, '1')                   # window-menu button
    c.rect(14, 5, 15, 5, '1')                 # maximise button
    sheet_box = (2, 8, 16, 19)
    c.rect(*sheet_box, 'W')
    c.hline(2, 16, 8, '5'); c.vline(2, 8, 19, '5')
    text_lines(c, 4, 12, (10, 12, 14, 16), breaks=(3,))
    pencil(c, 9, 19, 24, paper=sheet_box)
    return c


RETURN_ARROW = (
    '.........BB',
    '.........BB',
    '.........BB',
    '.........BB',
    '..B......BB',
    '.BB......BB',
    'BBBBBBBBBBB',
    'BBBBBBBBBB4',
    '.BB........',
    '..B........',
)


def ic_linewrap(current=False):
    """Wrap all long lines: every line of the page dark, the return arrow beside them.
    Wrap the current paragraph: only that paragraph's lines, drawn in the arrow's blue and
    tied together by a blue bar at their left, the rest of the page faded to iconGray2."""
    c = Canvas()
    box = (0, 1, 13, 22)
    sheet(c, *box)
    for y in range(4, 21, 2):
        end = 11 if y not in (8, 14, 20) else 7
        if not current:
            c.hline(2, end, y, '5')
        elif not 10 <= y <= 14:
            c.hline(2, end, y, '2')
    if current:
        for y, end in ((10, 11), (12, 11), (14, 7)):
            c.hline(3, end, y, 'B')
        c.vline(1, 9, 15, 'B')
    c.sprite(RETURN_ARROW, 13, 5)
    return c


def ic_privacy_signed():
    """Sign the message (PGP): a large envelope seen from the back, its deep pointed flap
    (iconGray1, with an iconGray4 lower edge) closed with a red wax seal at the point.
    Larger than the 16x10 envelope so it holds when Claws greys it out."""
    c = Canvas()
    x0, y0, x1, y1 = 1, 4, 22, 19
    c.rect(x0, y0, x1, y1, 'W')
    c.hline(x0, x1 - 1, y0, '1'); c.vline(x0, y0, y1 - 1, '1')
    c.hline(x0 + 1, x1, y1, '5'); c.vline(x1, y0 + 1, y1, '5')
    c.px(x1, y0, '4'); c.px(x0, y1, '4')
    for k in range(10):                                    # bottom flaps' seams
        c.px(x0 + 1 + k, y1 - 1 - k * 5 // 10, '2')
        c.px(x1 - 1 - k, y1 - 1 - k * 5 // 10, '2')
    for k in range(10):                                    # the top flap, filled
        yy = y0 + 1 + k * 7 // 10
        c.vline(x0 + 1 + k, y0 + 1, yy - 1, '1')
        c.vline(x1 - 1 - k, y0 + 1, yy - 1, '1')
        c.px(x0 + 1 + k, yy, '2')
        c.px(x1 - 1 - k, yy, '4')
    c.sprite(('..RRRR..',
              '.RMMRRR.',
              'RMMRRRRR',
              'RMRRRRR6',
              'RRRRRRR6',
              '.RRRRR6.',
              '..6666..'), 8, 10)
    return c


def ic_privacy_encrypted():
    """Encrypt the message: the envelope with a padlock in front of it."""
    c = Canvas()
    envelope(c, 0, 2)
    c.sprite(('..2222...',
              '.21..25..',
              '.2....5..',
              '.2....5..',
              '.2....5..'), 13, 9)
    c.rect(12, 14, 21, 21, 'Y')
    c.hline(12, 21, 14, '1'); c.vline(12, 14, 21, '4')
    c.hline(13, 21, 22, '6'); c.vline(22, 14, 22, '6')
    c.vline(21, 15, 21, '5'); c.hline(13, 21, 21, '5')
    c.rect(16, 16, 17, 17, '8'); c.vline(16, 18, 19, '8')
    return c


def ic_close():
    """Close the window: a small CDE window with a dark cross in it (no Sun model)."""
    c = Canvas()
    c.rect(1, 2, 22, 21, '2')
    c.hline(1, 21, 2, '1'); c.vline(1, 2, 20, '1')
    c.hline(2, 22, 21, '6'); c.vline(22, 3, 21, '6')
    c.rect(3, 4, 20, 6, '4')
    c.hline(3, 20, 4, '3')
    c.rect(4, 5, 5, 5, '1')
    c.rect(3, 8, 20, 19, 'W')
    c.hline(3, 20, 8, '5'); c.vline(3, 8, 19, '5')
    for i in range(9):
        for d in (0, 1):
            c.px(7 + i + d, 9 + i, '7')
            c.px(15 - i + d, 9 + i, '7')
    return c


def ic_cancel():
    """Cancel (stop a transfer): a red stop octagon with a white bar."""
    c = Canvas()
    n = 16
    cut = 5
    x0, y0 = 4, 4
    for j in range(n):
        k = max(0, cut - j, j - (n - 1 - cut))
        c.hline(x0 + k, x0 + n - 1 - k, y0 + j, 'R')
    # dark right and bottom edges
    for j in range(n):
        k = max(0, cut - j, j - (n - 1 - cut))
        c.px(x0 + n - 1 - k, y0 + j, '6')
    for i in range(n):
        k = max(0, cut - i, i - (n - 1 - cut))
        c.px(x0 + i, y0 + n - 1 - k, '6')
    c.rect(7, 10, 17, 13, 'W')
    c.hline(8, 17, 13, '2')
    return c


def ic_news_compose():
    """Write news (Claws swaps it onto the New Message button in a news folder): the
    compose pencil over a newspaper page: an iconGray7 masthead, a picture box and two
    columns of text."""
    c = Canvas()
    box = (2, 1, 17, 22)
    sheet(c, *box)
    c.rect(4, 3, 15, 4, '7')                     # masthead
    c.hline(4, 15, 6, '4')                       # rule under it
    c.rect(4, 8, 8, 12, '3')                     # picture
    c.hline(4, 8, 8, '4'); c.vline(4, 8, 12, '4')
    for y in range(8, 21, 2):
        c.hline(10, 15, y, '5')                  # right column
    for y in range(14, 21, 2):
        c.hline(4, 8, y, '5')                    # left column, under the picture
    pencil(c, 9, 20, 23, paper=box)
    return c


ICONS = {
    # main window
    'mail_receive': ic_receive,
    'mail_receive_all': ic_receive_all,
    'mail_send_queue': ic_send_queue,
    'mail_compose': ic_compose,
    'news_compose': ic_news_compose,
    'mail_reply': ic_reply,
    'mail_reply_to_author': ic_reply_author,
    'mail_reply_to_all': ic_reply_all,
    'mail_reply_to_list': ic_reply_list,
    'mail_forward': ic_forward,
    'trash_btn': ic_trash,
    'delete_btn': ic_delete,
    'delete_dup_btn': ic_delete_dup,
    'down_arrow': ic_down,
    'up_arrow': ic_up,
    'printer_btn': ic_printer,
    'spam_btn': ic_spam,
    'ham_btn': ic_ham,
    'go_folders': ic_go_folders,
    'open_mail': ic_open_mail,
    'exec': ic_exec,
    'preferences': ic_preferences,
    # compose window
    'mail_send': ic_send,
    'mail_draft': ic_draft,
    'insert_file': ic_insert_file,
    'mail_attach': ic_attach,
    'mail_sign': ic_sign,
    'address_book': ic_address_book,
    'check_spelling': ic_spelling,
    'edit_extern': ic_edit_extern,
    'linewrap': lambda: ic_linewrap(False),
    'linewrapcurrent': lambda: ic_linewrap(True),
    'mail_privacy_signed': ic_privacy_signed,
    'mail_privacy_encrypted': ic_privacy_encrypted,
    'close': ic_close,
    'cancel': ic_cancel,
}


def finish(c):
    """Every free blue pixel (stroke arrows) gets an iconGray1 pixel on its top and left
    where the canvas is still empty, so the arrows hold on dark palettes too."""
    blue = [(x, y) for y in range(H) for x in range(W) if c.get(x, y) == 'B']
    for x, y in blue:
        for nx, ny in ((x - 1, y), (x, y - 1)):
            if 0 <= nx < W and 0 <= ny < H and c.get(nx, ny) is None:
                c.px(nx, ny, '1')
    return c


def theme_sizes():
    """SIZES from claws_theme.py, read with ast (never imported or executed): next to this
    script, or at $CLAWS_THEME_PY. None when neither exists; the check is then skipped."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.environ.get('CLAWS_THEME_PY'), os.path.join(here, 'claws_theme.py')):
        if not path or not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            tree = ast.parse(f.read(), path)
        for node in tree.body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and getattr(node.targets[0], 'id', None) == 'SIZES'):
                return path, ast.literal_eval(node.value)
    return None


def check(images):
    """Self-checks; returns a list of problems (empty = fine)."""
    bad = []
    sizes = theme_sizes()
    if sizes:
        path, table = sizes
        for name in images:
            if table.get(name) != (W, H):
                bad.append('%s: not a %dx%d name in SIZES of %s (%r)'
                           % (name, W, H, path, table.get(name)))
    allowed = set(RGBA.values())
    seen = {}
    for name, im in images.items():
        if im.size != (W, H) or im.mode != 'RGBA':
            bad.append('%s: %s %s' % (name, im.mode, im.size))
        data = im.tobytes()
        for k in range(0, len(data), 4):
            px_ = tuple(data[k:k + 4])
            if px_[3] not in (0, 255):
                bad.append('%s: partial alpha %r' % (name, px_))
                break
            if px_[3] == 255 and px_ not in allowed:
                bad.append('%s: colour %r not in PALETTE' % (name, px_))
                break
        key = im.tobytes()
        if key in seen:
            bad.append('%s is identical to %s' % (name, seen[key]))
        seen[key] = name
        if im.getbbox() is None:
            bad.append('%s is empty' % name)
    return bad


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, 'out')
    os.makedirs(out, exist_ok=True)
    images = {name: fn().image() for name, fn in ICONS.items()}
    problems = check(images)
    for p in problems:
        print('CHECK:', p, file=sys.stderr)
    digest = hashlib.sha256()
    for name in sorted(images):
        path = os.path.join(out, name + '.png')
        images[name].save(path, optimize=False)
        digest.update(name.encode() + images[name].tobytes())
    sizes = theme_sizes()
    print('%d icons -> %s  pixels sha256 %s  (SIZES check: %s)'
          % (len(images), out, digest.hexdigest()[:16], sizes[0] if sizes else 'skipped'))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
