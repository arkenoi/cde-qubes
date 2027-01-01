#!/usr/bin/python3
"""label-frame.py: gives a qube's Wayland windows KWin's own frame, in the label's colour and with the qube's name in the title.

    label-frame.py --name QUBE --scheme LABEL.colors --socket PATH [--full-screen] [--log FILE] [COMMAND...]        in dom0
    label-frame.py --answer --socket PATH [COMMAND...]                                                              in the qube

It stands between one program in dom0 that shows a qube's windows (and can only talk to it) and KWin. Everything passes
through unchanged, apart from this, all of it as Qubes' GUI daemon does on X11:
- for each window it asks KWin for a frame with the colour scheme LABEL.colors, and "[QUBE] " goes in front of the title
- the frame goes around all of the program's surface, also around what it calls its shadow, and around a border that it says it has outside of that
- menus and other pop-ups, parts of a window that reach out of it, and what is dragged, get a line of 2 pixels in the label's colour along their edges
- a window that wants the full screen is maximized instead, unless --full-screen is given; the user can still make it full screen in KWin
- only the interfaces in PASS are offered: what KWin has for panels, lock screens and the like could show something without a mark
Name and colour come from dom0's command line, never from what passes through.
--log FILE writes down the kinds of messages with their numbers and sizes, without any text, to see how a program behaves.
With --answer it only tells programs that ask that they needn't draw a title bar of their own; nothing in dom0 relies on it.
Runs as the user, in dom0 one process for each qube. With COMMAND it starts that with WAYLAND_DISPLAY set, and ends with it.
SPDX-License-Identifier: MIT"""
import argparse
import array
import configparser
import functools
import json
import os
import selectors
import signal
import socket
import struct
import subprocess
import sys

P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'protocols.json')))
OWN = 1024              # object numbers that we keep for ourselves: 2 to OWN + 1. The program's own are moved up by OWN.
SERVER = 0xff000000     # from here on KWin gives the numbers
XDG, KDE, PALETTE = 'zxdg_decoration_manager_v1', 'org_kde_kwin_server_decoration_manager', 'org_kde_kwin_server_decoration_palette_manager'
COMPOSITOR, SUB, PIXEL, PORTER = 'wl_compositor', 'wl_subcompositor', 'wp_single_pixel_buffer_manager_v1', 'wp_viewporter'
ICONS = 'xdg_toplevel_icon_manager_v1'
NEED = (XDG, PALETTE, COMPOSITOR, SUB, PIXEL, PORTER)       # of KWin, for our own use
PASS = set("""wl_compositor wl_subcompositor wl_shm wl_seat wl_output wl_data_device_manager wl_fixes xdg_wm_base zxdg_output_manager_v1 xdg_activation_v1
    zwp_linux_dmabuf_v1 wp_linux_drm_syncobj_manager_v1 zwp_linux_explicit_synchronization_v1 wl_drm wp_viewporter wp_single_pixel_buffer_manager_v1
    wp_fractional_scale_manager_v1 wp_presentation wp_fifo_manager_v1 wp_commit_timing_manager_v1 wp_tearing_control_manager_v1 wp_content_type_manager_v1
    wp_color_manager_v1 wp_color_representation_manager_v1 wp_alpha_modifier_v1 wp_cursor_shape_manager_v1 zwp_primary_selection_device_manager_v1
    zwp_relative_pointer_manager_v1 zwp_pointer_constraints_v1 zwp_pointer_gestures_v1 zwp_tablet_manager_v2 zwp_text_input_manager_v1 zwp_text_input_manager_v2
    zwp_text_input_manager_v3 zwp_idle_inhibit_manager_v1 zxdg_exporter_v2 zxdg_importer_v2 xdg_wm_dialog_v1""".split())
LINE = 2                # pixels, as BORDER_WIDTH of Qubes' GUI daemon
U = struct.Struct('=I')


@functools.lru_cache(None)
def op(interface, name, kind='request'):
    return [m[0] for m in P[interface][kind]].index(name)


@functools.lru_cache(None)
def shape(sig):
    """of a message without strings and lists: its size, where its object numbers are, and where the new one is"""
    words = sig.replace('h', '')
    if 's' in sig or 'a' in sig:
        return None, (), None
    return 4 * len(words), tuple(4 * i for i, c in enumerate(words) if c in 'on'), 4 * words.index('n') if 'n' in words else None


