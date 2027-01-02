"""python3 -I clumsy.py KIT [deaf]: a white window with a black margin of 10 around it, that forgets the margin after maximized and back to normal as Chromium can; deaf: also when it hears its size again.
For shadow.sh in place of Chromium: it marks clicks as the page there does."""
import importlib.machinery, importlib.util, mmap, os, socket, struct, sys
l = importlib.machinery.SourceFileLoader('lf', sys.argv[1] + '/label-frame.py'); lf = importlib.util.module_from_spec(importlib.util.spec_from_loader('lf', l)); l.exec_module(lf)
deaf, op, U = 'deaf' in sys.argv, lf.op, struct.Struct('=I')
s = socket.socket(socket.AF_UNIX); w = os.environ['WAYLAND_DISPLAY']; s.connect(w if w[0] == '/' else os.environ['XDG_RUNTIME_DIR'] + '/' + w)
new = iter(range(2, 1 << 20))
def say(obj, kind, name, *v, fd=None): s.sendmsg([lf.message(obj, op(kind, name), b''.join(x if isinstance(x, bytes) else struct.pack('=i', x) for x in v))], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack('i', fd))] if fd is not None else [])
text = lambda t: struct.pack('=I', len(t) + 1) + (t + '\0').encode() + b'\0' * (-(len(t) + 1) % 4)
M, reg, done = 10, next(new), next(new); say(1, 'wl_display', 'get_registry', reg); say(1, 'wl_display', 'sync', done)
g, size, was_max, lost, dots, at, ready, states = {}, (600, 380), False, False, [], (0, 0), False, ()
def draw():
    global buf
    W, H = (size if was_max or lost else (size[0] + 2 * M, size[1] + 2 * M)); m = 0 if was_max else M
    rows = [b'\0\0\0\xff' * W] * m + [b'\0\0\0\xff' * m + b'\xff' * 4 * (W - 2 * m) + b'\0\0\0\xff' * m] * (H - 2 * m) + [b'\0\0\0\xff' * W] * m; d = bytearray(b''.join(rows))
    for x, y in dots:
        for j in range(max(y - 6, 0), min(y + 6, H)): d[(j * W + x - 6) * 4:(j * W + x + 6) * 4] = b'\xff\0\xff\xff' * 12
    fd = os.memfd_create('p'); os.write(fd, d); pool, buf = next(new), next(new)
    say(g['wl_shm'], 'wl_shm', 'create_pool', pool, len(d), fd=fd); os.close(fd); say(pool, 'wl_shm_pool', 'create_buffer', buf, 0, W, H, W * 4, 0)
    say(xs, 'xdg_surface', 'set_window_geometry', m, m, *size); say(vp, 'wp_viewport', 'set_source', 0, 0, W * 256, H * 256); say(vp, 'wp_viewport', 'set_destination', W, H)
    say(sf, 'wl_surface', 'attach', buf, 0, 0); say(sf, 'wl_surface', 'damage', 0, 0, W, H); say(sf, 'wl_surface', 'commit'); print('clumsy:', 'picture', W, H, 'window', m, m, *size, flush=True)
d = b''; ptr = sf = xs = top = None
while True:
    d += s.recv(65536)
    while len(d) >= 8 and len(d) >= U.unpack_from(d, 4)[0] >> 16:
        o, so = struct.unpack_from('=II', d); b, c, d = d[8:so >> 16], so & 0xffff, d[so >> 16:]
        if o == 1 and c == 0: sys.exit('clumsy: error %r' % b)
        if o == reg and c == 0:
            n = U.unpack_from(b, 4)[0]; what = b[8:7 + n].decode(); v = {'wl_compositor': 4, 'wl_shm': 1, 'xdg_wm_base': 3, 'wp_viewporter': 1, 'zxdg_decoration_manager_v1': 1, 'wl_seat': 5}.get(what)
            if v and what not in g: g[what] = next(new); say(reg, 'wl_registry', 'bind', b[:4], text(what), v, g[what])
        elif o == done:
            sf, xs, top, vp, de, ptr = (next(new) for _ in range(6)); say(g['wl_compositor'], 'wl_compositor', 'create_surface', sf); say(g['xdg_wm_base'], 'xdg_wm_base', 'get_xdg_surface', xs, sf); say(xs, 'xdg_surface', 'get_toplevel', top)
            say(g['wp_viewporter'], 'wp_viewporter', 'get_viewport', vp, sf); say(g['zxdg_decoration_manager_v1'], 'zxdg_decoration_manager_v1', 'get_toplevel_decoration', de, top); say(de, 'zxdg_toplevel_decoration_v1', 'set_mode', 1)
            say(g['wl_seat'], 'wl_seat', 'get_pointer', ptr); say(top, 'xdg_toplevel', 'set_title', text('clumsy')); say(sf, 'wl_surface', 'commit')
        elif o == g.get('xdg_wm_base') and c == 0: say(o, 'xdg_wm_base', 'pong', b[:4])
        elif o == top and c == 0: states = struct.unpack_from('=2i', b) + (struct.unpack('=%dI' % ((len(b) - 12) // 4), b[12:]),)
        elif o == xs and c == 0:
            now = 1 in states[2]; lost = not now and (was_max or deaf and lost and states[:2] == size); was_max = now; size = states[:2] if states[0] else size
            print('clumsy: configure', *states, flush=True); say(xs, 'xdg_surface', 'ack_configure', b[:4]); draw()
        elif o == ptr:
            what = lf.P['wl_pointer']['event'][c][0]
            if what in ('enter', 'motion'): at = tuple(v // 256 for v in struct.unpack_from('=ii', b, 8 if what == 'enter' else 4))
            elif what == 'button' and U.unpack_from(b, 12)[0]: dots = [at]; draw()
