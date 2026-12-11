#!/usr/bin/env python3
"""tamer_perks.py: the tamer perks in the emulator (content/tables/tamer-level.json, perks).

Usage: EMU_PORT=... DW_SYMS=<build> tools/dev/playtest/tamer_perks.py STATE [SHOT.png]
STATE is a save state with free control on the field, made on the running disc (emulator started with
EMU_ARGS="-interpreter -debugger"). Checks what modTamerPerk returns at every tamer level against the json, the HP and
MP that come back while the tamer walks, and takes a picture of the level message (SHOT.png).
"""
import json, os, struct, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools'))
from tools.dev import symbols as dwsyms
NAME = dwsyms.explicit_build(os.environ['DW_SYMS']); os.environ['DW_BUILD'] = NAME
T = dwsyms.table(NAME)
state = sys.argv[1]; shot = sys.argv[2] if len(sys.argv) > 2 else None
def emu(*a): return subprocess.run([sys.executable, os.path.join(ROOT, 'tools/dev/emulator.py'), *a], capture_output=True, text=True).stdout
def poke(addr, fmt, *v): emu('poke', hex(addr), struct.pack(fmt, *v).hex())
def peek(addr, n): return bytes.fromhex(''.join(l.split(None, 1)[1].replace(' ', '') for l in emu('peek', hex(addr), str(n)).strip().split('\n')))
def call(*exprs):
    out = subprocess.run([sys.executable, os.path.join(ROOT, 'tools/dev/playtest/call_function.py'), *exprs], capture_output=True, text=True).stdout
    return [int(l.rsplit('=', 1)[1]) for l in out.strip().split('\n') if '=' in l]
bad = 0
def ok(name, got, want):
    global bad; bad += got != want
    print(f'{"ok " if got == want else "BAD"} {name:44s} got {got} expected {want}')
LEVEL = T['TAMER_ENTITY'] + 0x38
perks = json.load(open(os.path.join(ROOT, 'content/tables/tamer-level.json')))['tamerLevel']['perks']
rows = (('recovery', 'percentPerHour', 13), ('fishingLine', 'tension', 17), ('battleBits', 'percent', 21),
        ('learnChance', 'points', 25), ('birthLifetime', 'hours', 29))
emu('load', state)
for level in range(11):
    poke(LEVEL, 'b', level)
    got = call(*[f'modTamerPerk({slot})' for _, _, slot in rows])
    want = [max([0] + [v for l, v in zip(perks[k]['level'], perks[k][f]) if level >= l]) for k, f, _ in rows]
    ok(f'level {level}: recovery line bits learn life', got, want)
# recovery on the move: HP and MP at 1, the tamer walks for ~10 game minutes
stats = T['PARTNER_ENTITY']
blob = peek(stats, 0x100); cur = None
for off in range(0, 0xf0, 2):                               # base hp, mp, then current hp, mp further on: find the pair twice
    hp, mp = struct.unpack_from('<2h', blob, off)
    if hp >= 100 and mp >= 100:
        for o2 in range(off + 4, min(off + 16, 0xfc), 2):
            if struct.unpack_from('<2h', blob, o2) == (hp, mp): cur = stats + o2; base = (hp, mp)
        if cur: break
for level, moves in ((0, False), (7, True)):
    emu('load', state); poke(LEVEL, 'b', level); poke(cur, '<2h', 1, 1)
    for _ in range(4): emu('seq', 'LEFT 120, RIGHT 120')
    hp, mp = struct.unpack('<2h', peek(cur, 4))
    ok(f'level {level}: HP and MP after walking 960 frames', (hp > 1, mp > 1), (moves, moves))
    print(f'    HP 1 -> {hp} of {base[0]}, MP 1 -> {mp} of {base[1]}')
emu('load', state); poke(LEVEL, 'b', 7); poke(cur, '<2h', 1, 1); emu('wait', '16')
ok('level 7: standing still gives nothing', struct.unpack('<2h', peek(cur, 4)), (1, 1))
if shot:
    for level in (0, 6):
        emu('load', state); poke(LEVEL, 'b', level)
        for i in range(10): poke(T['MOD_TAMER_LEVEL'] + 2 * i, '<h', 100)
        call('modTamerLevelEvent(0,1)'); emu('wait', '3'); emu('shot', shot.replace('.png', f'-{level + 1}.png'))
sys.exit(bad != 0)
