# Generator of the cdemotif-qubes-* / cdemotif-<class>-<label> icons in
# cde/scripts/CdePanel/xpm (needs Pillow; run: python3 -c "import cde_icons" from a copy).
# SPDX-License-Identifier: MIT
"""CDE-style 48x48 icons for the Qubes tools, drawn as pixel art in the CDE icon palette
(the greys and pure accents of the CDE front-panel icons), lit from the top left, black
outlines, a soft drop shadow down-left. No anti-aliasing: whole pixels only."""
from PIL import Image, ImageDraw

W = H = 48
G = {  # CDE icon greys, light -> dark
    'white': '#ffffff', 'g1': '#dedede', 'g2': '#bdbdbd', 'g3': '#adadad', 'g4': '#949494',
    'g5': '#737373', 'g6': '#636363', 'g7': '#424242', 'g8': '#212121', 'black': '#000000',
    'red': '#ff0000', 'green': '#008000', 'lime': '#00ff00', 'blue': '#0000ff', 'yellow': '#ffff00',
    'cyan': '#00ffff', 'magenta': '#ff00ff',
}
#: Qubes label colours (qubes-core-admin), exact
LABELS = {'red': '#cc0000', 'orange': '#f57900', 'yellow': '#edd400', 'green': '#73d216',
          'gray': '#555753', 'blue': '#3465a4', 'purple': '#75507b', 'black': '#000000'}


def hexrgb(h, a=255):
    h = G.get(h, h)
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), a)


def shade(h, f):
    r, g, b, _ = hexrgb(h)
    if f >= 1:
        return '#%02x%02x%02x' % tuple(int(c + (255 - c) * (f - 1)) for c in (r, g, b))
    return '#%02x%02x%02x' % tuple(int(c * f) for c in (r, g, b))


class Icon:
    def __init__(self):
        self.im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.mask = Image.new('L', (W, H), 0)          # for the drop shadow
        self.md = ImageDraw.Draw(self.mask)

    # primitives (whole pixels, no AA)
    def poly(self, pts, fill, outline='black'):
        self.d.polygon(pts, fill=hexrgb(fill), outline=hexrgb(outline) if outline else None)
        self.md.polygon(pts, fill=255, outline=255)

    def rect(self, x0, y0, x1, y1, fill, outline='black'):
        self.d.rectangle((x0, y0, x1, y1), fill=hexrgb(fill), outline=hexrgb(outline) if outline else None)
        self.md.rectangle((x0, y0, x1, y1), fill=255)

    def line(self, pts, col, w=1):
        self.d.line(pts, fill=hexrgb(col), width=w)
        self.md.line(pts, fill=255, width=w)

    def px(self, x, y, col):
        self.d.point((x, y), fill=hexrgb(col))

    def bevel(self, x0, y0, x1, y1, face='g2', light='white', dark='g5', outline='black', depth=1):
        """A raised CDE box: face, light top/left, dark bottom/right, black outline."""
        self.rect(x0, y0, x1, y1, face, outline)
        for i in range(1, depth + 1):
            self.d.line((x0 + i, y0 + i, x1 - i, y0 + i), fill=hexrgb(light))
            self.d.line((x0 + i, y0 + i, x0 + i, y1 - i), fill=hexrgb(light))
            self.d.line((x0 + i, y1 - i, x1 - i, y1 - i), fill=hexrgb(dark))
            self.d.line((x1 - i, y0 + i, x1 - i, y1 - i), fill=hexrgb(dark))

    def sunken(self, x0, y0, x1, y1, face='g5'):
        self.d.rectangle((x0, y0, x1, y1), fill=hexrgb(face))
        self.d.line((x0, y0, x1, y0), fill=hexrgb('g7'))
        self.d.line((x0, y0, x0, y1), fill=hexrgb('g7'))
        self.d.line((x0, y1, x1, y1), fill=hexrgb('white'))
        self.d.line((x1, y0, x1, y1), fill=hexrgb('white'))

    def cube(self, cx, top, s, top_c, left_c, right_c, outline='black', hi='white'):
        """Isometric cube, 2:1 edges. s = half width. Faces: top, left, right."""
        h = s // 2
        T, L, R, C = (cx, top), (cx - s, top + h), (cx + s, top + h), (cx, top + 2 * h)
        L2, R2, B = (cx - s, top + h + s), (cx + s, top + h + s), (cx, top + 2 * h + s)
        self.poly([T, R, C, L], top_c, outline)
        self.poly([L, C, B, L2], left_c, outline)
        self.poly([C, R, R2, B], right_c, outline)
        # highlight along the lit edges (top face's upper-left, left face's left)
        self.d.line((L[0] + 1, L[1], T[0] - 1, T[1] + 1), fill=hexrgb(hi))
        self.d.line((L[0] + 1, L[1] + 1, L2[0] + 1, L2[1] - 1), fill=hexrgb(hi) if hi else None)
        return dict(T=T, L=L, R=R, C=C, L2=L2, R2=R2, B=B)

    def finish(self, dx=-3, dy=3, alpha=84):
        """Soft CDE drop shadow down-left, under the drawing."""
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        m = self.mask.point(lambda v: alpha if v else 0)
        sh.putalpha(Image.new('L', (W, H), 0))
        shifted = Image.new('L', (W, H), 0)
        shifted.paste(m, (dx, dy))
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 255))
        sh.putalpha(shifted)
        out = Image.alpha_composite(sh, self.im)
        return out


