#!/usr/bin/python3
"""label-frame.py: gives a qube's Wayland windows KWin's own frame, in the label's colour and with the qube's name in the title.

    label-frame.py --name QUBE --scheme LABEL.colors --socket PATH [--full-screen] [--log FILE] [COMMAND...]        in dom0
                   [--copy-keys Ctrl-Shift-c] [--paste-keys Ctrl-Shift-v] [--clipboard-size 64000]
    label-frame.py --answer --socket PATH [COMMAND...]                                                              in the qube

It stands between one program in dom0 that shows a qube's windows (and can only talk to it) and KWin. What passes, passes
unchanged, apart from this, most of it as Qubes' GUI daemon does on X11:
- for each window it asks KWin for a frame with the colour scheme LABEL.colors, and "[QUBE] " goes in front of the title
- the frame goes around everything that the program draws for a window: its surface, its shadow, every part that reaches out. Behind it all is black,
  so nothing of other windows shows through. If KWin gives a window no frame, it gets the line of pop-ups
- menus and other pop-ups get a line of 2 pixels in the label's colour around everything, lie wholly on the screen, and don't fill it
- a window that wants the full screen is maximized instead, and its program believes that it has it, unless --full-screen is given; the user can
  still make it full screen in KWin
- mouse pointers are KWin's own shapes, or pictures of at most 32 x 32 that touch the place where the mouse points; otherwise there's an arrow
- nothing is larger than 16384 x 6144; titles are ASCII, unless --utf8-titles is given
- the clipboard is one of this qube's own, for the programs behind the same label-frame.py; KWin's is for dom0. Dragging with the mouse from one
  window to another ends here
- text goes to other qubes as Qubes has it: when the user presses Ctrl+Shift+C in a window of this qube, what the qube has copied goes to Qubes'
  clipboard in dom0, and with Ctrl+Shift+V, if the policy allows it, from there into the qube's own, and dom0's is emptied. The keys come from KWin,
  and the program doesn't hear of them
- only the interfaces in PASS are offered
Name and colour come from dom0's command line, never from what passes through. What the program asks for a surface is kept here until the program
commits it, and every part is committed together with its window, so that what is known here is what KWin shows.
--log FILE writes down the kinds of messages with their numbers and sizes, without any text, to see how a program behaves.
With --answer it only tells programs that ask that they needn't draw a title bar of their own; nothing in dom0 relies on it.
Runs as the user, in dom0 one process for each qube. With COMMAND it starts that with WAYLAND_DISPLAY set, and ends with it.
SPDX-License-Identifier: MIT"""
import argparse
import array
import configparser
import contextlib
import copy
import ctypes
import fcntl
import functools
import io
import json
import mmap
import os
import resource
import select
import selectors
import signal
import socket
import stat
import struct
import subprocess
import sys
import time

P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'protocols.json')))
OWN = 1024              # object numbers that we keep for ourselves: 2 to OWN + 1. The program's own are moved up by OWN.
SERVER = 0xff000000     # from here on KWin gives the numbers
XDG, KDE, PALETTE = 'zxdg_decoration_manager_v1', 'org_kde_kwin_server_decoration_manager', 'org_kde_kwin_server_decoration_palette_manager'
COMPOSITOR, SUB, PIXEL, PORTER = 'wl_compositor', 'wl_subcompositor', 'wp_single_pixel_buffer_manager_v1', 'wp_viewporter'
ICONS, SHAPES, OUTPUTS = 'xdg_toplevel_icon_manager_v1', 'wp_cursor_shape_manager_v1', 'zxdg_output_manager_v1'
CLIPBOARD = 'wl_data_device_manager', 'zwp_primary_selection_device_manager_v1'         # what is copied, what is marked with the mouse
NEED = (XDG, PALETTE, COMPOSITOR, SUB, PIXEL, PORTER, OUTPUTS)      # of KWin, for our own use
PASS = set("""wl_compositor wl_subcompositor wl_shm wl_seat wl_output wl_data_device_manager zwp_primary_selection_device_manager_v1 wl_fixes xdg_wm_base zxdg_output_manager_v1
    zwp_linux_dmabuf_v1 wp_linux_drm_syncobj_manager_v1 wp_viewporter wp_single_pixel_buffer_manager_v1
    wp_fractional_scale_manager_v1 wp_presentation wp_tearing_control_manager_v1 wp_content_type_manager_v1
    wp_color_manager_v1 wp_color_representation_manager_v1 wp_cursor_shape_manager_v1
    zwp_pointer_gestures_v1 zwp_text_input_manager_v3 xdg_wm_dialog_v1""".split())
WITH_COMMIT = {'wp_linux_drm_syncobj_surface_v1'}     # what they say counts for the next commit
LINE = 2                # pixels, as BORDER_WIDTH of Qubes' GUI daemon
LARGEST = 16384, 6144   # as MAX_WINDOW_WIDTH and MAX_WINDOW_HEIGHT there
POINTER = 32
OURS = 0xfffffffe       # marks the places of pop-ups that we have asked for
BACKLOG = 4 << 20       # bytes that wait for somebody who doesn't read
OBJECTS, PIXELS = 30000, 1 << 29        # that all programs of the qube may have at once; pixels that are shown
U = struct.Struct('=I')
QUBES, POLICY = '/run/qubes/qubes-clipboard.bin', '/etc/qubes-rpc/policy.EvalSimple'        # the clipboard for all qubes, shared with Qubes' GUI daemon
LARGEST_TEXT = 256000   # as MAX_CLIPBOARD_BUFFER_SIZE there
TEXTS = 'text/plain;charset=utf-8', 'UTF8_STRING', 'text/plain'
MODIFIERS = {'shift': 1, 'ctrl': 4, 'alt': 8, 'mod1': 8, 'mod3': 32, 'mod4': 64}        # without the locks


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


def larger(a, b):
    return b if a is None else a if b is None else (max(a[0], b[0]), max(a[1], b[1]))


def only(ok, what):
    if not ok:
        raise ValueError(what)


# -------------------------------------------------------------------- the clipboard for all qubes, as in gui-daemon/xside.c of Qubes
def sequence(s, usual):
    """keys as Qubes' settings name them, like Ctrl-Shift-c: the modifiers, and the key's name; None: switched off"""
    if s.lower() in ('disable', 'none'):
        return None
    *first, key = s.split('-')
    if not key or not all(m.lower() in MODIFIERS for m in first):
        print('label-frame: no such keys:', s, file=sys.stderr)
        return sequence(usual, usual)
    return sum({MODIFIERS[m.lower()] for m in first}), key


def key_number(keymap, name):
    """the key that gives this on the user's keyboard, the first one as XKeysymToKeycode finds it; without one, where it is on an American one"""
    try:
        x, p = ctypes.CDLL('libxkbcommon.so.0'), ctypes.c_void_p
        x.xkb_context_new.restype = x.xkb_keymap_new_from_string.restype = p
        k, wanted, found = p(x.xkb_keymap_new_from_string(p(x.xkb_context_new(1)), keymap, 1, 0)), x.xkb_keysym_from_name(name.encode(), 0), ctypes.POINTER(ctypes.c_uint32)()
        for layout in range(x.xkb_keymap_num_layouts(k)) if k and wanted else ():
            for level in (0, 1):
                for code in range(x.xkb_keymap_min_keycode(k), x.xkb_keymap_max_keycode(k) + 1):
                    if x.xkb_keymap_key_get_syms_by_level(k, code, layout, level, ctypes.byref(found)) and found[0] == wanted:
                        return code - 8
    except (OSError, AttributeError) as e:
        print('label-frame:', e, file=sys.stderr)
    return {'c': 46, 'v': 47}.get(name.lower())


def emptied():
    for end in ('', '.image'):
        if os.path.exists(QUBES + end):
            os.truncate(QUBES + end, 0)


def put(end, data, mode):
    with open(os.open(QUBES + end, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode), 'wb') as f:
        f.write(data)


def report(clear, **said):
    """what Qubes' GUI daemon leaves beside the clipboard; the clipboard's icon in the panel tells the user from it"""
    if clear:
        emptied()
    else:
        put('.source', said['vmname'].encode(), 0o664)
        put('.xevent', b'%d\n' % said['xevent_timestamp'], 0o664)
    numbers = dict.fromkeys(('xevent_timestamp successful copy_action paste_action malformed_request oversized_request cleared qrexec_clipboard sent_size buffer_size '
                             'data_type image_width image_height').split(), 0) | {'protocol_version_xside': 0x10008, 'protocol_version_vmside': 0x10008, 'cleared': int(clear)}
    numbers |= {k: int(v) for k, v in said.items() if k != 'vmname'}
    put('.metadata', ('{\n"vmname":"%s",\n' % said['vmname'] + ',\n'.join('"%s":%d' % i for i in numbers.items()) + '\n}\n').encode(), 0o664)
    if clear:
        put('.source', b'', 0o664)


@contextlib.contextmanager
def locked(when):
    """waits until nobody else is at it, and then holds it; what is known of it, or None if something newer than this key press was done with it"""
    lock = os.open(os.path.dirname(QUBES) + '/appviewer.lock', os.O_RDWR | os.O_CREAT, 0o660)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(QUBES + '.metadata') as f:
                now = json.load(f)
        except FileNotFoundError:
            now = {}
        yield None if now and now['xevent_timestamp'] - when & 0xffffffff < 1 << 31 else now
    finally:
        os.close(lock)


def copy_out(name, limit, when, data, source=None):
    """the user's Ctrl+Shift+C: from the qube to the clipboard for all qubes. "source" is where the program in the qube writes it to"""
    with locked(when) as now:
        if now is None:
            return
        emptied()                       # from now on nobody gets the older text, however long the program takes
    size, good = len(data), True
    try:
        while source is not None:
            d = os.read(source, 65536)
            if not d:
                break
            size += len(d)
            data = data + d if size <= limit else b''
    except OSError:             # nothing came in time
        data, good = b'', False
    signal.alarm(10)
    large = size > limit
    with locked(when) as now:
        if now is None:
            return
        if data and not large:
            put('', data, 0o660)
        report(not data or large, vmname=name, xevent_timestamp=when, successful=good and not large, copy_action=1, oversized_request=large, sent_size=min(size, 1 << 30),
               buffer_size=limit)