def text(s):
    b = s + b'\0'
    return U.pack(len(b)) + b + b'\0' * (-len(b) % 4)


def label_colour(scheme):
    c = configparser.RawConfigParser(strict=False)
    c.read(scheme)
    return tuple(int(v) * 0x01010101 for v in c['WM']['activeBackground'].split(',')[:3])


def message(obj, opcode, body=b''):
    return struct.pack('=II', obj, (len(body) + 8) << 16 | opcode) + body


class Pipe:
    """one direction: what was read and not yet understood, and what couldn't be written yet"""
    def __init__(self, src, dst):
        self.src, self.dst, self.data, self.out = src, dst, b'', []

    def read(self):
        fds = array.array('i')
        data, anc, flags, _ = self.src.recvmsg(65536, socket.CMSG_SPACE(253 * 4), socket.MSG_CMSG_CLOEXEC)
        for level, kind, d in anc:
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                fds.frombytes(d[:len(d) - len(d) % 4])
        if not data or flags & socket.MSG_CTRUNC:
            raise EOFError
        self.data += data
        return list(fds)

    def messages(self):
        pos, d = 0, self.data
        while len(d) - pos >= 8:
            obj, so = struct.unpack_from('=II', d, pos)
            size = so >> 16
            if size < 8 or size % 4:
                raise ValueError('not Wayland')
            if len(d) - pos < size:
                break
            yield obj, so & 0xffff, d[pos + 8:pos + size]
            pos += size
        self.data = d[pos:]

    def write(self, data, fds=()):
        if data or fds:
            self.out.append((data, list(fds)))
        self.flush()

    def flush(self):
        while self.out:
            data, fds = self.out[0]
            if len(fds) > 28 and len(data) > 1:         # libwayland takes no more at once
                self.out[0:1] = [(data[:1], fds[:28]), (data[1:], fds[28:])]
                continue
            try:
                if data:
                    n = self.dst.sendmsg([data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array('i', fds))] if fds else [])
                else:
                    self.out[1:2] = [(self.out[1][0], fds + self.out[1][1])] if len(self.out) > 1 else []
                    if len(self.out) == 1:
                        return          # open files without data wait for the next data
                    n = 0
            except BlockingIOError:
                return
            for f in fds if data else ():
                os.close(f)
            if n < len(data):
                self.out[0] = (data[n:], [])
            else:
                self.out.pop(0)