def dither(ic, x0, y0, x1, y1, a, b):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            ic.px(x, y, a if (x + y) % 2 else b)


# ------------------------------------------------------------------ the icons
def qube_cube(ic, cx, top, s, colour):
    """A qube: cube in a (label) colour, CDE-shaded: lit top, exact colour left, dark right."""
    return ic.cube(cx, top, s, shade(colour, 1.45) if colour != '#000000' else '#636363',
                   colour if colour != '#000000' else '#2a2a2a', shade(colour, 0.6) if colour != '#000000' else '#000000',
                   hi=shade(colour, 1.8) if colour != '#000000' else '#949494')


def appvm(label):
    """App qube: label-coloured cube with a little window (an app) on its face."""
    ic = Icon()
    c = LABELS[label]
    k = qube_cube(ic, 24, 4, 17, c)
    # window on the left face (parallelogram, white with title bar)
    ic.poly([(11, 24), (21, 29), (21, 37), (11, 32)], 'g1', 'black')
    ic.poly([(11, 24), (21, 29), (21, 31), (11, 26)], 'g5', 'black')
    return ic.finish()


def templatevm(label):
    """Template: the cube as a wire frame over a solid half - a mould."""
    ic = Icon()
    c = LABELS[label]
    k = qube_cube(ic, 24, 4, 17, c)
    # a 'stamp' plate on the right face
    ic.poly([(28, 26), (36, 22), (36, 30), (28, 34)], 'g2', 'black')
    ic.line([(30, 27), (34, 25)], 'g6')
    ic.line([(30, 30), (34, 28)], 'g6')
    return ic.finish()


def manager():
    """Qube Manager: a CDE console box with three qubes (label colours) on it."""
    ic = Icon()
    ic.bevel(5, 18, 43, 42, 'g2', 'white', 'g5', 'black', 2)
    ic.sunken(9, 22, 39, 33, 'g6')
    for i, (lab, x) in enumerate((('red', 15), ('yellow', 24), ('blue', 33))):
        k = qube_cube(ic, x, 3 + (i % 2) * 2, 6, LABELS[lab])
    for i, y in enumerate((24, 27, 30)):
        ic.line([(11, y), (13, y)], ('red', 'yellow', 'blue')[i])
        ic.line([(15, y), (36, y)], 'g2')
    ic.rect(10, 36, 15, 39, 'g3')
    ic.rect(18, 36, 23, 39, 'g3')
    ic.line([(28, 38), (38, 38)], 'g4')
    return ic.finish()


def backup():
    """Backup: a grey qube sliding into a tape cartridge (arrow)."""
    ic = Icon()
    ic.bevel(4, 26, 44, 43, 'g5', 'g3', 'g8', 'black', 1)        # cartridge
    ic.sunken(8, 30, 40, 36, 'g7')
    ic.d.ellipse((12, 31, 17, 35), fill=hexrgb('g2'), outline=hexrgb('black'))
    ic.d.ellipse((31, 31, 36, 35), fill=hexrgb('g2'), outline=hexrgb('black'))
    ic.rect(18, 38, 30, 41, 'white')
    dither(ic, 19, 39, 29, 40, 'red', 'white')
    qube_cube(ic, 22, 1, 9, '#bdbdbd')
    ic.poly([(33, 4), (39, 4), (39, 14), (42, 14), (36, 21), (30, 14), (33, 14)], 'yellow')   # arrow down into the tape
    return ic.finish()


