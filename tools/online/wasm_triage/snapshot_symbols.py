#!/usr/bin/env python3
"""snapshot_symbols.py ELF RAM.bin OUT.json: the symbols of a built executable and which of its function addresses
a RAM snapshot holds as pointers (the game keeps object tick/render functions in RAM tables).
OUT.json: funcs {name: [addr,size]}, objs [[name, addr, size, local]], textEnd, fnptrs {addr: [name, count]}."""
import bisect, json, struct, sys
elf = open(sys.argv[1], 'rb').read()
ram = open(sys.argv[2], 'rb').read()
shoff, = struct.unpack_from('<I', elf, 0x20)
shentsize, shnum, shstr = struct.unpack_from('<HHH', elf, 0x2E)
secs = [struct.unpack_from('<10I', elf, shoff + k * shentsize) for k in range(shnum)]
sn = secs[shstr]
secname = [elf[sn[4] + s[0]:elf.index(b'\0', sn[4] + s[0])].decode() for s in secs]
KEEP = ('.main', '.BTL')   # the overlays share addresses; the battle runs with main + BTL loaded
funcs, objs = {}, []
for _, kind, _, _, off, size, link, _, _, entsize in secs:
    if kind != 2 or not entsize:
        continue
    st = secs[link]
    for k in range(size // entsize):
        no, value, sz, info, _, shndx = struct.unpack_from('<IIIBBH', elf, off + k * entsize)
        if not no or not shndx:
            continue
        name = elf[st[4] + no:elf.index(b'\0', st[4] + no)].decode()
        typ, bind = info & 15, info >> 4
        if shndx >= len(secs) or (secname[shndx] not in KEEP and secname[shndx] not in ('.sbss', '.bss', '.sdata', '.data', '.rodata')):
            continue
        if typ == 2:
            funcs[name] = [value, sz]
        elif typ == 1:
            objs.append([name, value, sz, bind == 0])
ranges = sorted((a, a + max(s, 4)) for a, s in funcs.values())   # instruction words: skipped when scanning for pointers
text_lo, text_hi = ranges[0][0], max(b for a, b in ranges)
byaddr = {}
for n, (a, s) in funcs.items():
    byaddr.setdefault(a, n)
starts = [a for a, b in ranges]
fp = {}
for o in range(0x10000, len(ram) - 3, 4):
    w = struct.unpack_from('<I', ram, o)[0]
    a = o | 0x80000000
    k = bisect.bisect_right(starts, a) - 1
    if k >= 0 and a < ranges[k][1]:
        continue                      # inside a function: instruction words, not pointers
    if w in byaddr:
        e = fp.setdefault(w, [byaddr[w], 0]); e[1] += 1
json.dump({'funcs': funcs, 'objs': objs, 'textLo': text_lo, 'textHi': text_hi, 'fnptrs': {str(k): v for k, v in fp.items()}},
          open(sys.argv[3], 'w'))
print(len(funcs), 'functions', len(objs), 'objects', len(fp), 'distinct function pointers in the snapshot; code', hex(text_lo), hex(text_hi))
