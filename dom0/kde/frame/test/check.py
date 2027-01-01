#!/usr/bin/python3
# check.py OUTDIR: are the frames exactly dom0's colours, and is the title readable on them?
import sys
from PIL import Image
L = dict(red=0xcc0000, orange=0xf57900, yellow=0xedd400, green=0x73d216, gray=0x555753, blue=0x3465a4,
         purple=0x75507b, black=0x000000)
def lum(c):
    f = lambda v: v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return sum(k * f(v / 255) for k, v in zip((.2126, .7152, .0722), c))
def pale(c):
    t = .18 + .20 * lum(c)
    return tuple(round(v + (255 - v) * t) for v in c)
def contrast(a, b):
    a, b = sorted((lum(a), lum(b)))
    return (b + .05) / (a + .05)
near = lambda a, b: max(abs(x - y) for x, y in zip(a, b)) <= (b not in EXACT)
EXACT = {(c >> 16, c >> 8 & 255, c & 255) for c in L.values()}
bad = 0
for name, c in L.items():
    im = Image.open(f"{sys.argv[1]}/{name}.png").convert("RGB")
    full = (c >> 16, c >> 8 & 255, c & 255)
    for state, want, side, bar in (("active", full, (161, 220), (200, 145, 330, 160)),
                                   ("inactive", pale(full), (11, 120), (50, 15, 250, 30))):
        got = im.getpixel(side)
        area = im.crop(bar); n = area.width * area.height
        share = sum(1 for p in area.getdata() if near(p, want)) / n
        text = max(area.getdata(), key=lambda p: contrast(p, want))
        ok = near(got, want) and share > .5 and contrast(text, want) >= 4.5
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {name:7} {state:8} border #%02x%02x%02x, wanted #%02x%02x%02x; "
              f"title {contrast(text, want):.1f}:1, %d%% of the bar in the colour" % (*got, *want, share * 100))
sys.exit(bad > 0)
