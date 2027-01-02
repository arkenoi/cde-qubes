#!/usr/bin/python3
"""no-shadow.py --socket PATH: in the qube, as label-frame.py --answer, and for programs such as Chromium that draw their own title bar and shadow: they leave the shadow out.

dom0 draws a frame around a window and a line around a menu, and behind the room that a program keeps for its shadow there is only black. So
- a window whose program wants to draw the title bar itself hears that it is tiled on all four sides. It then has no shadow and no round corners; its size stays its own.
- of such a window and of every menu, only the part goes on that the program calls its window (xdg_surface.set_window_geometry), without what is around it.
  This is for programs that have a wp_viewport for it, as Chromium has; GTK and Firefox have settings of their own for it.

Only for looks, dom0 doesn't rely on it: this runs in the qube, and dom0's label-frame.py is another process and stays as it is.
SPDX-License-Identifier: MIT"""
import importlib.machinery
import importlib.util
import os
import struct

name = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'label-frame.py')
loader = importlib.machinery.SourceFileLoader('label_frame', name)
lf = importlib.util.module_from_spec(importlib.util.spec_from_loader('label_frame', loader))
loader.exec_module(lf)
U, P, op, message = lf.U, lf.P, lf.op, lf.message
TILED = struct.pack('=4I', 5, 6, 7, 8)          # tiled_left, tiled_right, tiled_top, tiled_bottom
WHOLE = 0x7fffffff


def say(number, kind, name, *v):
    return number, op(kind, name), struct.pack('=%di' % len(v), *v) if kind != 'wl_surface' or name == 'damage' else struct.pack('=%dI' % len(v), *v)


class Surface:
    def __init__(self, number):
        self.number = number
        self.popup, self.window, self.xdg, self.port = False, None, None, None  # a menu; its xdg_toplevel; its xdg_surface; its wp_viewport
        self.box, self.buffer, self.scale = None, None, 1                       # the program's window geometry; its buffer's size and scale
        self.source, self.size = None, None                                     # what the program said to its wp_viewport
        self.parts, self.cut, self.changed = {}, (0, 0), False                  # wl_subsurface: its place; what is left out at the left and top; to be said at the next commit
        self.regions = {}                                                       # those that are set: what was left out then
        self.states, self.serial, self.acked = None, None, None                 # the last xdg_toplevel.configure's states, the last xdg_surface.configure, and what the program has answered
        self.again, self.instead, self.heard = None, None, False                # see too_small: our own configure, the one it repeats, and whether the program has answered it

    def no_window(self):
        """its xdg_toplevel or xdg_popup is gone: nothing may be said about the window any more"""
        self.popup, self.window, self.box, self.states, self.serial, self.acked, self.again, self.instead = False, None, None, None, None, None, None, None


