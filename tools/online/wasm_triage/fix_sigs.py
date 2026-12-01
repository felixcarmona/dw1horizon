#!/usr/bin/env python3
"""Make the return types of functions declared differently in different files agree (wasm32 link only).

On the PlayStation a `void` and an `int32_t` return are the same call; in WebAssembly the function type differs and
wasm-ld routes the call through a trap. Rewrites, in a COPY of src/ (never the real tree), every file-level
`void NAME(` to `int32_t NAME(` for the names below. Usage: fix_sigs.py SRC_COPY_DIR"""
import re, sys, pathlib
NAMES = """renderString loadMapSounds2 removeBuffModelObject loadMapSounds BTL_addBuffDiskEffect
initializeBuffModelObject BTL_addBuffRingsEffect addObject modPlateRect removeObject
handleSpecialEvolutions loadVLALL isSoundLoaded tickCameraMoveTo playSound initializeMusic
BTL_addAuraProjectile""".split()
rx = re.compile(r'^(void)(\s+)(%s)\b' % '|'.join(NAMES), re.M)
mem = re.compile(r'^void(\s+)(memcpy|memset|memmove)\b', re.M)
n = 0
voidify = re.compile(r'^int32_t(\s+)(getEntityScreenPos)\b', re.M)
for p in pathlib.Path(sys.argv[1]).rglob('*.c'):
    t = p.read_text(errors='surrogateescape')
    u, k = rx.subn(r'int32_t\2\3', t)
    u, k2 = mem.subn(r'void *\2', u)
    u, k3 = voidify.subn(r'void\1\2', u); k2 += k3
    if k or k2:
        p.write_text(u, errors='surrogateescape'); n += k + k2
# the object-table ticks the game's callers call with one argument that the MIPS code simply ignores
hud = pathlib.Path(sys.argv[1]) / 'btl' / 'battle_hud.c'
h = hud.read_text(errors='surrogateescape')
h, kh = re.subn(r'^void (BTL_initializeFinisherChargeup|BTL_tickBattleEndText)\(void\)', r'void \1(int32_t unused)', h, flags=re.M)
hud.write_text(h, errors='surrogateescape'); n += kh
print('rewrote', n, 'declarations')
