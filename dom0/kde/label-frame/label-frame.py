#!/usr/bin/python3
"""label-frame.py: gives a qube's Wayland windows KWin's own frame, in the label's colour and with the qube's name in the title.

    label-frame.py --name QUBE --scheme FILE.colors --socket PATH [COMMAND...]      in dom0
    label-frame.py --answer --socket PATH [COMMAND...]                              in the qube

It stands between one program in dom0 that shows a qube's windows (and can only talk to it) and KWin. Everything passes
through unchanged, apart from this: for each window it asks KWin for a frame with the colour scheme FILE.colors, and "[QUBE] "
goes in front of the title. Name and colour come from dom0's command line, never from what passes through.
With --answer it only tells programs that ask that they needn't draw a title bar of their own; nothing in dom0 relies on it.
Runs as the user, in dom0 one process for each qube. With COMMAND it starts that with WAYLAND_DISPLAY set, and ends with it.
SPDX-License-Identifier: MIT"""
import argparse
import array
import json
import os
import selectors
import signal
import socket
import struct
import subprocess
import sys

P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'protocols.json')))
OWN = 256               # object numbers that we keep for ourselves: 2 to OWN + 1. The program's own are moved up by OWN.
SERVER = 0xff000000     # from here on KWin gives the numbers
XDG, KDE, PALETTE = 'zxdg_decoration_manager_v1', 'org_kde_kwin_server_decoration_manager', 'org_kde_kwin_server_decoration_palette_manager'
U = struct.Struct('=I')


def op(interface, name, kind='request'):
    return [m[0] for m in P[interface][kind]].index(name)


def text(s):
    b = s + b'\0'
    return U.pack(len(b)) + b + b'\0' * (-len(b) % 4)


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