def allowed(source, name, what):
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(POLICY)
        s.sendall(b'policy.EvalSimple+qubes.ClipboardPaste+%s dom0 keyword adminvm\0%s\0%s' % (what.encode(), source.encode(), name.encode()))
        s.shutdown(socket.SHUT_WR)
        with s.makefile('rb') as f:
            return f.read(64).startswith(b'result=allow\n')


def paste_in(name, limit, when):
    """the user's Ctrl+Shift+V: takes what is in the clipboard for all qubes, if the policy allows it, and empties it"""
    with locked(when) as now:
        if now is None or not os.path.exists(QUBES + '.source'):
            return b''
        with open(QUBES + '.source') as f:
            source = f.read().strip()
        if not source:
            return b''
        image = now.get('data_type') == 1 and not now.get('cleared')
        try:
            refused = not allowed(source, name, 'image' if image else 'text') and 'Pasting from %s to %s is denied by policies' % (source, name)
        except OSError as e:
            refused = 'The policy for pasting from %s to %s can\'t be read: %s' % (source, name, e)
        if image and not refused:
            refused = 'This window of %s can\'t take a picture from %s, only text' % (name, source)
        if not refused:
            with open(QUBES, 'rb') as f:
                data = f.read(LARGEST_TEXT + 1)
            good = 0 < len(data) <= LARGEST_TEXT
            report(True, vmname=name, xevent_timestamp=when, successful=good, paste_action=1, sent_size=len(data), buffer_size=limit)
            return data if good else b''
    print('label-frame:', refused, file=sys.stderr, flush=True)
    subprocess.run(['notify-send', '-a', 'Qubes clipboard', '-i', 'dialog-error', refused], stdin=subprocess.DEVNULL, timeout=5)
    return b''


class Pipe:
    """one direction: what was read and not yet understood, and what couldn't be written yet"""
    def __init__(self, src, dst):
        self.src, self.dst, self.data, self.out, self.fds = src, dst, b'', [], []

    def read(self):
        fds = array.array('i')
        data, anc, flags, _ = self.src.recvmsg(65536, socket.CMSG_SPACE(253 * 4), socket.MSG_CMSG_CLOEXEC)
        for level, kind, d in anc:
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                fds.frombytes(d[:len(d) - len(d) % 4])
        if not data or flags & socket.MSG_CTRUNC:
            raise EOFError
        self.data += data
        self.fds += fds
        only(len(self.fds) < 1000, 'too many open files')

    def files(self, sig):
        """the open files that belong to a message"""
        n = sig.count('h')
        only(len(self.fds) >= n, 'an open file is missing')
        mine, self.fds = self.fds[:n], self.fds[n:]
        return mine

    def messages(self):
        pos, d = 0, self.data
        try:
            while len(d) - pos >= 8:
                obj, so = struct.unpack_from('=II', d, pos)
                size = so >> 16
                if size < 8 or size % 4:
                    raise ValueError('not Wayland')
                if len(d) - pos < size:
                    break
                pos += size
                yield obj, so & 0xffff, d[pos - size + 8:pos]
        finally:
            self.data = d[pos:]

    def waiting(self):
        return sum(len(d) for d, _ in self.out)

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


class Pixel(list):
    """the size of a buffer that is one pixel of one colour"""