def global_config():
    """Global settings: a grey qube with a slider panel in front."""
    ic = Icon()
    qube_cube(ic, 16, 2, 13, '#bdbdbd')
    ic.bevel(18, 18, 45, 44, 'g2', 'white', 'g5', 'black', 1)
    for i, (y, x) in enumerate(((24, 30), (31, 23), (38, 36))):
        ic.sunken(22, y - 1, 41, y + 1, 'g6')
        ic.bevel(x - 2, y - 3, x + 2, y + 3, 'g1', 'white', 'g5', 'black', 1)
        ic.px(x, y, ('red', 'green', 'blue')[i])
    return ic.finish()


def new_qube():
    """Create New Qube: a grey qube with a yellow starburst / plus."""
    ic = Icon()
    qube_cube(ic, 21, 9, 16, '#bdbdbd')
    # starburst
    cx, cy = 37, 11
    ic.poly([(cx, cy - 9), (cx + 2, cy - 3), (cx + 9, cy - 3), (cx + 3, cy + 1), (cx + 6, cy + 8),
             (cx, cy + 4), (cx - 6, cy + 8), (cx - 3, cy + 1), (cx - 9, cy - 3), (cx - 2, cy - 3)], 'yellow')
    ic.rect(cx - 1, cy - 4, cx + 1, cy + 4, 'red', None)
    ic.rect(cx - 4, cy - 1, cx + 4, cy + 1, 'red', None)
    return ic.finish()


SAMPLES = [('Qube Manager', manager), ('Backup', backup), ('Global Config', global_config),
           ('Create New Qube', new_qube), ('app qube (red)', lambda: appvm('red')),
           ('template (black)', lambda: templatevm('black'))]


# ------------------------------------------------------------------ the full set
def restore():
    """Restore: the tape cartridge with a grey qube rising out of it (arrow up)."""
    ic = Icon()
    ic.bevel(4, 26, 44, 43, 'g5', 'g3', 'g8', 'black', 1)
    ic.sunken(8, 30, 40, 36, 'g7')
    ic.d.ellipse((12, 31, 17, 35), fill=hexrgb('g2'), outline=hexrgb('black'))
    ic.d.ellipse((31, 31, 36, 35), fill=hexrgb('g2'), outline=hexrgb('black'))
    ic.rect(18, 38, 30, 41, 'white')
    dither(ic, 19, 39, 29, 40, 'green', 'white')
    qube_cube(ic, 14, 1, 9, '#bdbdbd')
    ic.poly([(36, 4), (42, 11), (39, 11), (39, 21), (33, 21), (33, 11), (30, 11)], 'lime')   # arrow up
    return ic.finish()


