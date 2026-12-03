#!/usr/bin/env python3
"""deco_rand.py SRC: for the referee build, main's sparkles around a Digimon (efe.c) call BTL_onlineDecoRand instead of
rand. On the PlayStation the session's rand sends them to the drawing stream by their return address (the code between
renderEntityParticleFX and initializeCloudFXData in main); wasm has no code addresses, so the four of those functions
that call rand are named here. Must stay the same list as that address range holds (see the plan, 2.4)."""
import re
import sys
from pathlib import Path

FUNCS = ('initializeParticleFX', 'createParticleFX', 'addEntityParticleFX', 'tickEntityParticleFX')
p = Path(sys.argv[1]) / 'main/efe.c'
lines = p.read_text().split('\n')
done, inside = set(), None
for i, line in enumerate(lines):
    m = re.match(r'^(?:void|int32_t) (\w+)\(.*\)$', line)
    if m and m.group(1) in FUNCS:
        inside = m.group(1)
    elif inside and line == '}':
        inside = None
    elif inside and 'rand()' in line:
        lines[i] = line.replace('rand()', 'BTL_onlineDecoRand()')
        done.add(inside)
assert done == set(FUNCS), done
lines.insert(0, 'int BTL_onlineDecoRand(void);')
p.write_text('\n'.join(lines))
print('efe.c: drawing rand in', ', '.join(sorted(done)))
