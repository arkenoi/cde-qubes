#!/usr/bin/python3
"""make.py OUT: the X server's own pointers as a pointer theme for Wayland, OUT/cde.

CDE uses the pointers that every X server draws from its built-in font "cursor". A Wayland session has no
such font, so they are read from an X server here (DISPLAY; Xvfb will do) and written as Xcursor files:
as they are for size 24 and doubled for 48. The font says of itself: "These glyphs are unencumbered".
Needs python-xlib. SPDX-License-Identifier: MIT
"""
import os
import struct
import sys

from Xlib import X, Xcursorfont, display

# the names that programs ask for on Wayland (CSS) and KDE's and GTK's older ones -> the font's glyph
NAMES = {
    'left_ptr': 'default arrow-default left-arrow top_left_arrow_default context-menu dnd-ask dnd-none copy dnd-copy alias dnd-link link',
    'xterm': 'text ibeam vertical-text',
    'hand2': 'pointer pointing_hand hand openhand grab',
    'watch': 'wait progress left_ptr_watch half-busy',
    'crosshair': 'cross-default color-picker zoom-in zoom-out',
    'plus': 'cell',
    'fleur': 'move all-scroll size_all grabbing closedhand dnd-move dnd-in',
    'question_arrow': 'help whats_this',
    'circle': 'not-allowed no-drop forbidden dnd-no-drop crossed_circle',
    'sb_v_double_arrow': 'ns-resize size_ver split_v row-resize v_double_arrow double_arrow',
    'sb_h_double_arrow': 'ew-resize size_hor split_h col-resize h_double_arrow',
    'top_side': 'n-resize', 'bottom_side': 's-resize', 'left_side': 'w-resize', 'right_side': 'e-resize',
    'top_left_corner': 'nw-resize', 'top_right_corner': 'ne-resize size_bdiag nesw-resize fd_double_arrow',
    'bottom_left_corner': 'sw-resize', 'bottom_right_corner': 'se-resize size_fdiag nwse-resize bd_double_arrow',
    'sb_up_arrow': 'up-arrow',
}


def bitmap(d, font, char, box):
    """the glyph's points in a box (left, top, right, bottom) around the hot spot"""
    left, top, right, bottom = box
    w, h = right - left, bottom - top
    p = d.screen().root.create_pixmap(w, h, 1)
    gc = p.create_gc(foreground=0, background=0, font=font)
    p.fill_rectangle(gc, 0, 0, w, h)
    gc.change(foreground=1)
    p.draw_text(gc, -left, -top, bytes([char]))
    im = p.get_image(0, 0, w, h, X.XYPixmap, 1)
    step = len(im.data) // h
    lsb = d.display.info.bitmap_format_bit_order == 0
    return [[im.data[y * step + x // 8] >> (x % 8 if lsb else 7 - x % 8) & 1 for x in range(w)] for y in range(h)]


def image(size, k, shape, mask, hot):
    """one picture of an Xcursor file, each point k times k; black with a white edge, as the X server draws it"""
    h, w = len(shape) * k, len(shape[0]) * k
    points = b''.join(struct.pack('<I', 0xff000000 if shape[y // k][x // k] else 0xffffffff if mask[y // k][x // k] else 0)
                      for y in range(h) for x in range(w))
    return struct.pack('<9I', 36, 0xfffd0002, size, 1, w, h, hot[0] * k, hot[1] * k, 0) + points


def main(out):
    d = display.Display()
    font = d.open_font('cursor')
    info = font.query()
    metric = {info.min_char_or_byte2 + i: c for i, c in enumerate(info.char_infos)}
    folder = os.path.join(out, 'cde', 'cursors')
    os.makedirs(folder, exist_ok=True)
    glyphs = {n: v for n, v in vars(Xcursorfont).items() if isinstance(v, int) and n != 'num_glyphs'}
    for name, char in glyphs.items():
        both = [metric[char], metric[char + 1]]
        box = (min(c.left_side_bearing for c in both + [both[0]]), -max(c.ascent for c in both),
               max(c.right_side_bearing for c in both), max(c.descent for c in both))
        box = min(box[0], 0), min(box[1], 0), max(box[2], 1), max(box[3], 1)      # the hot spot is in it
        shape, mask = bitmap(d, font, char, box), bitmap(d, font, char + 1, box)
        hot = -box[0], -box[1]
        pictures = [image(24, 1, shape, mask, hot), image(48, 2, shape, mask, hot)]
        at, toc = 16 + 12 * len(pictures), b''
        for size, p in zip((24, 48), pictures):
            toc += struct.pack('<3I', 0xfffd0002, size, at)
            at += len(p)
        with open(os.path.join(folder, name), 'wb') as f:
            f.write(b'Xcur' + struct.pack('<3I', 16, 0x10000, len(pictures)) + toc + b''.join(pictures))
    for name, others in NAMES.items():
        for other in others.split():
            if other not in glyphs and not os.path.lexists(os.path.join(folder, other)):
                os.symlink(name, os.path.join(folder, other))
    with open(os.path.join(out, 'cde', 'index.theme'), 'w') as f:
        f.write("[Icon Theme]\nName=cde\nComment=The X server's own pointers, as on CDE\n")
    print(len(glyphs), 'pointers,', len(os.listdir(folder)), 'names')


main(sys.argv[1])