def crate(ic, x0, y0, x1, y1):
    """A CDE package box (front + lid), grey with a label strip."""
    ic.bevel(x0, y0, x1, y1, 'g3', 'g1', 'g6', 'black', 1)
    ic.line([(x0 + 1, y0 + 4), (x1 - 1, y0 + 4)], 'g6')
    ic.rect((x0 + x1) // 2 - 5, y0 + 8, (x0 + x1) // 2 + 5, y0 + 12, 'white')
    for x in range((x0 + x1) // 2 - 4, (x0 + x1) // 2 + 5, 2):
        ic.px(x, y0 + 10, 'g5')


def template_manager():
    """Template Manager: a package box with a (black-label) template on top."""
    ic = Icon()
    crate(ic, 6, 22, 42, 43)
    qube_cube(ic, 24, 2, 11, LABELS['black'])
    return ic.finish()


def template_switcher():
    """Template Switcher: two templates with swap arrows between them."""
    ic = Icon()
    qube_cube(ic, 12, 4, 9, LABELS['black'])
    qube_cube(ic, 35, 20, 9, '#bdbdbd')
    ic.poly([(26, 8), (33, 8), (33, 5), (38, 10), (33, 15), (33, 12), (26, 12)], 'yellow')     # ->
    ic.poly([(22, 39), (15, 39), (15, 42), (10, 37), (15, 32), (15, 35), (22, 35)], 'yellow')  # <-
    return ic.finish()


def update():
    """Qubes Update: a grey qube with a green circular 'refresh' arrow."""
    ic = Icon()
    qube_cube(ic, 20, 10, 15, '#bdbdbd')
    # circular arrow around (35, 12)
    cx, cy, r = 35, 12, 9
    ic.d.arc((cx - r, cy - r, cx + r, cy + r), 200, 520, fill=hexrgb('black'), width=5)
    ic.d.arc((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), 200, 520, fill=hexrgb('lime'), width=3)
    ic.md.arc((cx - r, cy - r, cx + r, cy + r), 200, 520, fill=255, width=5)
    ic.poly([(cx - r - 4, cy - 1), (cx - r + 4, cy - 1), (cx - r, cy + 5)], 'lime')
    return ic.finish()


def policy_editor():
    """Policy Editor: a rule sheet (like the text-editor icon) with allow/deny marks
    and a padlock."""
    ic = Icon()
    ic.bevel(8, 3, 36, 43, 'white', 'white', 'g3', 'black', 1)
    for i, y in enumerate(range(9, 38, 5)):
        ic.line([(13, y), (16, y + 2)], 'green' if i % 3 != 1 else 'red')
        ic.line([(19, y + 1), (31, y + 1)], 'g4')
    # padlock (as on the lock button)
    ic.rect(29, 28, 43, 41, 'g3')
    ic.line([(30, 29), (42, 29)], 'white')
    ic.d.arc((31, 20, 41, 32), 180, 360, fill=hexrgb('black'), width=3)
    ic.d.arc((32, 21, 40, 31), 180, 360, fill=hexrgb('g2'), width=1)
    ic.rect(35, 33, 37, 37, 'black', None)
    return ic.finish()


def global_config_full():
    return global_config()


def qubes_top():
    """Qubes Top: the CPU meter's device - grey casing, screen with qube-coloured bars."""
    ic = Icon()
    ic.bevel(3, 8, 44, 42, 'g2', 'white', 'g5', 'black', 1)
    ic.sunken(7, 12, 40, 35, 'g7')
    for y in (17, 22, 27):
        ic.line([(8, y), (39, y)], '#535353')
    bars = [(9, 'red'), (13, 'red'), (17, 'yellow'), (21, 'blue'), (25, 'blue'), (29, 'yellow'), (33, 'green'), (37, 'blue')]
    heights = [6, 9, 14, 18, 12, 8, 15, 20]
    for (x, lab), hgt in zip(bars, heights):
        ic.d.rectangle((x, 34 - hgt, x + 2, 34), fill=hexrgb(shade(LABELS[lab], 1.3)))
    ic.rect(8, 37, 12, 39, 'g3')
    ic.line([(16, 38), (38, 38)], 'g4')
    return ic.finish()


# section icons (grey: a section is not a qube, so no label colour)
def section_apps():
    ic = Icon(); qube_cube(ic, 24, 4, 17, '#bdbdbd')
    ic.poly([(11, 24), (21, 29), (21, 37), (11, 32)], 'g1', 'black')
    ic.poly([(11, 24), (21, 29), (21, 31), (11, 26)], 'g5', 'black')
    return ic.finish()


def section_templates():
    ic = Icon(); qube_cube(ic, 24, 4, 17, '#737373'); _template_plate(ic)
    return ic.finish()


def gear(ic, cx, cy, r, col='g2'):
    import math
    pts = []
    for k in range(16):
        a = k * math.pi / 8
        rr = r if k % 2 == 0 else r - 2
        pts.append((round(cx + rr * math.cos(a)), round(cy + rr * math.sin(a))))
    ic.poly(pts, col)
    ic.d.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=hexrgb('g6'), outline=hexrgb('black'))


def section_service():
    ic = Icon(); qube_cube(ic, 20, 8, 15, '#bdbdbd')
    gear(ic, 35, 12, 8)
    return ic.finish()


def section_system():
    ic = Icon()
    ic.bevel(4, 16, 38, 43, 'g2', 'white', 'g5', 'black', 2)
    for i, y in enumerate((23, 30, 37)):
        ic.sunken(8, y - 1, 30, y + 1, 'g6')
        x = (14, 24, 18)[i]
        ic.bevel(x - 2, y - 3, x + 2, y + 3, 'g1', 'white', 'g5', 'black', 1)
    gear(ic, 36, 12, 9, 'g3')
    return ic.finish()


# qube class icons: the class's shape, faces in the exact Qubes label colour
def _window_on_left(ic):
    ic.poly([(11, 24), (21, 29), (21, 37), (11, 32)], 'g1', 'black')
    ic.poly([(11, 24), (21, 29), (21, 31), (11, 26)], 'g5', 'black')


def cls_appvm(label):
    ic = Icon(); qube_cube(ic, 24, 4, 17, LABELS[label]); _window_on_left(ic)
    return ic.finish()


def _template_plate(ic):
    """A grey stencil plate with a bold T on the cube's right face (the mould)."""
    ic.poly([(26, 25), (38, 19), (38, 33), (26, 39)], 'g1', 'black')
    ic.line([(27, 26), (37, 21)], 'white')
    # T, drawn along the face's 2:1 slant
    ic.line([(28, 28), (36, 24)], 'black', 2)
    ic.line([(32, 27), (32, 35)], 'black', 2)


def cls_templatevm(label):
    ic = Icon(); qube_cube(ic, 24, 4, 17, LABELS[label]); _template_plate(ic)
    return ic.finish()


def cls_dispvm(label):
    """Disposable: the cube with a dashed outline and a flame-like spark (single use)."""
    ic = Icon(); c = LABELS[label]
    k = qube_cube(ic, 22, 8, 15, c)
    # dashes over the outline: every other pixel of the silhouette edge -> background
    edge = [k['T'], k['R'], k['R2'], k['B'], k['L2'], k['L'], k['T']]
    for (x0, y0), (x1, y1) in zip(edge, edge[1:]):
        n = max(abs(x1 - x0), abs(y1 - y0))
        for i in range(0, n + 1):
            if (i // 2) % 2:
                x = round(x0 + (x1 - x0) * i / n); y = round(y0 + (y1 - y0) * i / n)
                ic.px(x, y, 'g2')
    # spark
    ic.poly([(39, 2), (42, 9), (46, 8), (41, 17), (39, 11), (35, 12)], 'yellow')
    return ic.finish()


def cls_standalonevm(label):
    """Standalone: the cube standing on its own grey slab."""
    ic = Icon()
    cx, by = 24, 36                     # slab centre (top face)
    ic.poly([(cx - 21, by), (cx, by - 10), (cx + 21, by), (cx, by + 10)], 'g2')          # top face
    ic.poly([(cx - 21, by), (cx, by + 10), (cx, by + 13), (cx - 21, by + 3)], 'g4')      # front left
    ic.poly([(cx, by + 10), (cx + 21, by), (cx + 21, by + 3), (cx, by + 13)], 'g6')      # front right
    ic.line([(cx - 19, by), (cx, by - 9)], 'white')
    qube_cube(ic, cx, by - 33, 14, LABELS[label])
    return ic.finish()


def cls_servicevm(label):
    ic = Icon(); qube_cube(ic, 20, 8, 15, LABELS[label])
    gear(ic, 36, 12, 8)
    return ic.finish()


CLASSES = {'appvm': cls_appvm, 'templatevm': cls_templatevm, 'dispvm': cls_dispvm,
           'standalonevm': cls_standalonevm, 'servicevm': cls_servicevm}

TOOLS = {
    'cdemotif-qubes-manager': manager, 'cdemotif-qubes-backup': backup, 'cdemotif-qubes-restore': restore,
    'cdemotif-qubes-template-manager': template_manager, 'cdemotif-qubes-template-switcher': template_switcher,
    'cdemotif-qubes-update': update, 'cdemotif-qubes-global-config': global_config,
    'cdemotif-qubes-new-qube': new_qube, 'cdemotif-qubes-policy-editor': policy_editor,
    'cdemotif-qubes-top': qubes_top,
    'cdemotif-qubes-apps': section_apps, 'cdemotif-qubes-templates': section_templates,
    'cdemotif-qubes-service': section_service, 'cdemotif-qubes-system': section_system,
}


def build_all():
    out = {n: f() for n, f in TOOLS.items()}
    for cls, f in CLASSES.items():
        for lab in LABELS:
            out['cdemotif-%s-%s' % (cls, lab)] = f(lab)
    return out


def check_labels(icons):
    """Every class icon must show its exact Qubes label colour (a real area, not a dot)."""
    bad = []
    for name, im in icons.items():
        for cls in CLASSES:
            pre = 'cdemotif-%s-' % cls
            if name.startswith(pre):
                lab = name[len(pre):]
                want = hexrgb(LABELS[lab])[:3]
                n = sum(1 for p in im.getdata() if p[3] == 255 and p[:3] == want)
                if n < 40:
                    bad.append((name, n))
    return bad