class Session:
    def __init__(self, program, kwin, name, scheme):
        self.up, self.down = Pipe(program, kwin), Pipe(kwin, program)
        self.answer, self.name, self.scheme = name is None, (name or '').encode(), (scheme or '').encode()
        self.kind = {1: 'wl_display'}           # the program's objects, by its own numbers
        self.local = {}                         # those that only we know: number -> what it is
        self.held = set()                       # their numbers that KWin hasn't given back yet
        self.surface, self.frames = {}, {}
        self.free, self.managers, self.offered = [], {}, False
        self.hello()

    # ---------------------------------------------------------------- our own objects at KWin
    def hello(self):
        """Object numbers must be used without gaps, so ours are taken first, by requests that end by themselves."""
        k = self.up.dst
        k.sendall(message(1, op('wl_display', 'get_registry'), U.pack(2)) + b''.join(message(1, op('wl_display', 'sync'), U.pack(i)) for i in range(3, OWN + 2)))
        k.settimeout(5)
        names, gone, buf = {}, set(), b''
        while len(gone) < OWN - 1:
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
        for what in () if self.answer else (XDG, PALETTE):
            if what in names:
                i = self.managers[what] = self.free.pop()
                k.sendall(message(2, 0, U.pack(names[what]) + text(what.encode()) + struct.pack('=II', 1, i)))
        if not self.answer and len(self.managers) < 2:      # rather no window than one without its label
            raise ValueError('KWin offers no frames in a given colour')

    def frame(self, toplevel, xdg_surface):
        if self.answer:
            return b''
        if len(self.free) < 2:
            raise ValueError('too many windows')
        d, p = self.free.pop(), self.free.pop()
        own = [(d, op('zxdg_toplevel_decoration_v1', 'destroy')), (p, op('org_kde_kwin_server_decoration_palette', 'release'))]
        out = (message(self.managers[XDG], op(XDG, 'get_toplevel_decoration'), struct.pack('=II', d, toplevel + OWN))
               + message(d, op('zxdg_toplevel_decoration_v1', 'set_mode'), U.pack(2))
               + message(self.managers[PALETTE], op(PALETTE, 'create'), struct.pack('=II', p, self.surface[xdg_surface] + OWN))
               + message(p, op('org_kde_kwin_server_decoration_palette', 'set_palette'), text(self.scheme)))
        self.frames[toplevel] = own
        return out + self.title(toplevel, b'')

    def title(self, toplevel, title):
        t = (b'[' + self.name + b'] ' + title)[:2000].decode(errors='ignore').encode()
        return message(toplevel + OWN, op('xdg_toplevel', 'set_title'), text(t))

    # ---------------------------------------------------------------- numbers
    def convert(self, body, sig, new, up):
        """the body with its object numbers moved; the new object, if any"""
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

    # ---------------------------------------------------------------- from the program to KWin
    def from_program(self):
        fds, out, back = self.up.read(), b'', b''
        for obj, code, body in self.up.messages():
            if obj in self.local:
                a, b = self.ask_local(obj, code, body)
                out += a ; back += b
                continue
            kind = self.kind[obj]
            name, sig, new = P[kind]['request'][code]
            new_body, made = self.convert(body, sig, new, True)
            number = obj if obj == 1 else obj + OWN if obj < SERVER else obj
            if kind == 'wl_registry' and name == 'bind' and made[1] in (XDG, KDE):
                a, b = self.make_local(made[0], made[1])
                out += a ; back += b
                continue
            if made:
                if made[1] not in P:
                    raise ValueError('unknown interface ' + str(made[1]))
                self.kind[made[0]] = made[1]
            if kind == 'xdg_toplevel' and name == 'set_title' and not self.answer:
                out += self.title(obj, body[4:4 + U.unpack_from(body)[0] - 1])
                continue
            if kind == 'xdg_toplevel' and name == 'destroy':        # the frame goes before its window
                out += b''.join(message(i, how) for i, how in self.frames.pop(obj, []))
            out += message(number, code, new_body)
            if kind == 'xdg_wm_base' and name == 'get_xdg_surface':
                self.surface[made[0]] = U.unpack_from(body, 4)[0]
            elif kind == 'xdg_surface' and name == 'get_toplevel':
                out += self.frame(made[0], obj)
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
        name, sig, new = P[what]['request'][code]
        if new:
            i = U.unpack_from(body)[0]
            a, _ = self.make_local(i, new)
            return a, message(i, 0, U.pack(2))          # both: event 0, and 2 is "the compositor draws it"
        if name in ('destroy', 'release'):
            del self.local[obj]
            return b'', b'' if obj in self.held else self.forget(obj)
        return b'', message(obj, 0, U.pack(2)) if name in ('set_mode', 'unset_mode', 'request_mode') else b''

    def forget(self, number):
        self.kind.pop(number, None)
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
                    self.surface.pop(i - OWN, None)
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
            name, sig, new = P[kind]['event'][code]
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
                if what in P and not (self.answer and what in (XDG, KDE)):      # others we couldn't follow, nor newer versions
                    out += new(U.unpack_from(body)[0], what, min(U.unpack(body[-4:])[0], P[what]['version']))
                continue
            new_body, made = self.convert(body, sig, new, False)
            if made:
                self.kind[made[0] if made[0] >= SERVER else made[0] - OWN] = made[1]
            out += message(mine, code, new_body)
        self.down.write(out, fds)


def serve(program, name, scheme):
    kwin = socket.socket(socket.AF_UNIX)
    d = os.environ.get('WAYLAND_DISPLAY', 'wayland-0')
    kwin.connect(d if d.startswith('/') else os.path.join(os.environ['XDG_RUNTIME_DIR'], d))
    s = Session(program, kwin, name, scheme)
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
    a.add_argument('--socket', required=True)
    a.add_argument('command', nargs=argparse.REMAINDER)
    a = a.parse_args()
    if a.answer == bool(a.name and a.scheme):
        sys.exit('label-frame: either --name and --scheme, or --answer')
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
                os.unlink(a.socket)
                os._exit(child.returncode & 0xff)
        signal.signal(signal.SIGCHLD, ended)
    while True:
        program, _ = listen.accept()
        if os.fork() == 0:          # one process for each connection: what one does wrong ends only that one
            signal.signal(signal.SIGCHLD, signal.SIG_DFL)
            listen.close()
            try:
                serve(program, a.name, a.scheme)
            except (EOFError, ConnectionError):
                os._exit(0)
            except (ValueError, KeyError, IndexError, struct.error, OSError) as e:
                print('label-frame:', (a.name or 'answers') + ':', repr(e), file=sys.stderr)
                os._exit(1)
        program.close()


if __name__ == '__main__':
    main()