class State:
    """what decides how large a wl_surface is"""
    def __init__(self):
        self.buffer, self.scale, self.turned, self.source, self.dest = None, 1, 0, None, None       # turned: as KWin knows it, odd ones lie on their side

    def size(self):
        if self.buffer is None:
            return None
        size = self.dest or self.source or tuple(-(-v // self.scale) for v in (self.buffer[::-1] if self.turned & 1 else self.buffer))
        return sized(size)


class Surface:
    def __init__(self, number):
        self.number, self.dead = number, False
        self.role = None            # 'window', 'popup', 'cursor' or 'part', once and for all
        self.now, self.next, self.size = State(), State(), None         # as last committed, as last asked for
        self.attached, self.view, self.held = None, {}, []              # what was asked for and KWin doesn't know yet
        self.picture, self.seen, self.was_part = (0, None), {}, False   # the buffer and the viewport's state that were asked for last
        self.port, self.unset = None, False     # its wp_viewport; whether that went since the last commit
        self.real, self.off, self.plain = False, False, 0            # had a picture, not only plain colour; we have taken its plain colour away
        self.parent, self.parts, self.free = None, [], False            # free: a part that is shown without waiting for its parent
        self.waits = set()          # a part: the surfaces whose commits KWin keeps with it until its parent's next commit
        self.late = False           # a window: parts of it were to be shown while it wasn't shown itself
        self.at = self.next_at = (0, 0)
        self.ever = None            # the largest that it ever had: what it was before may still be on its way to the screen when its place changes
        self.when, self.most, self.ats = 0, None, (0, 0, 0, 0)          # of its last commit; the largest that it may have on the screen, and where
        self.xdg = self.top = self.pop = self.over = None               # numbers of its xdg_surface, xdg_toplevel, xdg_popup; the pop-up's parent
        self.geometry = self.next_geometry = None
        self.margin, self.big, self.full, self.limits = (0, 0, 0, 0), False, False, {}
        self.wish = self.before = False         # the program asked for the full screen; whether the window was maximized then
        self.bare = False           # KWin gives it no frame
        self.box, self.marks = None, []         # what its frame goes around, and our objects for it
        self.place, self.given, self.events, self.refused = None, None, b'', False      # of a pop-up
        self.hot, self.arrow = None, False      # of a pointer


def sized(size):
    if not (0 < size[0] <= LARGEST[0] and 0 < size[1] <= LARGEST[1]):
        raise ValueError('%s x %s is too large' % tuple(size))
    return size


def union(a, b):
    return b if a is None else a if b is None else (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def borderless():
    """whether KWin takes the frame off maximized windows"""
    c = configparser.RawConfigParser(strict=False, allow_no_value=True)
    try:
        c.read(os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'kwinrc'))
    except (configparser.Error, UnicodeDecodeError):
        return True
    return c.get('Windows', 'BorderlessMaximizedWindows', fallback='false').lower() not in ('false', '0', 'no', 'off')


class Session:
    def __init__(self, program, kwin, name, scheme, full=False, log=None, utf8=False, hub=None, room=None, seat=0, special=None):
        self.up, self.down = Pipe(program, kwin), Pipe(kwin, program)
        self.answer, self.name, self.scheme = name is None, (name or '').encode(), (scheme or '').encode()
        self.kind = {1: 'wl_display'}           # the program's objects, by its own numbers
        self.version = {1: 1}
        self.local = {}                         # those that only we know: number -> what it is
        self.held = set()                       # their numbers that KWin hasn't given back yet
        self.frames = {}                        # xdg_toplevel: our objects for it
        self.s, self.of = {}, {}                # wl_surface: what we know of it; anything else that belongs to one: the same
        self.buffer, self.spots = {}, {}        # wl_buffer or its maker: size; xdg_positioner: what was said to it
        self.full, self.log, self.utf8 = full, log, utf8
        self.free, self.managers, self.offered = [], {}, False
        self.mine, self.screens, self.shapes = {}, {}, {}       # ours: a window's frame; a screen's size by our number, with KWin's name; wl_pointer: our object for it
        self.tick, self.base, self.menu = 0, None, (0, 0, 0, 0)
        self.there, self.here, self.spare, self.high = {}, {}, [], SERVER       # numbers that KWin gave, and those that the program has for them
        self.hub, self.kinds, self.devices, self.focus = hub, {}, {}, False        # the others of this qube; what a program offers for copying; who wants to hear of it
        self.copied, self.clip = [None, None], [None, None]     # for both clipboards: our program's source, what the qube has
        self.special, self.keymap, self.keys = special or {}, None, {}        # for the clipboard of all qubes: what the user presses; the keyboard's layout; its keys
        self.keyboards, self.serial = {}, None  # wl_keyboard with the focus: the modifiers now, the keys that the program doesn't hear of; the last of ours
        self.room, self.seat, self.pixels = room, seat, 0       # how much each connection of this qube uses
        self.borderless, self.drew = borderless(), False
        self.stopped, self.wait, self.back = False, None, b''        # a pop-up whose place we have asked for, until when, and what follows; what the program is to hear
        self.again = False                      # the program's message has to wait, and is to be looked at again then
        self.probe = None                       # our buffer that KWin is to give back, and what follows
        self.hello()

    # ---------------------------------------------------------------- our own objects at KWin
    def hello(self):
        """Object numbers must be used without gaps, so ours are taken first, by requests that end by themselves."""
        k = self.up.dst
        k.settimeout(30)
        names, gone, screens = {}, set(), []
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
                        screens += [n] if body[8:8 + size - 1] == b'wl_output' else []
                    elif obj == 1 and code == op('wl_display', 'delete_id', 'event'):
                        gone.add(U.unpack(body)[0])
        self.free = sorted(gone, reverse=True)
        if self.answer:
            return
        if not all(what in names for what in NEED):         # rather no window than one without its label
            raise ValueError('KWin offers no frames in a given colour')
        for what in NEED + tuple(i for i in (ICONS, SHAPES) if i in names):
            i = self.managers[what] = self.free.pop()
            k.sendall(message(2, 0, U.pack(names[what]) + text(what.encode()) + struct.pack('=II', 1, i)))
        self.colour, self.black, self.nowhere = self.take(3)
        k.sendall(message(self.managers[PIXEL], op(PIXEL, 'create_u32_rgba_buffer'), struct.pack('=IIIII', self.colour, *label_colour(self.scheme.decode()), 0xffffffff))
                  + message(self.managers[PIXEL], op(PIXEL, 'create_u32_rgba_buffer'), struct.pack('=IIIII', self.black, 0, 0, 0, 0xffffffff))
                  + message(self.managers[COMPOSITOR], op(COMPOSITOR, 'create_region'), U.pack(self.nowhere)))
        if ICONS in names:                                  # the lock that Qubes shows for a qube of this label; dom0 has the picture
            self.icon = self.free.pop()
            label = os.path.basename(self.scheme.decode()).rsplit('.', 1)[0]
            k.sendall(message(self.managers[ICONS], op(ICONS, 'create_icon'), U.pack(self.icon))
                      + message(self.icon, op('xdg_toplevel_icon_v1', 'set_name'), text(('appvm-' + label).encode())))
        k.sendall(b''.join(self.screen(n) for n in screens))

    def screen(self, n):
        o, x = self.take(2)
        self.screens[x] = [n, None]
        return message(2, 0, U.pack(n) + text(b'wl_output') + struct.pack('=II', 1, o)) + message(self.managers[OUTPUTS], op(OUTPUTS, 'get_xdg_output'), struct.pack('=II', x, o))

    def take(self, n):
        if len(self.free) < n:
            raise ValueError('too many windows')
        return [self.free.pop() for _ in range(n)]

    def frame(self, toplevel, f):
        if self.answer:
            return b''
        d, p = self.take(2)
        f.own, f.names = (d, p), [b'', b'']
        self.frames[toplevel] = [(d, op('zxdg_toplevel_decoration_v1', 'destroy')), (p, op('org_kde_kwin_server_decoration_palette', 'release'))]
        self.mine[d] = f
        return (message(self.managers[XDG], op(XDG, 'get_toplevel_decoration'), struct.pack('=II', d, toplevel + OWN))
                + message(self.managers[PALETTE], op(PALETTE, 'create'), struct.pack('=II', p, f.number + OWN)) + self.named(f))

    def named(self, f):
        """everything that marks a window; KWin forgets some of it when the window is hidden by its program"""
        out = (message(f.own[0], op('zxdg_toplevel_decoration_v1', 'set_mode'), U.pack(2))
               + message(f.own[1], op('org_kde_kwin_server_decoration_palette', 'set_palette'), text(self.scheme)))
        if ICONS in self.managers:
            out += message(self.managers[ICONS], op(ICONS, 'set_icon'), struct.pack('=II', f.top + OWN, self.icon))
        return out + self.title(f.top, f.names[0]) + self.program_name(f.top, f.names[1]) + b''.join(self.limit(f, name) for name in f.limits)

    def clean(self, b):
        """as the GUI daemon does: printable ASCII, or what is printable at all, without other blanks and marks that turn the direction"""
        s = b.decode(errors='replace')
        return ''.join(c if (c.isprintable() if self.utf8 else ' ' <= c <= '~') else '_' for c in s).encode()

    def title(self, toplevel, title):
        return message(toplevel + OWN, op('xdg_toplevel', 'set_title'), text((b'[' + self.name + b'] ' + self.clean(title))[:2000].decode(errors='ignore').encode()))

    def program_name(self, toplevel, name):
        return message(toplevel + OWN, op('xdg_toplevel', 'set_app_id'), text((self.name + b':' + self.clean(name))[:500].decode(errors='ignore').encode()))

    # ---------------------------------------------------------------- what the program sees of it
    def top_of(self, f):
        """the window or pop-up that a surface belongs to, and whether it is shown without waiting for that"""
        free = True
        while f.parent:
            free, f = free and f.free, f.parent
        return f, free

    def settle(self, p):
        """p is committed: of its parts that were committed before, only the newest state is on the screen from now on"""
        for c in p.parts:
            if c.when <= p.when:
                c.most, c.ats = None if c.off else c.size, c.at + c.at
                self.settle(c)

    def extent(self, f):
        """what a surface and its parts may cover, counted from its corner"""
        if f.most is None:
            return None
        b = (0, 0) + tuple(f.most)
        for c in f.parts:
            e = self.extent(c)
            if e:
                b = union(b, (e[0] + c.ats[0], e[1] + c.ats[1], e[2] + c.ats[2], e[3] + c.ats[3]))
        return b

    def below(self, f, at=(0, 0, 0, 0), depth=1):
        """every part of a surface, how deep it lies, and what it may cover, counted from the corner of the window"""
        for c in f.parts:
            a = tuple(v + w for v, w in zip(at, c.ats))
            size = c.most or c.size
            yield c, depth, size and (a[0], a[1], a[2] + size[0], a[3] + size[1])
            yield from self.below(c, a, depth + 1)

    # What a part commits waits with the part that it lies in, and goes up with that one's commits until the window's. We know what waits where, and commit the window in
    # time, so that each surface comes into a commit of the window once.
    def above(self, f):
        """the parts that a part lies in, the next one first"""
        out = []
        while f.parent and f.parent.parent:
            f = f.parent
            out.append(f)
        return out

    def twice(self, parts):
        """whether a surface would come in twice, if these were committed one after the other"""
        new = {}
        for p in parts:
            waits = set(new.get(p, p.waits))
            for c in p.parts:
                more = new.get(c, c.waits)
                if waits & more:
                    return True
                waits |= more
                new[c] = set()
            new[p] = waits | {p}
        return False

    def flush(self, f):
        """Commits what a part lies in until nothing waits with it any more, nor further up; each time the window's frame is right."""
        out = b''
        for p in [*reversed(self.above(f)), f]:
            if p.waits and p.parent and not self.wait:
                out += b''.join(self.push(q) for q in self.above(p))
                root, _ = self.top_of(p)
                out += self.show(root, self.push(root, False), False) if root.size else self.push(root)
        return out

    def settled(self, *parts):
        """Commits what waits of these surfaces further up, before one of their parts goes or moves."""
        return b''.join(self.flush(f) for f in list(self.s.values()) if any(p is not f and p in f.waits for p in parts))

    def drain(self, f):
        """the same for all parts of a surface that isn't shown"""
        return b''.join(self.flush(c) + self.drain(c) for c in f.parts)

    def lift(self, root):
        """what parts committed while their window wasn't shown, as it is about to be"""
        out, root.late = b'', False
        for p in sorted((p for p, _, _ in self.below(root)), key=lambda p: -len(self.above(p))):
            if any(c.waits and self.top_of(c)[1] for c in p.parts):
                out += (self.flush(p) if self.twice([p]) else b'') + self.push(p)
        return out

    def plain(self, root):
        """The preview's host puts plain colour under the place of every menu, as a part of the window that the menu belongs to. The frame needn't go around that: a part
        that never had anything but plain colour, and that reaches out of everything else, has no picture from the commit on that would show it there.
        Gives what all the rest covers, and such parts for which that changes."""
        rest, plain = (0, 0) + tuple(root.most or (0, 0)), []
        for c, _, b in self.below(root):
            if b and (c.real or any(d.real for d, _, _ in self.below(c))):
                rest = union(rest, b)
            if b and not c.real:
                plain.append((c, b))
        out = [(c, union(rest, b) != rest) for c, b in plain]
        return rest, [(c, off) for c, off in out if off != c.off and (off or self.buffer.get(c.plain) is c.now.buffer)]         # or it's gone meanwhile

    def conceal(self, c, off):
        """takes a part's plain colour away, or gives it back"""
        c.off, n = off, c.number + OWN
        return (message(n, op('wl_surface', 'attach'), struct.pack('=Iii', 0 if off else c.plain + OWN if c.plain < SERVER else self.there[c.plain], 0, 0))
                + message(n, op('wl_surface', 'damage'), struct.pack('=iiii', 0, 0, *LARGEST)) + self.push(c))

    def early(self, f):
        """The same at once, for a part that is committed: it's known already that it will reach out, and nobody has seen it there. Otherwise its window would have to be
        committed twice."""
        if f.real or f.off or not f.size or any(c.real for c, _, _ in self.below(f)):
            return False
        x = y = 0
        root = f
        while root.parent:
            x, y, root = x + root.next_at[0], y + root.next_at[1], root.parent
        rest, _ = self.plain(root)
        return root.size is None or union(rest, (x, y, x + f.size[0], y + f.size[1])) != rest

    def mark(self, f, box, line):
        """Ours around a window or pop-up: black below everything, and four strips of the label's colour above everything. They show with its next commit."""
        x, y, w, h = box
        want = [(x, y, w, h, self.black)]
        if line:
            want += [(a, b, max(c, 1), max(d, 1), self.colour) for a, b, c, d in ((x, y, w, LINE), (x, y + h - LINE, w, LINE), (x, y, LINE, h), (x + w - LINE, y, LINE, h))]
        out = b''
        while len(f.marks) < len(want):
            s, sub, port = self.take(3)
            out += (message(self.managers[COMPOSITOR], op(COMPOSITOR, 'create_surface'), U.pack(s))
                    + message(s, op('wl_surface', 'set_input_region'), U.pack(self.nowhere))
                    + message(self.managers[SUB], op(SUB, 'get_subsurface'), struct.pack('=III', sub, s, f.number + OWN))
                    + message(self.managers[PORTER], op(PORTER, 'get_viewport'), struct.pack('=II', port, s)))
            if not f.marks:
                out += message(sub, op('wl_subsurface', 'place_below'), U.pack(f.number + OWN))
            f.marks.append((s, sub, port))
        for i, (s, sub, port) in enumerate(f.marks):
            if i < len(want):
                a, b, c, d, colour = want[i]
                out += (message(sub, op('wl_subsurface', 'set_position'), struct.pack('=ii', a, b)) + message(port, op('wp_viewport', 'set_destination'), struct.pack('=ii', c, d))
                        + message(s, op('wl_surface', 'attach'), struct.pack('=Iii', colour, 0, 0)) + message(s, op('wl_surface', 'damage'), struct.pack('=iiii', 0, 0, c, d)))
            else:
                out += message(s, op('wl_surface', 'attach'), bytes(12))
            out += message(s, op('wl_surface', 'commit'))
        return out

    def unmark(self, f):
        own, f.marks, f.box = f.marks, [], None
        return b''.join(message(port, op('wp_viewport', 'destroy')) + message(sub, op('wl_subsurface', 'destroy')) + message(s, op('wl_surface', 'destroy')) for s, sub, port in own)

    def ready(self, f):
        """everything that the program has asked for a surface since its last commit"""
        n, out = f.number + OWN, b''
        if f.attached:
            i, size = f.attached
            if size is not None and self.buffer.get(i) is not size:      # gone meanwhile
                i, f.next.buffer = 0, None
            out += message(n, op('wl_surface', 'attach'), struct.pack('=Iii', i + OWN if 0 < i < SERVER else self.there[i] if i else 0, 0, 0))
            f.off, f.plain = False, i
        for name, body in f.view.items():
            out += message(f.port + OWN, op('wp_viewport', name), body)
        out += b''.join(m for _, m in f.held)
        for c in f.parts:
            if c.at != c.next_at:
                c.at = c.next_at
                x, y = c.at
                c.ats = min(c.ats[0], x), min(c.ats[1], y), max(c.ats[2], x), max(c.ats[3], y)
                out += message(c.place + OWN, op('wl_subsurface', 'set_position'), struct.pack('=ii', x, y))
        f.attached, f.view, f.held, f.unset = None, {}, [], False
        return out

    def commit(self, f):
        """the program's own commit"""
        first = b''
        if f.parent:
            root, free = self.top_of(f)
            if self.twice([f] + (self.above(f) if free and root.size else [])):
                first = self.flush(f)
        elif f.late and f.next.buffer is not None:
            first = self.lift(f)
        if self.wait:
            self.again = True
            return first
        out = first + self.ready(f)
        f.now = copy.copy(f.next)
        f.size = f.now.size()
        f.ever = larger(f.ever, f.size)
        f.real = f.real or f.size is not None and not isinstance(f.now.buffer, Pixel)
        self.drew = True
        self.tick += 1
        f.when = self.tick
        if f.role == 'cursor':
            return self.pointer(f, out)
        if f.role != 'part':
            f.most, f.geometry = f.size, f.next_geometry
            return self.show(f, out)
        out += self.done(f)
        if self.early(f):
            out += self.conceal(f, True)
        elif f.size and not f.off:
            f.most = larger(f.most, f.size)
        return out + self.pull(f)

    def done(self, f):
        for c in f.parts:
            f.waits |= c.waits
            c.waits = set()
        f.waits = f.waits | {f} if f.parent else set()
        only(len(f.waits) < 20000, 'too much waits for a window that is never committed')
        return message(f.number + OWN, op('wl_surface', 'commit'))

    def without(self, f, out):
        """The commit as it was asked for, but without a picture. Nothing of it may be left out, or KWin has something else than we believe."""
        f.now.buffer = f.next.buffer = f.size = f.most = f.box = None
        f.picture = 0, None
        return out + message(f.number + OWN, op('wl_surface', 'attach'), bytes(12)) + self.done(f)

    def anew(self, f):
        """A part gets another parent. What it committed while it waited for the old one may be lost in KWin, so it and its own parts begin with nothing;
        what the program has asked for comes again with the program's next commit."""
        out = b''.join(self.anew(c) for c in f.parts)
        n, v = f.number + OWN, self.version[f.number]
        o = lambda name, *w: message(n, op('wl_surface', name), struct.pack('=%di' % len(w), *w))
        out += o('attach', 0, 0, 0) + (o('set_buffer_transform', 0) if v > 1 else b'') + (o('set_buffer_scale', 1) if v > 2 else b'')
        if f.port:
            out += (message(f.port + OWN, op('wp_viewport', 'set_source'), struct.pack('=iiii', *(-256,) * 4))
                    + message(f.port + OWN, op('wp_viewport', 'set_destination'), struct.pack('=ii', -1, -1)))
        for c in f.parts:
            c.at = c.next_at
            c.ats = c.at + c.at
            out += message(c.place + OWN, op('wl_subsurface', 'set_position'), struct.pack('=ii', *c.at))
        f.now, f.unset = State(), False
        f.size = f.most = f.ever = None
        f.real = f.off = False
        f.attached, f.view = f.picture, dict(f.seen)
        again = ([(f.number, o('set_buffer_transform', f.next.turned))] if f.next.turned else []) + ([(f.number, o('set_buffer_scale', f.next.scale))] if f.next.scale != 1 else [])
        f.held = again + f.held
        self.tick += 1
        f.when = self.tick
        return out + self.done(f)

    def had(self, f):
        """whether a surface or one of its parts ever had a picture: an older commit may wait in KWin, for a drawing that isn't finished or for its turn"""
        return f.ever is not None or any(self.had(c) for c in f.parts)

    def until(self, f, last, then):
        """What "last" commits for a surface without a parent has to be in effect at KWin before "then" goes there; the program waits. KWin gives a buffer back once
        another one has taken its place, and applies the commits of a surface in their order: so a part of ours, of one clear pixel, gets a buffer and loses it."""
        out = self.drain(f)
        s, sub, b = self.take(3)
        out += (message(self.managers[PIXEL], op(PIXEL, 'create_u32_rgba_buffer'), struct.pack('=IIIII', b, 0, 0, 0, 0))
               + message(self.managers[COMPOSITOR], op(COMPOSITOR, 'create_surface'), U.pack(s))
               + message(s, op('wl_surface', 'set_input_region'), U.pack(self.nowhere))
               + message(self.managers[SUB], op(SUB, 'get_subsurface'), struct.pack('=III', sub, s, f.number + OWN))
               + message(s, op('wl_surface', 'attach'), struct.pack('=Iii', b, 0, 0)) + message(s, op('wl_surface', 'commit')) + self.push(f)
               + message(s, op('wl_surface', 'attach'), bytes(12)) + message(s, op('wl_surface', 'commit')) + last())
        self.probe = b, (message(sub, op('wl_subsurface', 'destroy')) + message(s, op('wl_surface', 'destroy')) + message(b, op('wl_buffer', 'destroy')), then)
        self.wait = None, time.monotonic() + 10
        return out

    def role(self, f, same):
        """a surface becomes a window or a pop-up again: nothing of what it was before may still come"""
        return self.until(f, lambda: self.push(f), lambda: same) if self.had(f) else same

    def pull(self, f):
        """For KWin a part always waits for its parent. Where the program has it otherwise, we commit what it belongs to, and with that the frame is right."""
        root, free = self.top_of(f)
        if not free or f is root:
            return b''
        if root.role not in ('window', 'popup') or not root.size:
            root.late = True
            return b''
        out = self.flush(f.parent) if self.twice(self.above(f)) else b''
        if self.wait:
            self.again = True
            return out
        return out + b''.join(self.push(p) for p in self.above(f)) + self.show(root, self.push(root, False))

    def push(self, f, done=True):
        """A commit of ours. What the program has asked for and not committed isn't in it: KWin doesn't know it yet."""
        if f.unset:
            f.now.source = f.now.dest = None
            f.unset, f.size = False, f.now.size()
            f.ever = larger(f.ever, f.size)
            if f.role != 'part':
                f.most = f.size
            elif f.size and not f.off:
                f.most = larger(f.most, f.size)
        self.tick += 1
        f.when = self.tick
        return self.done(f) if done else b''

    def show(self, f, out, hide=True):
        """A window or pop-up with all its parts is about to be committed, with "out": and with its frame, its line and the black behind it."""
        if f.role not in ('window', 'popup'):
            return out + self.done(f)
        self.settle(f)
        change = self.plain(f)[1] if hide else ()
        if change:
            up = {p: len(self.above(p)) for c, _ in change for p in self.above(c)}
            up = sorted(up, key=lambda p: -up[p])
            if self.twice([c for c, _ in change] + up):         # first as it is, with a frame around all of it
                out = self.show(f, out, False)
                out += b''.join(self.flush(p) for p in up + [c for c, _ in change])
                return out if self.wait or f.refused else out + self.show(f, self.push(f, False))
            out = b''.join(self.conceal(c, off) for c, off in change) + b''.join(self.push(p) for p in up) + out
        self.tick += 1
        f.when = self.tick                  # after all of that
        self.settle(f)
        box = self.extent(f)
        if f.refused:
            return self.without(f, out)
        if box is None or not (f.top or f.pop):         # not shown
            f.box = None
            return out + self.done(f) + (self.named(f) if f.top else b'')
        x, y, w, h = box = box[0], box[1], box[2] - box[0], box[3] - box[1]
        sized((w, h))
        line = f.role == 'popup' or (f.bare or f.big and self.borderless) and not f.full
        g = f.geometry or box
        margin = g[0] - x, g[1] - y, w - g[2], h - g[3]
        if f.role == 'popup':
            only(f.given, 'a picture before its place is known')
            if any(s and w > 0.9 * s[0] and h > 0.9 * s[1] for _, s in self.screens.values()):
                return self.refuse(f, out)
        before, marks = self.named(f) if f.top and not f.box else b'', list(f.marks)
        if f.box != (box, line):
            before += message(f.xdg + OWN, op('xdg_surface', 'set_window_geometry'), struct.pack('=iiii', *box)) + self.mark(f, box, line)
            f.box = box, line
        if margin != f.margin and not f.big:
            f.margin = margin
            before += b''.join(self.limit(f, name) for name in f.limits)
        if f.role == 'window':
            return before + out + self.done(f)
        self.menu = margin
        if w <= f.given[0] and h <= f.given[1]:
            return before + out + self.done(f)
        self.wait = f, time.monotonic() + 3, before, out, marks       # KWin has put a smaller one on the screen: it is to find a place for this one first
        return self.spot(f, (w, h), lambda i: message(f.pop + OWN, op('xdg_popup', 'reposition'), struct.pack('=II', i, OURS)))

    def refuse(self, f, out):
        """As for the GUI daemon, something that fills the screen is no pop-up. The program hears that it was closed."""
        f.refused = True
        self.back += message(f.pop, op('xdg_popup', 'popup_done', 'event'))
        return self.without(f, out)

    def limit(self, f, name):
        w, h = f.limits[name]
        w, h = (min(v and max(v + m, 1), most) for v, m, most in zip((w, h), f.margin[2:], LARGEST))
        return message(f.top + OWN, op('xdg_toplevel', name), struct.pack('=ii', w, h))

    def spot(self, f, size, use):
        """Tells KWin the place of a pop-up, by a positioner of ours: it lies wholly on the screen, and the program's shadow, which counts for KWin, is taken into account."""
        p, (i,) = f.place, self.take(1)
        l, t, r, b = f.margin[0], f.margin[1], f.margin[2] - f.margin[0], f.margin[3] - f.margin[1]
        m = f.over.margin
        gravity = p.get('set_gravity', (0,))[0]
        dx = -l if gravity in (4, 7, 8) else r if gravity in (3, 5, 6) else (r - l) // 2
        dy = -t if gravity in (2, 6, 8) else b if gravity in (1, 5, 7) else (b - t) // 2
        x, y = p.get('set_offset', (0, 0))
        ax, ay, aw, ah = p['set_anchor_rect']
        w, h = size or (p['set_size'][0] + l + r, p['set_size'][1] + t + b)
        sized((w, h))
        o = lambda name, *v: message(i, op('xdg_positioner', name), struct.pack('=%di' % len(v), *v))
        return (message(self.base + OWN, op('xdg_wm_base', 'create_positioner'), U.pack(i)) + o('set_size', w, h) + o('set_anchor_rect', ax + m[0], ay + m[1], aw, ah)
                + o('set_anchor', p.get('set_anchor', (0,))[0]) + o('set_gravity', gravity) + o('set_offset', x + dx, y + dy)
                + o('set_constraint_adjustment', p.get('set_constraint_adjustment', (0,))[0] & 63 | 1 | 2 | 16 | 32)        # slide and resize
                + use(i) + o('destroy'))

    def pointer(self, f, out):
        """A picture for the mouse pointer: small, and touching the place where it points."""
        w, h = f.size or (POINTER, POINTER)
        if f.ever and max(f.ever) > POINTER:            # an earlier picture could still come
            w = LARGEST[0]
        device, serial, x, y = f.hot
        if w <= POINTER and h <= POINTER and 0 <= x <= w and 0 <= y <= h:
            out += self.done(f)
            if f.arrow:
                out += message(device + OWN, op('wl_pointer', 'set_cursor'), struct.pack('=IIii', serial, f.number + OWN, x, y))
            f.arrow = False
            return out
        f.arrow = True
        out = self.without(f, out)
        if SHAPES not in self.managers:
            return out + message(device + OWN, op('wl_pointer', 'set_cursor'), struct.pack('=IIii', serial, 0, 0, 0))
        if device not in self.shapes:
            self.shapes[device], = self.take(1)
            out += message(self.managers[SHAPES], op(SHAPES, 'get_pointer'), struct.pack('=II', self.shapes[device], device + OWN))
        return out + message(self.shapes[device], op('wp_cursor_shape_device_v1', 'set_shape'), struct.pack('=II', serial, 1))

    def follow(self, obj, kind, name, body, made):
        """What has to be known for that. Gives the messages that go to KWin in place of this one."""
        ints = lambda at, n: struct.unpack_from('=%di' % n, body, at)
        uint = lambda at: U.unpack_from(body, at)[0]
        number = obj + OWN if obj < SERVER else self.there[obj]
        same = message(number, self.code, self.moved)
        if kind == 'wl_shm_pool' and name == 'create_buffer':
            self.buffer[made[0]] = list(ints(8, 2))
        elif kind == 'zwp_linux_buffer_params_v1' and name in ('create', 'create_immed'):
            self.buffer[made[0] if made else obj] = list(ints(4 if made else 0, 2))
        elif kind == PIXEL and made:
            self.buffer[made[0]] = Pixel((1, 1))
        elif kind == 'wl_buffer' and name == 'destroy':
            self.buffer.pop(obj, None)
        elif kind == COMPOSITOR and name == 'create_surface':
            self.s[made[0]] = Surface(made[0])
        elif kind == PORTER and made:
            f = self.of[made[0]] = self.s[uint(4)]
            only(f.port is None, 'a second viewport')
            f.port = made[0]
        elif kind == 'wp_viewport':
            f = self.of[obj]
            if name == 'destroy' and not f.dead:
                f.port, f.view, f.seen, f.unset = None, {}, {}, True
                f.next.source = f.next.dest = None
            elif name == 'set_destination':
                w, h = ints(0, 2)
                f.next.dest = sized((w, h)) if (w, h) != (-1, -1) else None
            elif name == 'set_source':
                w, h = ints(8, 2)
                f.next.source = sized((-(-w // 256), -(-h // 256))) if ints(0, 4) != (-256,) * 4 else None
            if name != 'destroy':
                f.view[name] = f.seen[name] = self.moved
                return b''
        elif kind == 'wl_surface':
            return self.surface(self.s[obj], name, body, same)
        elif made and made[1] in WITH_COMMIT:
            self.of[made[0]] = self.s[uint(4)]
        elif kind in WITH_COMMIT:
            f = self.of[obj]
            if name == 'destroy' or f.dead:
                f.held = [(i, m) for i, m in f.held if i != obj]
            else:
                f.held.append((obj, same))
                return b''
        elif kind == SUB and made:
            c, p = self.s[uint(4)], self.s[uint(8)]
            only(c.role in (None, 'part') and c.parent is None and p.role != 'cursor' and not c.marks, 'this surface is something else')
            root, depth = p, 0
            while root and root is not c and depth < 30:
                root, depth = root.parent, depth + 1
            only(root is None and len(p.parts) < 1000, 'parts in a circle, or too many')
            self.of[made[0]] = c
            before = self.settled(c, *(d for d, _, _ in self.below(c))) if c.was_part else b''
            only(not self.wait, 'a pop-up that grows at the wrong time')
            c.role, c.parent, c.place, c.free = 'part', p, made[0], False
            c.at = c.next_at = (0, 0)
            p.parts.append(c)
            c.ats = 0, 0, 0, 0
            # its place is always said
            part = lambda: same + message(made[0] + OWN, op('wl_subsurface', 'set_position'), bytes(8)) + b''.join(message(sub, op('wl_subsurface', 'place_above'), U.pack(c.number + OWN)) for _, sub, _ in p.marks[1:])      # ours stay on top
            if not c.was_part and not self.had(c):
                c.was_part = True
                return part()
            c.was_part = True                   # KWin shows it at once, with whatever it has by then: so that has to be nothing
            return before + self.until(c, lambda: self.anew(c), part)
        elif kind == 'wl_subsurface':
            c = self.of[obj]
            if c.dead or c.place != obj:
                return same if name == 'destroy' else b''
            if name == 'destroy':
                before = self.settled(c.parent) if c.parent else b''
                self.again = bool(self.wait)
                if self.again:
                    return before
                c.parent, c.place, c.waits = c.parent and c.parent.parts.remove(c), None, set()
                return before + same
            elif name == 'set_position':
                c.next_at = ints(0, 2)
                only(all(abs(v) <= LARGEST[0] for v in c.next_at), 'too far away')
                return b''
            elif name in ('set_sync', 'set_desync'):
                c.free = name == 'set_desync'
                return self.pull(c) if c.free and c.parent else b''
        elif kind == 'xdg_wm_base':
            self.base = obj if name != 'destroy' else self.base
            if name == 'get_xdg_surface':
                f = self.of[made[0]] = self.s[uint(4)]
                only((f.role in ('window', 'popup') or f.role is None and f.ever is None) and f.xdg is None and f.size is None and f.next.buffer is None, 'this surface is something else')
                f.xdg = made[0]
            elif made:
                self.spots[made[0]] = {}
        elif kind == 'xdg_positioner' and name != 'destroy':
            p = ints(0, len(body) // 4)
            if name == 'set_size':
                sized(p)
            elif name == 'set_anchor_rect':
                only(all(abs(v) <= LARGEST[0] for v in p) and p[2] >= 0 and p[3] >= 0, 'too far away')
            elif name == 'set_offset':
                only(all(abs(v) <= LARGEST[0] for v in p), 'too far away')
            self.spots[obj][name] = p
            return b''
        elif kind == 'xdg_surface':
            return self.xdg_surface(obj, self.of[obj], name, body, made, same)
        elif kind == 'xdg_popup':
            f = self.of[obj]
            if name == 'reposition':
                only(f.pop == obj and uint(4) != OURS, 'no such pop-up')
                f.place = self.placed(uint(0))
                return self.spot(f, None, lambda i: message(number, op(kind, name), struct.pack('=II', i, uint(4))))
            if name == 'destroy':
                f.pop, f.given, f.box = None, None, None
        elif kind == 'xdg_toplevel':
            f = self.of[obj]
            if name == 'set_title':
                f.names[0] = body[4:4 + uint(0) - 1]
                return self.title(obj, f.names[0])
            if name == 'set_app_id':
                f.names[1] = body[4:4 + uint(0) - 1]
                return self.program_name(obj, f.names[1])
            if name in ('set_fullscreen', 'unset_fullscreen') and not self.full:        # KWin answers each of these, also when nothing changes
                f.before, f.wish = f.before if f.wish else f.big, name == 'set_fullscreen'
                return message(number, op(kind, 'set_maximized' if f.wish or f.before else 'unset_maximized'))
            if name in ('set_min_size', 'set_max_size'):
                only(min(ints(0, 2)) >= 0, 'less than nothing')
                f.limits[name] = tuple(v if v <= most or name == 'set_min_size' else 0 for v, most in zip(ints(0, 2), LARGEST))
                return self.limit(f, name)
            if name == 'destroy':           # the frame goes before its window
                f.top, f.box, f.bare, f.big, f.full, f.wish, f.limits = None, None, False, False, False, False, {}
                return b''.join(message(i, how) for i, how in self.frames.pop(obj)) + same
        elif kind in ('wl_pointer', 'wl_touch', 'wl_keyboard') and name == 'release' and obj in self.shapes:
            return message(self.shapes.pop(obj), op('wp_cursor_shape_device_v1', 'destroy')) + same
        elif kind == 'wl_pointer' and name == 'set_cursor' and uint(4):
            f = self.s[uint(4)]
            only(f.role in (None, 'cursor') and not f.parts and f.xdg is None, 'this surface is something else')
            f.role, f.hot = 'cursor', (obj, uint(0)) + ints(8, 2)
            only(all(abs(v) <= LARGEST[0] for v in f.hot[2:]), 'too far away')
            w, h = f.size or (POINTER, POINTER)
            if f.arrow or f.ever and max(f.ever) > POINTER or not (w <= POINTER and h <= POINTER and 0 <= f.hot[2] <= w and 0 <= f.hot[3] <= h):
                return self.pointer(f, b'')
        return same

    def surface(self, f, name, body, same):
        """requests on a wl_surface: kept until its commit, if what is shown depends on them"""
        if name == 'commit':
            return self.commit(f)
        if name == 'attach':
            i = U.unpack_from(body)[0]
            f.next.buffer = self.buffer[i] if i else None
            f.attached = f.picture = i, f.next.buffer               # where it goes isn't passed on: nothing moves that way
            return b''
        if name == 'offset':
            return b''
        if name == 'set_buffer_scale':
            f.next.scale = struct.unpack('=i', body)[0]
            only(f.next.scale > 0, 'less than nothing')
        elif name == 'set_buffer_transform':
            f.next.turned = struct.unpack('=i', body)[0]
        elif name == 'destroy':
            out = self.settled(f.parent) if f.parent else b''
            self.again = bool(self.wait)
            if self.again:
                return out
            out += self.unmark(f)
            if f.parent:
                f.parent.parts.remove(f)
            for c in f.parts:
                c.parent, c.waits = None, set()
            f.dead, f.parent, f.parts = True, None, []
            del self.s[f.number]
            return out + same
        elif name not in ('damage', 'damage_buffer'):   # regions, and when to draw next: they change nothing of its place and size
            return same
        f.held.append((f.number, same))
        only(len(f.held) < 20000, 'asks and never commits')
        return b''

    def placed(self, i):
        p = dict(self.spots[i])
        only('set_size' in p and 'set_anchor_rect' in p, 'a pop-up without a place')
        return p

    def xdg_surface(self, obj, f, name, body, made, same):
        if name == 'destroy':
            f.xdg = f.box = f.geometry = f.next_geometry = None
            return same
        only(not f.dead and f.xdg == obj, 'its surface is gone')
        if name == 'get_toplevel':
            only(f.role in (None, 'window') and f.top is f.size is None, 'this surface is something else')
            f.role, f.top = 'window', made[0]
            self.of[made[0]] = f
            return self.role(f, same + self.frame(made[0], f))
        if name == 'get_popup':
            only(f.role in (None, 'popup') and f.pop is f.size is None, 'this surface is something else')
            parent, place = struct.unpack_from('=II', body, 4)
            f.over = self.of[parent]
            only(not f.over.dead and f.over.role in ('window', 'popup'), 'a pop-up of nothing')
            f.role, f.pop, f.given, f.refused, f.margin, f.place = 'popup', made[0], None, False, self.menu, self.placed(place)
            self.of[made[0]] = f
            return self.role(f, self.spot(f, None, lambda i: message(obj + OWN, self.code, struct.pack('=III', made[0] + OWN, parent + OWN, i))))
        if name == 'set_window_geometry':
            x, y, w, h = f.next_geometry = struct.unpack('=iiii', body)
            sized((w, h))
            only(abs(x) <= LARGEST[0] and abs(y) <= LARGEST[0], 'too far away')
            return b''
        return same

    # ---------------------------------------------------------------- what KWin says about windows
    def said(self, obj, kind, name, body, out):
        """the same the other way, for the sizes and places of windows and pop-ups; "out" is the message as it came"""
        f = self.of.get(obj)
        if kind == 'xdg_toplevel' and name == 'configure':
            w, h, n = struct.unpack_from('=iiI', body)
            states = struct.unpack_from('=%dI' % (n // 4), body, 12)
            f.wish = f.wish and not (f.big and 1 not in states)
            f.big, f.full = 1 in states or 2 in states, 2 in states         # maximized, full screen: programs leave the shadow out
            if f.wish and not f.full:           # some wait for the word before they fill the window with their film
                body = body[:8] + U.pack(n + 4) + body[12:12 + n] + U.pack(2) + body[12 + n:]
            a, b = (min(v, 0) if f.big else v for v in f.margin[2:])
            return message(obj, op(kind, name, 'event'), struct.pack('=ii', w and max(w - a, 1), h and max(h - b, 1)) + body[8:])
        if kind == 'xdg_popup' and name == 'configure':
            x, y, w, h = struct.unpack('=iiii', body)
            f.given, m, p = (w, h), f.margin, f.over.margin
            f.events += message(obj, op(kind, name, 'event'), struct.pack('=iiii', x + m[0] - p[0], y + m[1] - p[1], max(w - m[2], 1), max(h - m[3], 1)))
            return b''
        if kind == 'xdg_popup' and name == 'repositioned':
            if U.unpack(body)[0] != OURS:
                f.events += out
            elif self.wait and self.wait[0] is f:
                self.wait += (True,)
            return b''
        if kind == 'xdg_surface' and f.role == 'popup':
            events, f.events = f.events, b''
            if self.wait and self.wait[0] is f and len(self.wait) > 5:
                self.up.write(message(obj + OWN, op(kind, 'ack_configure'), body) + self.go_on(True))
                return b''
            return events + out
        return out

    def go_on(self, answered):
        """the pop-up that waited for its place has one, or never gets one"""
        only(self.wait[0], 'a picture that never came')
        f, _, before, out, marks = self.wait[:5]
        self.wait = None
        w, h = f.box[0][2:]
        if answered and w <= f.given[0] and h <= f.given[1]:
            return before + out + self.done(f) + (self.show(f, self.push(f, False)) if self.plain(f)[1] else b'')
        self.free += [i for three in f.marks[len(marks):] for i in three]       # KWin has never heard of them
        f.marks = marks
        return self.refuse(f, out)

    def ours(self, obj, code, body):
        """answers to our own requests"""
        if self.probe and obj == self.probe[0] and code == op('wl_buffer', 'release', 'event'):
            end, then = self.probe[1]
            self.probe = self.wait = None
            self.up.write(end + then())
        elif obj in self.mine and code == op('zxdg_toplevel_decoration_v1', 'configure', 'event'):
            f = self.mine[obj]
            bare = U.unpack(body)[0] != 2
            if bare != f.bare:
                f.bare = bare
                if f.top and f.size:
                    self.up.write(self.show(f, self.push(f, False)))
        elif obj in self.screens and code == op('zxdg_output_v1', 'logical_size', 'event'):
            self.screens[obj][1] = struct.unpack('=ii', body)
        elif obj == 2 and code == op('wl_registry', 'global', 'event') and not self.answer and body[8:8 + U.unpack_from(body, 4)[0] - 1] == b'wl_output':
            self.up.write(self.screen(U.unpack_from(body)[0]))
        elif obj == 2 and code == op('wl_registry', 'global_remove', 'event'):
            for i in [i for i, (n, _) in self.screens.items() if n == U.unpack(body)[0]]:
                del self.screens[i]

    # ---------------------------------------------------------------- numbers
    def adopt(self, theirs=None):
        """A number for the program in the range that a server gives out, without gaps: for an object of KWin's, or of ours."""
        if self.spare:
            i = self.spare.pop()
        else:
            i, self.high = self.high, self.high + 1
        if theirs is not None:
            self.here[theirs], self.there[i] = i, theirs
        return i

    def gone(self, i):
        """the program has given one of those back"""
        self.here.pop(self.there.pop(i, None), None)
        for d in (self.kind, self.version, self.of, self.buffer, self.local):
            d.pop(i, None)
        self.spare.append(i)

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
                elif v >= SERVER:
                    U.pack_into(out, pos, self.there[v] if up else self.adopt(v) if pos == at else self.here[v])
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
                elif v >= SERVER:
                    U.pack_into(out, pos, self.there[v] if up else self.adopt(v) if c == 'n' else self.here[v])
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
    def from_program(self, new=True):
        fds, out, back = [], b'', b''
        if new:
            self.up.read()
        todo = self.up.messages()
        for obj, code, body in todo:
            if obj in self.local:
                a, b = self.ask_local(obj, code, body, self.up.files(P[self.local[obj]]['request'][code][1]))
                out += a ; back += b
                continue
            kind = self.kind[obj]
            only(kind, 'no such object')
            name, sig, new, since = P[kind]['request'][code]
            new_body, made = self.convert(body, sig, new, True)
            number = obj if obj == 1 else obj + OWN if obj < SERVER else self.there[obj]
            files = self.up.files(sig) if 'h' in sig else []
            only(not made or 1 < made[0] < SERVER and made[0] not in self.kind, 'a number that is still in use')
            if kind == 'wl_registry' and name == 'bind' and made[1] in ((XDG, KDE) if self.answer else (XDG, KDE) + CLIPBOARD):
                a, b = self.make_local(made[0], made[1])
                out += a ; back += b
                continue
            if kind == 'wl_registry' and not self.answer and made[1] not in PASS:       # asked for although it wasn't offered
                raise ValueError('not for qubes: ' + str(made[1]))
            if since > self.version.get(obj, since):        # the preview's host tidies up with newer requests than were agreed; KWin would end the connection
                if made:
                    raise ValueError('%s.%s is newer than agreed' % (kind, name))
                for f in files:
                    os.close(f)
                continue
            fds += files
            if made:
                if made[1] not in P:
                    raise ValueError('unknown interface ' + str(made[1]))
                self.kind[made[0]] = made[1]
                self.version[made[0]] = U.unpack(body[-8:-4])[0] if name == 'bind' and kind == 'wl_registry' else self.version.get(obj, 1)
            self.note('>', obj, kind, name, sig, body)
            if self.answer:
                out += message(number, code, new_body)
                if obj >= SERVER and name in ('destroy', 'release'):
                    self.gone(obj)
                continue
            if kind == 'wl_registry' and made and made[1] == 'xdg_wm_base' and U.unpack(body[-8:-4])[0] < 3:
                new_body = new_body[:-8] + U.pack(3) + new_body[-4:]        # from there on a pop-up's place can be asked for again
            self.moved, self.code = new_body, code
            out += message(number, code, new_body) if obj == 1 or kind == 'wl_registry' else self.follow(obj, kind, name, body, made)
            if obj >= SERVER and name in ('destroy', 'release'):
                self.gone(obj)
            if self.wait:
                todo.close()                    # the rest when KWin has answered
                if self.again:
                    self.again, self.up.data = False, message(obj, code, body) + self.up.data
                break
        self.stopped = bool(self.wait)
        if self.room:
            self.room[2 * self.seat], self.room[2 * self.seat + 1] = len(self.kind), sum(b[0] * b[1] for b in (f.now.buffer for f in self.s.values()) if b) >> 10 if self.drew else self.room[2 * self.seat + 1]
            self.drew = False
            only(sum(self.room[::2]) < OBJECTS and sum(self.room[1::2]) < PIXELS >> 10, 'the qube uses too much')
        self.up.write(out, fds)
        self.down.write(back + self.back)
        self.back = b''

    # answered here: who draws the title bar, and the clipboard
    def make_local(self, number, what):
        self.local[number], self.kind[number] = what, None
        self.held.add(number)
        hold = message(1, op('wl_display', 'sync'), U.pack(number + OWN))       # KWin's numbers must have no gap
        return hold, message(number, op(KDE, 'default_mode', 'event'), U.pack(2)) if what == KDE else b''

    def ask_local(self, obj, code, body, files):
        what = self.local[obj]
        name, sig, new, _ = P[what]['request'][code]
        b = int(what.startswith('zwp'))                     # which clipboard
        first = U.unpack_from(body)[0] if body else 0
        if new:
            only(1 < first < SERVER and first not in self.kind, 'a number that is still in use')
            a, _ = self.make_local(first, new)
            if what in (XDG, KDE):
                return a, message(first, 0, U.pack(2))          # both: event 0, and 2 is "the compositor draws it"
            if new.endswith(('_source', '_source_v1')):
                self.kinds[first] = []
                return a, b''
            self.devices[first] = b
            return a, self.offer(first, b) if self.focus else b''
        if name in ('destroy', 'release'):
            self.devices.pop(obj, None)
            self.kinds.pop(obj, None)
            if obj >= SERVER:
                self.gone(obj)
                return b'', b''
            if obj in self.copied:
                self.copied[self.copied.index(obj)] = None
                self.tell({'copied': None, 'which': b})
            del self.local[obj]
            return b'', b'' if obj in self.held else self.forget(obj)
        if name in ('set_mode', 'unset_mode', 'request_mode'):
            return b'', message(obj, 0, U.pack(2))
        if name == 'offer':
            self.kinds[obj].append(body[4:4 + first - 1].decode())
            only(len(self.kinds[obj]) <= 200 and first <= 300 and len(json.dumps(self.kinds[obj])) < 100000, 'too many kinds of data')
        elif name == 'start_drag' and first:
            return b'', message(first, op(self.local[first], 'cancelled', 'event'))
        elif name == 'set_selection':
            only(not first or first in self.kinds, 'nothing to copy')
            old, self.copied[b] = self.copied[b], first or None
            self.tell({'copied': self.kinds[first] if first else None, 'which': b})
            return b'', message(old, op(self.local[old], 'cancelled', 'event')) if old and old != first else b''
        elif name == 'receive':
            if self.clip[b] and first <= 300:
                self.tell({'paste': body[4:4 + first - 1].decode(), 'which': b}, files)
        for f in files:
            os.close(f)
        return b'', b''

    # ---------------------------------------------------------------- the qube's own clipboard, shared by its connections through the process that started them
    def tell(self, what, files=()):
        if self.hub:
            try:
                socket.send_fds(self.hub, [json.dumps(what).encode()], list(files))
            except BlockingIOError:
                pass

    def offer(self, device, b):
        """tells a program what it could paste"""
        kind, kinds = self.local[device], self.clip[b]
        if not kinds:
            return message(device, op(kind, 'selection', 'event'), U.pack(0))
        new = P[kind]['event'][0][2]
        i = self.adopt()
        self.local[i], self.kind[i] = new, None
        return (message(device, op(kind, 'data_offer', 'event'), U.pack(i)) + b''.join(message(i, op(new, 'offer', 'event'), text(k.encode())) for k in kinds)
                + message(device, op(kind, 'selection', 'event'), U.pack(i)))

    def offers(self, *which):
        return b''.join(self.offer(i, b) for b in which for i, c in self.devices.items() if b == c)       # in KWin's order

    def from_hub(self):
        d, files, _, _ = socket.recv_fds(self.hub, 1 << 17, 4)
        if not d:
            raise EOFError
        what = json.loads(d)
        b, out = what['which'], b''
        old = self.copied[b]
        if 'paste' in what:
            if old and files:
                out = message(old, op(self.local[old], 'send', 'event'), text(what['paste'].encode()))
        else:
            self.clip[b] = what['copied']
            if old and not what['yours']:
                self.copied[b] = None
                out = message(old, op(self.local[old], 'cancelled', 'event'))
            if self.focus:
                out += self.offers(b)
        if 'paste' in what and not out:
            for f in files:
                os.close(f)
            files = []
        self.down.write(out, files)

    # ---------------------------------------------------------------- the user's keys for the clipboard of all qubes
    def key(self, keyboard, name, body, files):
        """whether the program doesn't hear of it"""
        if name == 'keymap':
            form, size = struct.unpack('=II', body)
            with mmap.mmap(files[0], size, mmap.MAP_PRIVATE, mmap.PROT_READ) if form == 1 else io.BytesIO() as m:
                new = m.read().split(b'\0')[0]
            if new != self.keymap:
                self.keymap, self.keys = new, {}
        elif name == 'enter':
            self.keyboards[keyboard] = [0, set()]
        elif name == 'leave':
            self.keyboards.pop(keyboard, None)
        elif name == 'modifiers' and keyboard in self.keyboards:
            _, now, next_one, locked, _ = struct.unpack('=5I', body)
            self.keyboards[keyboard][0] = (now | next_one | locked) & sum(set(MODIFIERS.values()))
        elif name == 'key' and keyboard in self.keyboards:
            serial, when, key, state = struct.unpack('=4I', body)
            modifiers, kept = self.keyboards[keyboard]
            if key in kept:
                if state == 0:
                    kept.discard(key)
                return True
            for what, wanted in self.special.items():
                if state == 1 and wanted and wanted[0] == modifiers:
                    if what not in self.keys:
                        self.keys[what] = key_number(self.keymap, wanted[1])
                    if key == self.keys[what]:
                        kept.add(key)
                        # a program with several wl_keyboards gets it for each. One that doesn't read can keep us from reading too, and the user has done other things since
                        if serial != self.serial and time.monotonic_ns() // 1000000 - when & 0xffffffff < 2000:
                            self.tell({'keys': what, 'when': when, 'which': 0})         # when the user has pressed it, by the clock of the X server and the GUI daemon
                        self.serial = serial
                        return True
        return False

    def forget(self, number):
        for d in (self.kind, self.version, self.of, self.buffer, self.spots, self.keyboards):
            d.pop(number, None)
        return message(1, op('wl_display', 'delete_id', 'event'), U.pack(number))

    # ---------------------------------------------------------------- from KWin to the program
    def from_kwin(self):
        fds, out = [], b''
        self.down.read()
        for obj, code, body in self.down.messages():
            if obj == 1 and code == op('wl_display', 'delete_id', 'event'):
                i = U.unpack(body)[0]
                if i < OWN + 2:
                    self.free.append(i)
                    self.mine.pop(i, None)
                elif i - OWN in self.held:
                    self.held.remove(i - OWN)
                    out += b'' if i - OWN in self.local else self.forget(i - OWN)
                else:
                    out += self.forget(i - OWN)
                continue
            if 1 < obj < OWN + 2:
                self.ours(obj, code, body)
                continue
            mine = obj if obj == 1 else self.here.get(obj) if obj >= SERVER else obj - OWN
            kind = self.kind.get(mine)
            if kind is None:
                continue
            name, sig, new, since = P[kind]['event'][code]
            files = self.down.files(sig) if 'h' in sig else []
            fds += files
            if kind == 'wl_keyboard' and not self.answer and self.key(mine, name, body, files):
                continue
            if since > self.version.get(mine, since):       # we have asked for a newer version than the program
                continue
            if obj == 1 and name == 'error':
                print('label-frame: KWin:', body[12:].split(b'\0')[0].decode(errors='replace'), file=sys.stderr)
                i = U.unpack_from(body)[0]
                out += message(1, code, U.pack(i - OWN if OWN + 2 <= i < SERVER else self.here.get(i, 1)) + body[4:])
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
            if kind == 'wl_surface' and name in ('enter', 'leave') and U.unpack(body)[0] < OWN + 2:
                continue                                # the same again for our own view of the screen
            new_body, made = self.convert(body, sig, new, False)
            if made:
                i = self.here[made[0]] if made[0] >= SERVER else made[0] - OWN
                self.kind[i], self.version[i] = made[1], self.version.get(mine, 1)
            self.note('<', mine, kind, name, sig, body)
            if kind == 'zwp_linux_buffer_params_v1' and made:
                self.buffer[i] = self.buffer.get(mine)
            one = message(mine, code, new_body)
            if kind == 'wl_keyboard' and name in ('enter', 'leave') and not self.answer:
                self.focus = name == 'enter'
                one += self.offers(0, 1) if self.focus else b''
            out += self.said(mine, kind, name, new_body, one) if kind in ('xdg_toplevel', 'xdg_popup', 'xdg_surface') and not self.answer else one
        self.down.write(out + self.back, fds)
        self.back = b''


def serve(program, hub, room, seat, name, scheme, full, log, utf8, special):
    ctypes.CDLL(None).prctl(38, 1, 0, 0, 0)                     # no new rights, whatever happens in here
    resource.setrlimit(resource.RLIMIT_AS, (1 << 29, 1 << 29))
    kwin = socket.socket(socket.AF_UNIX)
    d = os.environ.get('WAYLAND_DISPLAY', 'wayland-0')
    kwin.connect(d if d.startswith('/') else os.path.join(os.environ['XDG_RUNTIME_DIR'], d))
    s = Session(program, kwin, name, scheme, full, open(log, 'a') if log else None, utf8, hub, room, seat, special)
    poll, known, by = select.epoll(), {}, {x.fileno(): x for x in (program, kwin, hub)}
    for x in (program, kwin, hub):
        x.setblocking(False)
        poll.register(x, select.EPOLLIN if x is hub else 0)
    try:
        while True:
            for sock, pipe, other in ((kwin, s.up, s.down), (program, s.down, s.up)):
                busy = sock is program and (s.wait or pipe.waiting() > BACKLOG) or other.waiting() > BACKLOG
                want = (0 if busy else select.EPOLLIN) | (select.EPOLLOUT if pipe.out and pipe.out[0][0] else 0)
                if want != known.get(sock, 0):
                    poll.modify(sock, want)
                    known[sock] = want
            if not any(known.values()):
                raise ValueError('nobody reads')
            for i, mask in poll.poll(max(s.wait[1] - time.monotonic(), 0) if s.wait else None):
                if by[i] is hub:
                    s.from_hub()
                    continue
                if mask & ~select.EPOLLIN and known[by[i]] & select.EPOLLOUT:
                    (s.up if by[i] is kwin else s.down).flush()
                if mask & ~select.EPOLLOUT and known[by[i]] & select.EPOLLIN:
                    s.from_program() if by[i] is program else s.from_kwin()
                elif mask & (select.EPOLLHUP | select.EPOLLERR):        # gone, while we don't read from there
                    raise EOFError
            if s.wait and time.monotonic() > s.wait[1]:
                s.up.write(s.go_on(False))
            if not s.wait and s.stopped:
                s.from_program(False)
    finally:
        if s.answer:
            hub.close()
            program.close()
            part(kwin, s.up)


def part(there, up, patience=30):
    """Leaves the server in the qube politely: it hears that nothing more comes, and may say everything that it still has to say until it hangs up itself.
    The one of the preview ends with all windows of the qube when a program is gone while it writes to it."""
    until, told = time.monotonic() + patience, False
    try:
        while time.monotonic() < until:
            if not told and not (up.out and up.out[0][0]):
                there.shutdown(socket.SHUT_WR)
                told = True
            p = select.poll()
            p.register(there, select.POLLIN | (0 if told else select.POLLOUT))
            for _, mask in p.poll(max(until - time.monotonic(), 0) * 1000):
                if mask & ~select.POLLOUT:
                    data, anc, _, _ = there.recvmsg(65536, socket.CMSG_SPACE(253 * 4), socket.MSG_CMSG_CLOEXEC)
                    for _, _, d in anc:
                        for f in array.array('i', d[:len(d) - len(d) % 4]):
                            os.close(f)
                    if not data:
                        return
                elif not told:
                    up.flush()
    except OSError:
        pass


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--name')
    a.add_argument('--scheme')
    a.add_argument('--answer', action='store_true')
    a.add_argument('--full-screen', action='store_true')
    a.add_argument('--utf8-titles', action='store_true')
    a.add_argument('--copy-keys', default='Ctrl-Shift-c')
    a.add_argument('--paste-keys', default='Ctrl-Shift-v')
    a.add_argument('--clipboard-size', type=int, default=64000)
    a.add_argument('--log')
    a.add_argument('--socket', required=True)
    a.add_argument('command', nargs=argparse.REMAINDER)
    a = a.parse_args()
    if a.answer == bool(a.name and a.scheme):
        sys.exit('label-frame: either --name and --scheme, or --answer')
    if a.answer:
        global OWN
        OWN = 1             # the list of interfaces is all that it asks for itself
    special = {'copy': sequence(a.copy_keys, 'Ctrl-Shift-c'), 'paste': sequence(a.paste_keys, 'Ctrl-Shift-v')}
    size = min(max(a.clipboard_size, 256), LARGEST_TEXT)
    os.umask(0o077)
    if os.path.exists(a.socket):
        os.unlink(a.socket)
    listen = socket.socket(socket.AF_UNIX)
    listen.bind(a.socket)
    listen.listen()
    child = subprocess.Popen(a.command, env=dict(os.environ, WAYLAND_DISPLAY=os.path.abspath(a.socket))) if a.command else None
    kids = set()

    def ended(*_):
        for i in list(kids):
            try:
                if os.waitpid(i, os.WNOHANG)[0]:
                    kids.discard(i)
            except ChildProcessError:           # by another signal in between
                pass
        if child and child.poll() is not None:
            if os.path.exists(a.socket):
                os.unlink(a.socket)
            os._exit(child.returncode & 0xff)
    signal.signal(signal.SIGCHLD, ended)

    def stop(*_):
        if os.path.exists(a.socket):        # so that nobody takes it for a way to KWin
            os.unlink(a.socket)
        os._exit(0)
    signal.signal(signal.SIGTERM, stop)
    room = memoryview(mmap.mmap(-1, 4 * 128)).cast('I')         # shared with the processes of all connections
    sel, hubs, clip = selectors.DefaultSelector(), {}, [(None, None), (None, None)]         # clip: who has copied what
    sel.register(listen, selectors.EVENT_READ)

    def tell(hub, what, files=()):
        try:
            socket.send_fds(hub, [json.dumps(what).encode()], files)
        except OSError:         # busy, or about to end
            pass

    def copied(hub, b, kinds):
        clip[b] = hub, kinds
        if b == 0 and hub is not DOM0:
            mine[0] = b''
        for h in hubs:
            tell(h, {'copied': kinds, 'which': b, 'yours': h is hub})

    def aside(work):
        """does it in a process of its own, which has nothing of the others"""
        signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGCHLD})
        i = os.fork()
        if i:
            kids.add(i)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGCHLD})
            return
        try:
            signal.signal(signal.SIGCHLD, signal.SIG_DFL)
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGCHLD})
            for key in list(sel.get_map().values()):
                os.close(key.fd) if key.fileobj == key.fd else key.fileobj.close()
            sel.close()
            work()
            os._exit(0)
        except (EOFError, ConnectionError):
            os._exit(0)
        except Exception as e:
            print('label-frame:', (a.name or 'answers') + ':', repr(e), file=sys.stderr, flush=True)
        finally:
            os._exit(1)

    # ---------------------------------------------------------------- the clipboard for all qubes. Reading, waiting and the policy are left to a process that ends with it
    def timed(work, *args):
        def late(*_):
            raise TimeoutError('nobody answers')
        signal.signal(signal.SIGALRM, late)
        signal.alarm(10)
        os.umask(0)
        d = work(*args)
        signal.alarm(0)
        return d

    def pressed(what, when):
        r, w = os.pipe()
        if what == 'paste':
            def work():
                os.close(r)
                with open(w, 'wb') as f:
                    f.write(timed(paste_in, a.name, size, when) or b'')
            aside(work)
            os.close(w)
            taken[r] = b''
            sel.register(r, selectors.EVENT_READ, take)
            return
        owner, kinds = clip[0]
        kind = next((k for t in TEXTS for k in kinds or () if k.lower() == t.lower()), None)
        if owner and owner is not DOM0 and kind:
            tell(owner, {'paste': kind, 'which': 0}, [w])
        os.close(w)
        if kinds and not kind:
            aside(lambda: timed(copy_out, a.name, size, when, b'', -1))         # there is something, but no text
        else:
            aside(lambda: timed(copy_out, a.name, size, when, mine[0] if owner is DOM0 else b'', r if kind else None))
        os.close(r)

    def take(r):
        """what was pasted into the qube: from now on that is what the qube has copied, and its programs get it from here"""
        d = os.read(r, 1 << 18)
        taken[r] += d
        if d:
            return
        sel.unregister(r)
        os.close(r)
        d = taken.pop(r)
        if d and hubs:
            mine[0] = d
            copied(DOM0, 0, TEXTS)

    def give(w):
        try:
            going[w] = going[w][os.write(w, going[w][:65536]):]
            if going[w]:
                return
        except BlockingIOError:
            return
        except OSError:         # the program didn't want it all
            pass
        drop(w)

    def offer(file):
        """a program wants it, and has given the pipe"""
        try:
            if not stat.S_ISFIFO(os.fstat(file).st_mode):
                return
            w = os.open('/proc/self/fd/%d' % file, os.O_WRONLY | os.O_NONBLOCK)         # anew, so that nobody else can make us wait
        except OSError:         # nobody reads any more
            return
        if len(going) >= 16:
            drop(next(iter(going)))
        going[w] = memoryview(mine[0])
        sel.register(w, selectors.EVENT_WRITE, give)

    def drop(w):
        sel.unregister(w)
        os.close(w)
        del going[w]

    DOM0, mine, taken, going = 'dom0', [b''], {}, {}         # what was pasted into the qube; what comes, and what goes
    while True:
        for key, _ in sel.select():
            if sel.get_map().get(key.fd) is not key:        # gone in this round, and perhaps its number is somebody else's now
                continue
            if key.data:
                key.data(key.fd)
                continue
            hub = key.fileobj
            if hub is not listen:
                files = []
                try:
                    d, files, _, _ = socket.recv_fds(hub, 1 << 17, 4)
                    what = json.loads(d)
                    b = what['which']
                except (OSError, ValueError, KeyError, TypeError):      # ended, or nothing that we have written
                    for f in files:
                        os.close(f)
                    sel.unregister(hub)
                    hub.close()
                    room[2 * hubs[hub]] = room[2 * hubs[hub] + 1] = 0
                    del hubs[hub]
                    for b in (0, 1):
                        if clip[b][0] is hub or not hubs:       # with the last one goes what was pasted: the qube may have been shut down
                            copied(None, b, None)
                    continue
                if 'keys' in what:
                    pressed(what['keys'], what['when'])
                elif 'paste' in what:
                    if clip[b][0] is DOM0 and files:
                        offer(files[0])
                    elif clip[b][0] and clip[b][0] is not DOM0:
                        tell(clip[b][0], what, files)
                elif what['copied'] is not None or clip[b][0] is hub:
                    copied(hub, b, what['copied'])
                for f in files:
                    os.close(f)
                continue
            program, _ = listen.accept()
            if len(hubs) >= 64:
                print('label-frame:', (a.name or 'answers') + ': too many connections', file=sys.stderr, flush=True)
                program.close()
                continue
            seat = min(set(range(64)) - set(hubs.values()))
            hub, far = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)

            def work():             # one process for each connection: what one does wrong ends only that one
                hub.close()
                serve(program, far, room, seat, a.name, a.scheme, a.full_screen, a.log, a.utf8_titles, special)
            aside(work)
            program.close()
            far.close()
            hub.setblocking(False)
            hubs[hub] = seat
            sel.register(hub, selectors.EVENT_READ)
            for b in (0, 1):
                if clip[b][1]:
                    tell(hub, {'copied': clip[b][1], 'which': b, 'yours': False})


if __name__ == '__main__':
    main()
