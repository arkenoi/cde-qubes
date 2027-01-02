#!/usr/bin/python3
"""vm.py start DIR | type TEXT | key NAME... | shot FILE | off: the test machine from outside, as somebody at its keyboard and screen."""
import json
import os
import socket
import subprocess
import sys

QMP = '/tmp/vm.qmp'
NAMES = {' ': 'spc', '-': 'minus', '.': 'dot', '/': 'slash', '\n': 'ret'}


def qmp(command, **args):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(20)
    s.connect(QMP)
    f = s.makefile('rw')
    f.readline()
    for c, a in (('qmp_capabilities', {}), (command, args)):
        f.write(json.dumps({'execute': c, 'arguments': a}) + '\n')
        f.flush()
        while True:
            r = json.loads(f.readline())
            if 'error' in r:
                sys.exit(str(r['error']))
            if 'return' in r:
                break


def key(*names):
    qmp('send-key', keys=[{'type': 'qcode', 'data': n} for n in names], **{'hold-time': 60})
    subprocess.run(['sleep', '0.15'])


what, args = sys.argv[1], sys.argv[2:]
if what == 'start':
    d = args[0]
    subprocess.Popen(['qemu-system-x86_64', '-enable-kvm', '-cpu', 'host', '-smp', '4', '-m', '6144', '-kernel', d + '/vmlinuz', '-initrd', d + '/initrd',
                      '-append', 'root=/dev/vda rw selinux=0 console=ttyS0', '-drive', 'file=%s/disk.img,format=raw,if=virtio,cache=unsafe' % d,
                      '-device', 'virtio-vga,xres=1280,yres=800', '-device', 'virtio-keyboard-pci', '-device', 'virtio-tablet-pci', '-display', 'none',
                      '-netdev', 'user,id=n,hostfwd=tcp:127.0.0.1:2222-:22', '-device', 'virtio-net-pci,netdev=n',
                      '-serial', 'file:/tmp/vm.console', '-qmp', 'unix:%s,server=on,wait=off' % QMP], start_new_session=True)
elif what == 'type':
    for c in args[0]:
        key(NAMES.get(c, c))
elif what == 'key':
    key(*args)
elif what == 'shot':
    qmp('screendump', filename=os.path.abspath(args[0]), format='png')
elif what == 'off':
    qmp('quit')
