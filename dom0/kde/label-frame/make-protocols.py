#!/usr/bin/python3
"""make-protocols.py OUT XML...: a small table of Wayland's interfaces for label-frame.py, from the public protocol descriptions.
SPDX-License-Identifier: MIT"""
import json, sys, xml.etree.ElementTree as ET
out = {}
for path in sorted(sys.argv[2:], key=lambda p: 'unstable' not in p):       # old drafts use some of the same names, so they go first
    for i in ET.parse(path).getroot().iter('interface'):
        t = {'version': int(i.get('version'))}
        for kind in ('request', 'event'):
            t[kind] = []
            for m in i.iter(kind):
                sig, new = '', None
                for a in m.iter('arg'):
                    k = {'int': 'i', 'uint': 'u', 'fixed': 'i', 'string': 's', 'object': 'o', 'new_id': 'n', 'array': 'a', 'fd': 'h'}[a.get('type')]
                    if k == 'n':
                        new = a.get('interface')
                        sig += 'n' if new else 'sun'        # wl_registry.bind names its interface on the wire
                    else:
                        sig += k
                t[kind].append([m.get('name'), sig, new, int(m.get('since', 1))])
        out[i.get('name')] = t
json.dump(out, open(sys.argv[1], 'w'), separators=(',', ':'), sort_keys=True)