class Surface:
    """what decides how large a wl_surface is, and where it belongs"""
    def __init__(self):
        self.buffer, self.scale, self.turned, self.source, self.dest = None, 1, 0, None, None       # as last asked for
        self.size = None            # as of the last commit
        self.role = None            # 'window', 'popup', 'drag', 'cursor' or 'part'
        self.parent, self.at, self.next_at = None, (0, 0), (0, 0)       # of a part
        self.parts, self.new = [], True         # new: it doesn't show before its parent's next commit
        self.drawn, self.line = None, []        # the size for which the line is drawn, and our objects for it
        self.xdg = self.top = None              # the xdg_surface, the xdg_toplevel
        self.geometry, self.margin, self.big, self.limits = None, (0, 0, 0, 0), False, {}

    def committed(self):
        if self.buffer is None:
            self.size = None
        elif self.dest or self.source:
            self.size = self.dest or self.source
        else:
            self.size = tuple(-(-v // self.scale) for v in (self.buffer[::-1] if self.turned else self.buffer))


class Session:
    def __init__(self, program, kwin, name, scheme, full=False, log=None):
        self.up, self.down = Pipe(program, kwin), Pipe(kwin, program)
        self.answer, self.name, self.scheme = name is None, (name or '').encode(), (scheme or '').encode()
        self.kind = {1: 'wl_display'}           # the program's objects, by its own numbers
        self.version = {1: 1}
        self.local = {}                         # those that only we know: number -> what it is
        self.held = set()                       # their numbers that KWin hasn't given back yet
        self.frames = {}                        # xdg_toplevel: our objects for it
        self.s, self.of = {}, {}                # wl_surface: what we know of it; anything else that belongs to one: its wl_surface
        self.buffer, self.anchor = {}, {}       # wl_buffer or its maker: size; xdg_positioner: its rectangle
        self.full, self.log = full, log
        self.free, self.managers, self.offered = [], {}, False
        self.hello()

    # ---------------------------------------------------------------- our own objects at KWin
    def hello(self):
        """Object numbers must be used without gaps, so ours are taken first, by requests that end by themselves."""
        k = self.up.dst
        k.settimeout(30)
        names, gone = {}, set()
        k.sendall(message(1, op('wl_display', 'get_registry'), U.pack(2)))
        for first in range(3, OWN + 2, 256):
            mine = range(first, min(first + 256, OWN + 2))
            k.sendall(b''.join(message(1, op('wl_display', 'sync'), U.pack(i)) for i in mine))
            while mine[-1] not in gone:
                d = k.recv(65536)
                if not d:
                    raise EOFError
                self.down.data += d
                for obj, code, body in self.down.messages():
                    if obj == 2 and code == op('wl_registry', 'global', 'event'):
                        n, size = struct.unpack_from('=II', body)
                        names[body[8:8 + size - 1].decode()] = n
                    elif obj == 1 and code == op('wl_display', 'delete_id', 'event'):
                        gone.add(U.unpack(body)[0])
        self.free = sorted(gone, reverse=True)
        if self.answer:
            return
        if not all(what in names for what in NEED):         # rather no window than one without its label
            raise ValueError('KWin offers no frames in a given colour')
        for what in NEED + (ICONS,) * (ICONS in names):
            i = self.managers[what] = self.free.pop()
            k.sendall(message(2, 0, U.pack(names[what]) + text(what.encode()) + struct.pack('=II', 1, i)))
        self.colour, self.nowhere = self.free.pop(), self.free.pop()
        k.sendall(message(self.managers[PIXEL], op(PIXEL, 'create_u32_rgba_buffer'), struct.pack('=IIIII', self.colour, *label_colour(self.scheme.decode()), 0xffffffff))
                  + message(self.managers[COMPOSITOR], op(COMPOSITOR, 'create_region'), U.pack(self.nowhere)))
        if ICONS in names:                                  # the lock that Qubes shows for a qube of this label; dom0 has the picture
            self.icon = self.free.pop()
            label = os.path.basename(self.scheme.decode()).rsplit('.', 1)[0]
            k.sendall(message(self.managers[ICONS], op(ICONS, 'create_icon'), U.pack(self.icon))
                      + message(self.icon, op('xdg_toplevel_icon_v1', 'set_name'), text(('appvm-' + label).encode())))

    def take(self, n):
        if len(self.free) < n:
            raise ValueError('too many windows')
        return [self.free.pop() for _ in range(n)]

    def frame(self, toplevel, xdg_surface):
        if self.answer:
            return b''
        d, p = self.take(2)
        own = [(d, op('zxdg_toplevel_decoration_v1', 'destroy')), (p, op('org_kde_kwin_server_decoration_palette', 'release'))]
        out = (message(self.managers[XDG], op(XDG, 'get_toplevel_decoration'), struct.pack('=II', d, toplevel + OWN))
               + message(d, op('zxdg_toplevel_decoration_v1', 'set_mode'), U.pack(2))
               + message(self.managers[PALETTE], op(PALETTE, 'create'), struct.pack('=II', p, self.of[xdg_surface] + OWN))
               + message(p, op('org_kde_kwin_server_decoration_palette', 'set_palette'), text(self.scheme)))
        if ICONS in self.managers:
            out += message(self.managers[ICONS], op(ICONS, 'set_icon'), struct.pack('=II', toplevel + OWN, self.icon))
        self.frames[toplevel] = own
        return out + self.title(toplevel, b'') + self.program_name(toplevel, b'')

    def title(self, toplevel, title):
        t = (b'[' + self.name + b'] ' + title)[:2000].decode(errors='ignore').encode()
        return message(toplevel + OWN, op('xdg_toplevel', 'set_title'), text(t))

    def program_name(self, toplevel, name):
        return message(toplevel + OWN, op('xdg_toplevel', 'set_app_id'), text((self.name + b':' + name)[:500].decode(errors='ignore').encode()))

    # ---------------------------------------------------------------- what would show without a frame
    def line(self, n, want):
        """Four strips of the label's colour along the edges of surface n, above whatever else belongs to it; they show with its next commit."""
        f, out = self.s[n], b''
        size = f.size if want else None
        if size == f.drawn:
            return b''
        if not f.line:
            for _ in range(4):
                s, sub, port = self.take(3)
                f.line.append((s, sub, port))
                out += (message(self.managers[COMPOSITOR], op(COMPOSITOR, 'create_surface'), U.pack(s))
                        + message(s, op('wl_surface', 'set_input_region'), U.pack(self.nowhere))
                        + message(self.managers[SUB], op(SUB, 'get_subsurface'), struct.pack('=III', sub, s, n + OWN))
                        + message(self.managers[PORTER], op(PORTER, 'get_viewport'), struct.pack('=II', port, s)))
        f.drawn, (w, h), t = size, size or (1, 1), LINE
        for (s, sub, port), (x, y, a, b) in zip(f.line, ((0, 0, w, t), (0, h - t, w, t), (0, 0, t, h), (w - t, 0, t, h))):
            out += (message(sub, op('wl_subsurface', 'set_position'), struct.pack('=ii', x, y)) + message(port, op('wp_viewport', 'set_destination'), struct.pack('=ii', max(a, 1), max(b, 1)))
                    + message(s, op('wl_surface', 'attach'), struct.pack('=Iii', self.colour if size else 0, 0, 0)) + message(s, op('wl_surface', 'damage'), struct.pack('=iiii', 0, 0, max(w, h), max(w, h)))
                    + message(s, op('wl_surface', 'commit')))
        return out

    def no_line(self, n):
        f = self.s[n]
        own, f.line, f.drawn = f.line, [], None
        return b''.join(message(port, op('wp_viewport', 'destroy')) + message(sub, op('wl_subsurface', 'destroy')) + message(s, op('wl_surface', 'destroy')) for s, sub, port in own)

    def parts(self, n, x, y, room, skip):
        """the lines for those parts of a window or pop-up that reach out of its room"""
        out = b''
        for i in self.s[n].parts:
            f = self.s[i]
            if f.new:
                continue
            px, py = x + f.at[0], y + f.at[1]
            outside = bool(f.size) and not (room and px >= room[0] and py >= room[1] and px + f.size[0] <= room[2] and py + f.size[1] <= room[3])
            out += self.parts(i, px, py, room, skip)
            change = self.line(i, outside)
            out += change + (message(i + OWN, op('wl_surface', 'commit')) if change and i != skip else b'')
        return out

    def commit(self, n):
        """before the program's own commit of surface n"""
        f = self.s[n]
        f.committed()
        for i in f.parts:
            self.s[i].at, self.s[i].new = self.s[i].next_at, False
        root, above = n, set()
        while self.s[root].role == 'part' and self.s[root].parent in self.s and root not in above:
            above.add(root)
            root = self.s[root].parent
        t, out = self.s[root], b''
        room = (0, 0) + t.size if t.size else None
        if room and t.role == 'window' and t.geometry:
            x, y, w, h = t.geometry
            room = min(0, x), min(0, y), max(room[2], x + w), max(room[3], y + h)
        if root == n and f.role == 'window' and f.size:
            whole = room[0], room[1], room[2] - room[0], room[3] - room[1]
            x, y, w, h = f.geometry or whole
            if not f.big:
                margin = x - whole[0], y - whole[1], whole[2] - w, whole[3] - h
                if margin != f.margin:
                    f.margin = margin
                    out += b''.join(self.limit(f, name) for name in f.limits)
            out += message(f.xdg + OWN, op('xdg_surface', 'set_window_geometry'), struct.pack('=iiii', *whole))
        elif root == n:
            out += self.line(n, bool(f.size) and (f.role in ('popup', 'drag') or f.role == 'cursor' and max(f.size) > 128))
        return out + (self.parts(root, 0, 0, room, n) if room else b'')         # without a picture of its own it shows no parts

    def limit(self, f, name):
        w, h = f.limits[name]
        return message(f.top + OWN, op('xdg_toplevel', name), struct.pack('=ii', w and w + f.margin[2], h and h + f.margin[3]))

    def follow(self, obj, kind, name, body, made):
        """What has to be known for that. Gives the messages that go to KWin in place of this one."""
        ints = lambda at, n: struct.unpack_from('=%di' % n, body, at)
        number = obj + OWN if obj < SERVER else obj
        same = message(number, self.code, self.moved)
        if kind == 'wl_shm_pool' and name == 'create_buffer':
            self.buffer[made[0]] = ints(8, 2)
        elif kind == 'zwp_linux_buffer_params_v1' and name in ('create', 'create_immed'):
            self.buffer[made[0] if made else obj] = ints(4 if made else 0, 2)
        elif kind == 'wp_single_pixel_buffer_manager_v1' and made:
            self.buffer[made[0]] = (1, 1)
        elif kind == 'wl_drm' and made:
            self.buffer[made[0]] = ints(8, 2)
        elif kind == 'wl_compositor' and name == 'create_surface':
            self.s[made[0]] = Surface()
        elif kind == 'wp_viewporter' and made:
            self.of[made[0]] = U.unpack_from(body, 4)[0]
        elif kind == 'wp_viewport' and self.of.get(obj) in self.s:
            f = self.s[self.of[obj]]
            if name in ('set_destination', 'destroy'):
                f.dest = ints(0, 2) if name == 'set_destination' and ints(0, 1)[0] > 0 else None
            if name in ('set_source', 'destroy'):
                f.source = tuple(-(-v // 256) for v in ints(8, 2)) if name == 'set_source' and ints(8, 1)[0] > 0 else None
        elif kind == 'wl_surface':
            f = self.s[obj]
            if name == 'attach':
                i = U.unpack_from(body)[0]
                f.buffer = self.buffer[i] if i else None
                if f.role in ('window', 'popup', 'part'):       # nothing moves out of its frame this way
                    return message(number, op(kind, name), self.moved[:4] + bytes(8))
            elif name == 'offset' and f.role in ('window', 'popup', 'part'):
                return b''
            elif name == 'set_buffer_scale':
                f.scale = max(ints(0, 1)[0], 1)
            elif name == 'set_buffer_transform':
                f.turned = ints(0, 1)[0] & 1
            elif name == 'commit':
                return self.commit(obj) + same
            elif name == 'destroy':
                out = self.no_line(obj)
                if f.parent in self.s and obj in self.s[f.parent].parts:
                    self.s[f.parent].parts.remove(obj)
                for i in f.parts:
                    self.s[i].parent = None
                del self.s[obj]
                return out + same
        elif kind == 'wl_subcompositor' and made:
            child, parent = struct.unpack_from('=II', body, 4)
            f = self.s[child]
            f.role, f.parent, f.at, f.next_at, f.new = 'part', parent, (0, 0), (0, 0), True
            self.s[parent].parts.append(child)
            self.of[made[0]] = child
            return same + b''.join(message(sub, op('wl_subsurface', 'place_above'), U.pack(child + OWN)) for _, sub, _ in self.s[parent].line)      # ours stay on top
        elif kind == 'wl_subsurface' and self.of.get(obj) in self.s:
            f = self.s[self.of[obj]]
            if name == 'set_position':
                f.next_at = ints(0, 2)
            elif name == 'destroy' and f.parent in self.s:
                self.s[f.parent].parts.remove(self.of[obj])
                f.parent = None
        elif kind == 'xdg_wm_base' and name == 'get_xdg_surface':
            self.of[made[0]] = n = U.unpack_from(body, 4)[0]
            self.s[n].xdg = made[0]
        elif kind == 'xdg_surface':
            f = self.s[self.of[obj]]
            if name == 'get_toplevel':
                f.role, f.top = 'window', made[0]
                self.of[made[0]] = self.of[obj]
                return same + self.frame(made[0], obj)
            if name == 'get_popup':
                f.role = 'popup'
                self.of[made[0]] = self.of[obj]
                parent, positioner = struct.unpack_from('=II', body, 4)
                f.parent = self.of.get(parent)
                return self.place(f, positioner) + same
            if name == 'set_window_geometry' and f.role == 'window':
                f.geometry = ints(0, 4)
                return b''
        elif kind == 'xdg_popup' and name == 'reposition':
            return self.place(self.s[self.of[obj]], U.unpack_from(body)[0]) + same
        elif kind == 'xdg_positioner' and name == 'set_anchor_rect':
            self.anchor[obj] = ints(0, 4)
        elif kind == 'xdg_toplevel':
            f = self.s[self.of[obj]]
            if name == 'set_title':
                return self.title(obj, body[4:4 + U.unpack_from(body)[0] - 1])
            if name == 'set_app_id':
                return self.program_name(obj, body[4:4 + U.unpack_from(body)[0] - 1])
            if name in ('set_fullscreen', 'unset_fullscreen') and not self.full:
                return message(number, op(kind, name.replace('fullscreen', 'maximized')))
            if name in ('set_min_size', 'set_max_size'):
                f.limits[name] = ints(0, 2)
                return self.limit(f, name)
            if name == 'destroy':           # the frame goes before its window
                return b''.join(message(i, how) for i, how in self.frames.pop(obj)) + same
        elif kind == 'wl_data_device' and name == 'start_drag' and U.unpack_from(body, 8)[0]:
            self.s[U.unpack_from(body, 8)[0]].role = 'drag'
        elif kind in ('wl_pointer', 'zwp_tablet_tool_v2') and name == 'set_cursor' and U.unpack_from(body, 4)[0]:
            self.s[U.unpack_from(body, 4)[0]].role = 'cursor'
        return same

    def place(self, popup, positioner):
        """A program counts from the corner of its window without the shadow; for KWin the shadow is part of the window."""
        m = self.s[popup.parent].margin if popup.parent in self.s else (0, 0)
        x, y, w, h = self.anchor.get(positioner, (0, 0, 0, 0))
        return message(positioner + OWN, op('xdg_positioner', 'set_anchor_rect'), struct.pack('=iiii', x + m[0], y + m[1], w, h)) if any(m[:2]) else b''

    def sizes(self, obj, kind, name, body):
        """the same the other way: what KWin says about a window's size and a pop-up's place"""
        f = self.s.get(self.of.get(obj))
        if f and kind == 'xdg_toplevel' and name == 'configure':
            w, h, n = struct.unpack_from('=iiI', body)
            f.big = any(v in (1, 2) for v in struct.unpack_from('=%dI' % (n // 4), body, 12))         # maximized, full screen: programs leave the shadow out
            if not f.big:
                return struct.pack('=ii', w and max(w - f.margin[2], 1), h and max(h - f.margin[3], 1)) + body[8:]
        if f and kind == 'xdg_popup' and name == 'configure' and f.parent in self.s:
            m = self.s[f.parent].margin
            x, y = struct.unpack_from('=ii', body)
            return struct.pack('=ii', x - m[0], y - m[1]) + body[8:]
        return body

    # ---------------------------------------------------------------- numbers
    def convert(self, body, sig, new, up):
        """the body with its object numbers moved; the new object, if any"""
        size, objects, at = shape(sig)
        if size is not None:                    # nothing of variable length in it: most messages by far
            if len(body) != size:
                raise ValueError('a message of another length')
            if not objects:
                return body, None
            out = bytearray(body)
            for pos in objects:
                v = U.unpack_from(body, pos)[0]
                if 1 < v < SERVER:
                    if not up and v < OWN + 2:
                        raise ValueError('one of our own objects')
                    U.pack_into(out, pos, v + OWN if up else v - OWN)
            return bytes(out), (U.unpack_from(body, at)[0], new) if at is not None else None
        out, pos, made, named = bytearray(body), 0, None, None
        for c in sig:
            if c == 'h':
                continue
            v = U.unpack_from(body, pos)[0]
            if c in 'on':
                if c == 'n':
                    made = (v, new or named)
                if 1 < v < SERVER:
                    if not up and v < OWN + 2:
                        raise ValueError('one of our own objects')
                    U.pack_into(out, pos, v + OWN if up else v - OWN)
            elif c in 'sa':
                if c == 's' and v:
                    named = bytes(body[pos + 4:pos + 4 + v - 1]).decode(errors='replace')
                pos += (v + 3) // 4 * 4
            pos += 4
        if pos != len(body):
            raise ValueError('a message of another length')
        return bytes(out), made

    def note(self, way, obj, kind, name, sig, body):
        if self.log and name not in ('motion', 'key', 'modifiers', 'frame', 'button', 'axis'):     # nor what the user does
            n = '' if 's' in sig or 'a' in sig else ' '.join(map(str, struct.unpack('=%di' % (len(body) // 4), body)))
            print(way, kind, obj, name, n, file=self.log, flush=True)

    # ---------------------------------------------------------------- from the program to KWin
    def from_program(self):
        fds, out, back = self.up.read(), b'', b''
        for obj, code, body in self.up.messages():
            if obj in self.local:
                a, b = self.ask_local(obj, code, body)
                out += a ; back += b
                continue
            kind = self.kind[obj]
            name, sig, new, since = P[kind]['request'][code]
            new_body, made = self.convert(body, sig, new, True)
            number = obj if obj == 1 else obj + OWN if obj < SERVER else obj
            if kind == 'wl_registry' and name == 'bind' and made[1] in (XDG, KDE):
                a, b = self.make_local(made[0], made[1])
                out += a ; back += b
                continue
            if kind == 'wl_registry' and not self.answer and made[1] not in PASS:       # asked for although it wasn't offered
                raise ValueError('not for qubes: ' + str(made[1]))
            if since > self.version.get(obj, since):        # the preview's host tidies up with newer requests than were agreed; KWin would end the connection
                if made:
                    raise ValueError('%s.%s is newer than agreed' % (kind, name))
                continue
            if made:
                if made[1] not in P:
                    raise ValueError('unknown interface ' + str(made[1]))
                self.kind[made[0]] = made[1]
                self.version[made[0]] = U.unpack(body[-8:-4])[0] if name == 'bind' and kind == 'wl_registry' else self.version.get(obj, 1)
            self.note('>', obj, kind, name, sig, body)
            if self.answer:
                out += message(number, code, new_body)
                continue
            self.moved, self.code = new_body, code
            out += message(number, code, new_body) if obj == 1 or kind == 'wl_registry' else self.follow(obj, kind, name, body, made)
        self.up.write(out, fds)
        self.down.write(back)

    # the two protocols that ask who draws the title bar are answered here
    def make_local(self, number, what):
        self.local[number], self.kind[number] = what, None
        self.held.add(number)
        hold = message(1, op('wl_display', 'sync'), U.pack(number + OWN))       # KWin's numbers must have no gap
        return hold, message(number, op(KDE, 'default_mode', 'event'), U.pack(2)) if what == KDE else b''

    def ask_local(self, obj, code, body):
        what = self.local[obj]
        name, sig, new, _ = P[what]['request'][code]
        if new:
            i = U.unpack_from(body)[0]
            a, _ = self.make_local(i, new)
            return a, message(i, 0, U.pack(2))          # both: event 0, and 2 is "the compositor draws it"
        if name in ('destroy', 'release'):
            del self.local[obj]
            return b'', b'' if obj in self.held else self.forget(obj)
        return b'', message(obj, 0, U.pack(2)) if name in ('set_mode', 'unset_mode', 'request_mode') else b''

    def forget(self, number):
        for d in (self.kind, self.version, self.of, self.buffer, self.anchor):
            d.pop(number, None)
        return message(1, op('wl_display', 'delete_id', 'event'), U.pack(number))

    # ---------------------------------------------------------------- from KWin to the program
    def from_kwin(self):
        fds, out = self.down.read(), b''
        for obj, code, body in self.down.messages():
            if obj == 1 and code == op('wl_display', 'delete_id', 'event'):
                i = U.unpack(body)[0]
                if i < OWN + 2:
                    self.free.append(i)
                elif i - OWN in self.held:
                    self.held.remove(i - OWN)
                    out += b'' if i - OWN in self.local else self.forget(i - OWN)
                else:
                    out += self.forget(i - OWN)
                continue
            if 1 < obj < OWN + 2:
                continue                                # for us: the frame's answer, new globals
            mine = obj if obj == 1 or obj >= SERVER else obj - OWN
            if mine in self.local:
                continue
            kind = self.kind.get(mine)
            if kind is None:
                continue
            name, sig, new, _ = P[kind]['event'][code]
            if obj == 1 and name == 'error':
                print('label-frame: KWin:', body[12:].split(b'\0')[0].decode(errors='replace'), file=sys.stderr)
                i = U.unpack_from(body)[0]
                out += message(1, code, U.pack(i - OWN if OWN + 2 <= i < SERVER else i if i >= SERVER else 1) + body[4:])
                continue
            if kind == 'wl_registry' and name == 'global':
                new = lambda i, what, v: message(mine, code, U.pack(i) + text(what.encode()) + U.pack(v))
                if self.answer and not self.offered:
                    self.offered = True                 # whether or not the other side has them
                    out += new(0xfffffff0, XDG, 1) + new(0xfffffff1, KDE, 1)
                what = body[8:8 + U.unpack_from(body, 4)[0] - 1].decode(errors='replace')
                if what in P and (what not in (XDG, KDE) if self.answer else what in PASS):     # nor versions newer than we know
                    out += new(U.unpack_from(body)[0], what, min(U.unpack(body[-4:])[0], P[what]['version']))
                continue
            new_body, made = self.convert(body, sig, new, False)
            if kind in ('xdg_toplevel', 'xdg_popup') and name == 'configure' and not self.answer:
                new_body = self.sizes(mine, kind, name, new_body)
            if made:
                i = made[0] if made[0] >= SERVER else made[0] - OWN
                self.kind[i], self.version[i] = made[1], self.version.get(mine, 1)
            self.note('<', mine, kind, name, sig, body)
            if kind == 'zwp_linux_buffer_params_v1' and made:
                self.buffer[made[0]] = self.buffer.get(mine)
            out += message(mine, code, new_body)
        self.down.write(out, fds)


def serve(program, name, scheme, full, log):
    kwin = socket.socket(socket.AF_UNIX)
    d = os.environ.get('WAYLAND_DISPLAY', 'wayland-0')
    kwin.connect(d if d.startswith('/') else os.path.join(os.environ['XDG_RUNTIME_DIR'], d))
    s = Session(program, kwin, name, scheme, full, open(log, 'a') if log else None)
    sel = selectors.DefaultSelector()
    for sock in (program, kwin):
        sock.setblocking(False)
        sel.register(sock, selectors.EVENT_READ)
    while True:
        for key, mask in sel.select():
            if mask & selectors.EVENT_WRITE:
                (s.up if key.fileobj is kwin else s.down).flush()
            if mask & selectors.EVENT_READ:
                s.from_program() if key.fileobj is program else s.from_kwin()
        for sock, pipe in ((kwin, s.up), (program, s.down)):
            sel.modify(sock, selectors.EVENT_READ | (selectors.EVENT_WRITE if pipe.out and pipe.out[0][0] else 0))


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--name')
    a.add_argument('--scheme')
    a.add_argument('--answer', action='store_true')
    a.add_argument('--full-screen', action='store_true')
    a.add_argument('--log')
    a.add_argument('--socket', required=True)
    a.add_argument('command', nargs=argparse.REMAINDER)
    a = a.parse_args()
    if a.answer == bool(a.name and a.scheme):
        sys.exit('label-frame: either --name and --scheme, or --answer')
    if a.answer:
        global OWN
        OWN = 1             # the list of interfaces is all that it asks for itself
    os.umask(0o077)
    if os.path.exists(a.socket):
        os.unlink(a.socket)
    listen = socket.socket(socket.AF_UNIX)
    listen.bind(a.socket)
    listen.listen()
    child = subprocess.Popen(a.command, env=dict(os.environ, WAYLAND_DISPLAY=os.path.abspath(a.socket))) if a.command else None
    if child:
        def ended(*_):
            if child.poll() is not None:
                if os.path.exists(a.socket):
                    os.unlink(a.socket)
                os._exit(child.returncode & 0xff)
        signal.signal(signal.SIGCHLD, ended)
    while True:
        program, _ = listen.accept()
        if os.fork() == 0:          # one process for each connection: what one does wrong ends only that one
            signal.signal(signal.SIGCHLD, signal.SIG_DFL)
            listen.close()
            try:
                serve(program, a.name, a.scheme, a.full_screen, a.log)
            except (EOFError, ConnectionError):
                os._exit(0)
            except (ValueError, KeyError, IndexError, struct.error, OSError) as e:
                print('label-frame:', (a.name or 'answers') + ':', repr(e), file=sys.stderr)
                os._exit(1)
        program.close()


if __name__ == '__main__':
    main()
