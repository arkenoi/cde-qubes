"""between_dom0.py DIR: plays what dom0 has of Qubes for the clipboard between qubes: the policy's socket, which refuses what DIR/refuse names, and writes
down what it was asked. Needs root, in a container of its own."""
import os
import socket
import sys
d = sys.argv[1]
os.makedirs('/etc/qubes-rpc', exist_ok=True)
os.makedirs('/run/qubes', exist_ok=True)
p = '/etc/qubes-rpc/policy.EvalSimple'
if os.path.lexists(p):
    os.unlink(p)
s = socket.socket(socket.AF_UNIX)
s.bind(p)
s.listen()
while True:
    c, _ = s.accept()
    ask = b''
    while x := c.recv(999):
        ask += x
    head, source, target = ask.split(b'\0')
    with open(d + '/asked', 'ab') as f:
        f.write(head + b'|' + source + b'|' + target + b'\n')
    no = open(d + '/refuse', 'rb').read().split() if os.path.exists(d + '/refuse') else []
    c.sendall(b'result=deny\n' if source + b'>' + target in no else b'result=allow\ntarget=x\n')
    c.close()
