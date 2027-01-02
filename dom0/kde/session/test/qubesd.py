#!/usr/bin/python3
"""Stand-in for qubesd in the test machine: dom0 alone, the labels, and dom0's property keyboard_layout. Writes what is set to /run/qubesd-set."""
import os
import socketserver

LABELS = {'red': '0xcc0000', 'orange': '0xf57900', 'yellow': '0xedd400', 'green': '0x73d216', 'gray': '0x555753', 'blue': '0x3465a4', 'purple': '0x75507b', 'black': '0x000000'}
PROPS = {'keyboard_layout': 'us++'}


class Call(socketserver.StreamRequestHandler):
    def handle(self):
        data = self.rfile.read()
        head, _, payload = data.partition(b'\0')
        words = head.decode().split(' ')
        method, _, arg = next((w for w in words if w.startswith('admin.')), '').partition('+')
        out = None
        if method == 'admin.vm.List':
            out = 'dom0 class=AdminVM state=Running\n'
        elif method == 'admin.label.List':
            out = ''.join(x + '\n' for x in LABELS)
        elif method == 'admin.label.Get' and arg in LABELS:
            out = LABELS[arg]
        elif method == 'admin.label.Index' and arg in LABELS:
            out = str(list(LABELS).index(arg) + 1)
        elif method == 'admin.vm.property.Get' and arg in PROPS:
            out = 'default=False type=str ' + PROPS[arg]
        elif method == 'admin.vm.property.Set':
            PROPS[arg] = payload.decode()
            with open('/run/qubesd-set', 'a') as f:
                f.write('%s=%s\n' % (arg, PROPS[arg]))
            out = ''
        self.wfile.write(b'0\0' + out.encode() if out is not None else b'2\0QubesException\0\0not in the stand-in\0')


path = '/run/qubesd.sock'
if os.path.exists(path):
    os.unlink(path)
with socketserver.ThreadingUnixStreamServer(path, Call) as s:
    os.chmod(path, 0o666)
    s.serve_forever()