class Session(lf.Session):
    def __init__(self, *a, **k):
        self.surfaces, self.by, self.sizes, self.tiled, self.marks, self.at, self.areas, self.child = {}, {}, {}, set(), {}, {}, {}, {}
        super().__init__(*a, **k)
        messages, write = self.up.messages, self.down.write
        self.up.messages = lambda: (one for m in messages() for one in self.asked(*m))
        self.down.write = lambda data, fds=(): write(self.told(data), fds)

    def forget(self, number):
        for d in (self.surfaces, self.by, self.sizes, self.marks, self.at, self.areas, self.child):
            d.pop(number, None)
        self.tiled.discard(number)
        return super().forget(number)

    # ---------------------------------------------------------------- what the program says, and what goes on instead
    def asked(self, obj, code, body):
        kind = self.local.get(obj) or self.kind.get(obj)
        if kind not in HEARD or code >= len(P[kind]['request']):
            return [(obj, code, body)]
        instead = getattr(self, kind)(obj, P[kind]['request'][code][0], body)           # None: the same
        return [(obj, code, body)] if instead is None else instead

    def wl_compositor(self, obj, name, body):
        if name == 'create_surface':
            self.surfaces[U.unpack(body)[0]] = Surface(U.unpack(body)[0])
        elif name == 'create_region':
            self.areas[U.unpack(body)[0]] = []

    def wl_region(self, obj, name, body):
        if name in ('add', 'subtract') and obj in self.areas:         # said when it is used, because its place depends on the surface
            self.areas[obj].append((name, struct.unpack('=iiii', body)))
            return []

    def wl_shm_pool(self, obj, name, body):
        if name == 'create_buffer':
            number, _, w, h = struct.unpack_from('=Iiii', body)
            self.sizes[number] = w, h

    def zwp_linux_buffer_params_v1(self, obj, name, body):
        if name == 'create_immed':
            number, w, h = struct.unpack_from('=Iii', body)
            self.sizes[number] = w, h
        elif name == 'create':
            self.sizes[obj] = struct.unpack_from('=ii', body)

    def wl_subcompositor(self, obj, name, body):
        if name == 'get_subsurface':
            number, child, parent = struct.unpack('=III', body)
            if parent in self.surfaces:
                self.by[number] = self.surfaces[parent]
                self.child[number] = child
                self.surfaces[parent].parts[number] = 0, 0
                return [(obj, op('wl_subcompositor', name), body), self.part(self.surfaces[parent], number)]

    def wl_subsurface(self, obj, name, body):
        m = self.by.get(obj)
        if m and name == 'set_position' and obj in m.parts:
            m.parts[obj] = struct.unpack('=ii', body)
            return [self.part(m, obj)]
        if m and name == 'destroy':
            m.parts.pop(obj, None)

    def part(self, m, number):
        x, y = m.parts[number]
        return number, op('wl_subsurface', 'set_position'), struct.pack('=ii', x - m.cut[0], y - m.cut[1])

    def wp_viewporter(self, obj, name, body):
        if name == 'get_viewport':
            number, surface = struct.unpack('=II', body)
            if surface in self.surfaces:
                self.by[number] = self.surfaces[surface]
                self.surfaces[surface].port, self.surfaces[surface].changed = number, True

    def xdg_wm_base(self, obj, name, body):
        if name == 'get_xdg_surface':
            number, surface = struct.unpack('=II', body)
            if surface in self.surfaces:
                self.by[number] = self.surfaces[surface]
                self.surfaces[surface].xdg, self.surfaces[surface].changed = number, True

    def xdg_surface(self, obj, name, body):
        m = self.by.get(obj)
        if m and name == 'get_popup':
            m.popup, self.by[U.unpack_from(body)[0]] = True, m
        elif m and name == 'get_toplevel':
            m.window = U.unpack(body)[0]
        elif m and name == 'destroy':
            m.no_window()
            m.xdg = None
        elif m and name == 'set_window_geometry':
            m.box, m.changed = struct.unpack('=iiii', body), True
            return [] if m.port else None               # at the commit, see trimmed
        elif m and name == 'ack_configure':
            serial = U.unpack(body)[0]
            if serial == m.again:                       # KWin doesn't know it
                m.heard, m.changed, serial = True, True, m.instead
                if serial == m.acked:
                    return []
            m.acked = serial
            return [(obj, op('xdg_surface', name), U.pack(serial))]

    def xdg_toplevel(self, obj, name, body):
        if name == 'destroy':
            self.tiled.discard(obj)
            for m in self.surfaces.values():
                if m.window == obj:
                    m.no_window()

    def xdg_popup(self, obj, name, body):
        if name == 'destroy' and obj in self.by:
            self.by[obj].no_window()

    def wp_viewport(self, obj, name, body):
        m = self.by.get(obj)
        if not m or m.port != obj:                      # or its surface is gone
            return None
        m.changed = True
        if name == 'set_source':
            v = struct.unpack('=iiii', body)
            m.source = None if v[2] == -256 else v
        elif name == 'set_destination':
            v = struct.unpack('=ii', body)
            m.size = None if v[0] == -1 else v
        elif name == 'destroy':
            cut, m.port, m.source, m.size, m.cut = m.cut, None, None, None, (0, 0)
            return [(obj, op('wp_viewport', 'destroy'), body)] + (self.whole(m) + self.regions(m) if cut != (0, 0) else [])
        return [] if m.xdg else None

    def zxdg_decoration_manager_v1(self, obj, name, body):
        if name == 'get_toplevel_decoration':
            number, window = struct.unpack('=II', body)
            self.marks[number] = window

    def zxdg_toplevel_decoration_v1(self, obj, name, body):
        window = self.marks.get(obj)
        if window not in (m.window for m in self.surfaces.values() if m.window):
            return None
        (self.tiled.add if name == 'set_mode' and U.unpack(body)[0] == 1 else self.tiled.discard)(window)
        for m in self.surfaces.values():
            m.changed |= m.window == window

    def wl_surface(self, obj, name, body):
        m = self.surfaces.get(obj)
        if not m:
            return None
        if name == 'destroy':
            for other in self.surfaces.values():        # it may have been a part of another one
                other.parts = {number: at for number, at in other.parts.items() if self.child.get(number) != obj}
            m.__init__(obj)
        elif name == 'attach':
            size = self.sizes.get(U.unpack_from(body)[0])
            m.changed, m.buffer = m.changed or size != m.buffer, size
        elif name == 'set_buffer_scale':
            m.scale, m.changed = max(struct.unpack('=i', body)[0], 1), True
        elif name == 'damage' and m.cut != (0, 0):
            x, y, w, h = struct.unpack('=iiii', body)
            return [say(obj, 'wl_surface', 'damage', x - m.cut[0], y - m.cut[1], w, h)] if w < 1 << 20 and h < 1 << 20 else [say(obj, 'wl_surface', 'damage', 0, 0, WHOLE, WHOLE)]
        elif name in ('set_opaque_region', 'set_input_region'):
            region, at = U.unpack(body)[0], m.box[:2] if m.box and m.port and self.ours_to_trim(m) else (0, 0)
            m.regions[name] = at if region else None
            return ([say(region, 'wl_region', 'subtract', -1 << 20, -1 << 20, 1 << 21, 1 << 21)] if region else []) + [
                say(region, 'wl_region', what, x - at[0], y - at[1], w, h) for what, (x, y, w, h) in self.areas.get(region, ())] + [(obj, op('wl_surface', name), body)]
        elif name == 'commit' and m.port and m.xdg and m.changed and m.buffer:
            return self.trimmed(obj, m) + [(obj, op('wl_surface', 'commit'), body)]

    def ours_to_trim(self, m):
        return m.popup or m.window in self.tiled

    def whole(self, m):
        return ([say(m.xdg, 'xdg_surface', 'set_window_geometry', *m.box)] if m.box and m.xdg else []) + [self.part(m, number) for number in m.parts]

    def trimmed(self, obj, m):
        """what has to be said before a commit, so that only the window itself is shown"""
        m.changed = False
        x, y, w, h = [v / 256 for v in m.source] if m.source else (0, 0, m.buffer[0] / m.scale, m.buffer[1] / m.scale)     # in the units of a surface without a wp_viewport
        size, before = m.size or (w, h), m.cut
        box = self.too_small(m, size) if m.box and m.window in self.tiled and m.states is not None and (m.box[0] + m.box[2] > size[0] or m.box[1] + m.box[3] > size[1]) else m.box
        if box and self.ours_to_trim(m) and box[0] >= 0 < box[2] and box[1] >= 0 < box[3] and box[0] + box[2] <= size[0] and box[1] + box[3] <= size[1] and box != (0, 0, *size):
            m.cut, a, b = box[:2], w / size[0], h / size[1]
            out = [say(m.port, 'wp_viewport', 'set_source', *(int(v * 256) for v in (x + box[0] * a, y + box[1] * b, box[2] * a, box[3] * b))),
                   say(m.port, 'wp_viewport', 'set_destination', *box[2:]), say(m.xdg, 'xdg_surface', 'set_window_geometry', 0, 0, *box[2:])]
            if m.cut != before:
                out += [self.part(m, number) for number in m.parts]
        else:
            m.cut = 0, 0
            out = [say(m.port, 'wp_viewport', 'set_source', *(m.source or (-256,) * 4)), say(m.port, 'wp_viewport', 'set_destination', *(m.size or (-1, -1)))] + self.whole(m)
        if m.cut != before:
            out += [say(obj, 'wl_surface', 'damage', 0, 0, WHOLE, WHOLE)]
        return out + self.regions(m)

    def regions(self, m):
        out = []
        for name, at in m.regions.items():
            if at not in (None, m.cut):         # set for another place; without one it is right everywhere
                m.regions[name] = None
                out += [say(m.number, 'wl_surface', name, 0)]
        return out

    def too_small(self, m, size):
        """After maximized and back to normal Chromium can forget its margin: the picture has the size that only the window should have, with the margin in it.
        It makes that right at the next change of size, so it hears the same size once more. If that doesn't help, the margin is taken to be the same on all sides."""
        x, y, w, h = m.box
        if m.instead != m.serial:
            m.again, m.instead, m.heard = m.serial ^ 1 << 31, m.serial, False
            self.back += message(m.window, op('xdg_toplevel', 'configure', 'event'), struct.pack('=ii', w, h) + m.states) + message(m.xdg, op('xdg_surface', 'configure', 'event'), U.pack(m.again))
        elif m.heard:
            return x, y, int(size[0] - 2 * x), int(size[1] - 2 * y)
        return m.box

    # ---------------------------------------------------------------- what the program hears
    def told(self, data):
        out, pos = [], 0
        while len(data) - pos >= 8:
            obj, so = struct.unpack_from('=II', data, pos)
            size, code = so >> 16, so & 0xffff
            kind, body = self.kind.get(obj), None
            if kind == 'xdg_toplevel' and obj in self.tiled and code == op(kind, 'configure', 'event') and self.version.get(obj, 1) > 1:
                w, h, n = struct.unpack_from('=iiI', data, pos + 8)
                for m in self.surfaces.values():
                    if m.window == obj:
                        m.states = data[pos + 16:pos + size]
                body = struct.pack('=iiI', w, h, n + len(TILED)) + data[pos + 20:pos + 20 + n] + TILED
            elif kind == 'xdg_surface' and obj in self.by and U.unpack_from(data, pos + 8)[0] != self.by[obj].again:
                self.by[obj].serial = U.unpack_from(data, pos + 8)[0]
            elif kind in ('wl_pointer', 'wl_touch') and size > 8:
                body = self.place(obj, kind, P[kind]['event'][code][0], data[pos + 8:pos + size])
            elif kind == 'zwp_linux_buffer_params_v1' and code == op(kind, 'created', 'event') and obj in self.sizes:
                self.sizes[U.unpack_from(data, pos + 8)[0]] = self.sizes[obj]
            out.append(data[pos:pos + size] if body is None else message(obj, code, body))
            pos += size
        return b''.join(out)

    def place(self, obj, kind, name, body):
        """the mouse, counted from the corner of the surface that the program knows"""
        if name == 'enter':
            at, surface = 8, U.unpack_from(body, 4)[0]
        elif name == 'down':
            at, surface = 16, U.unpack_from(body, 8)[0]
            self.at[obj, U.unpack_from(body, 12)[0]] = surface
        elif name == 'motion':
            at = 4 if kind == 'wl_pointer' else 8
            surface = self.at.get(obj) if kind == 'wl_pointer' else self.at.get((obj, U.unpack_from(body, 4)[0]))
        else:
            return None
        if name == 'enter':
            self.at[obj] = surface
        m = self.surfaces.get(surface)
        if not m or m.cut == (0, 0):
            return None
        x, y = struct.unpack_from('=ii', body, at)
        return body[:at] + struct.pack('=ii', x + m.cut[0] * 256, y + m.cut[1] * 256) + body[at + 8:]


HEARD = {'xdg_toplevel', 'xdg_popup', 'wl_compositor', 'wl_shm_pool', 'zwp_linux_buffer_params_v1', 'wl_subcompositor', 'wl_subsurface', 'wl_region', 'wp_viewporter', 'xdg_wm_base', 'xdg_surface', 'wp_viewport',
         'zxdg_decoration_manager_v1', 'zxdg_toplevel_decoration_v1', 'wl_surface'}
if __name__ == '__main__':
    lf.Session = Session
    lf.main()
