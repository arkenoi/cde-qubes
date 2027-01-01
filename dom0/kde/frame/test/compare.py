#!/usr/bin/python3
# compare.py OUTDIR REFERENCE: the focused frame against the one Motif's mwm drew (mwm.py), pixel by pixel, for every label.
# Left out: the text in the title. Allowed: 2 steps of 255, because Motif computes its shades in whole numbers.
import sys
from PIL import Image
out, ref = sys.argv[1:]; X, Y, W, H = 158, 138, 283, 144   # the frame of the dialog, with 6 pixels of border and 17 of title
bad = 0
for name in ("red", "orange", "yellow", "green", "gray", "blue", "purple", "black"):
    ours, mwm = (Image.open(f"{d}/{name}.png").convert("RGB") for d in (out, ref))
    wrong = []; seen = 0
    for y in range(H):
        for x in range(W):
            if 6 <= x < W - 6 and 23 <= y < H - 6 or 24 <= x < W - 41 and 7 <= y < 22: continue
            a, b = ours.getpixel((X + x, Y + y)), mwm.getpixel((X + x, Y + y)); seen += 1
            if max(abs(i - j) for i, j in zip(a, b)) > 2: wrong.append((x, y, "#%02x%02x%02x" % a, "#%02x%02x%02x" % b))
    bad += bool(wrong)
    print("BAD" if wrong else "ok ", f"{name:7} {seen - len(wrong)} of {seen} pixels as in mwm", *wrong[:12])
sys.exit(bad > 0)
