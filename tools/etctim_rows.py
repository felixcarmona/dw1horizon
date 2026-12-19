#!/usr/bin/env python3
"""Check that the evolution scene finds its palette rows in every copy of ETCDAT/ETCTIM.BIN.

The evolution overlay (decomp src/evl/evl.c, EVL_restorePalettes) gives back the rows at (272, 480), the poop's at
(96, 501) and the items' at (224, 488) from ETCTIM.BIN, read at fixed offsets: for each, the offset of its TIM's palette
block header, the block's (x, y) and (width, height), and the row's offset after the header. It reads one sector and
takes the row only when the header there matches. A copy whose layout moved would make the scene fall back to its VRAM
readback without a word, so this stops the build instead.

usage: etctim_rows.py EVL_C ETCTIM.BIN...
"""
import re
import struct
import sys


def rows_of(evl_c):
    """-> [(header offset, xy, wh, row offset, snapshot offset, bytes)] from evl.c's table, or None without one"""
    m = re.search(r'static const uint32_t rows\[3\]\[6\] = \{(.*?)\n\t\};', open(evl_c).read(), re.S)
    if not m:
        return None
    body = re.sub(r'/\*.*?\*/', '', m.group(1), flags=re.S)
    return [tuple(eval(v, {}) for v in row.split(',')) for row in re.findall(r'\{([^}]*)\}', body)]


def check(rows, path):
    data = open(path, 'rb').read()
    errors = []
    for at, xy, wh, row, _, size in rows:
        if (at & 0x7FF) + row + size > 0x800:
            errors.append(f'{at}: the row is not in the header\'s sector')
        elif at % 4 or at + 12 > len(data) or struct.unpack_from('<II', data, at + 4) != (xy, wh):
            x, y = xy & 0xFFFF, xy >> 16
            errors.append(f'{at}: no palette block for ({x}, {y}) there')
    return [f'{path}: {e}' for e in errors]


def main(argv):
    rows = rows_of(argv[1])
    if rows is None:
        return 0
    errors = [e for path in argv[2:] for e in check(rows, path)]
    for e in errors:
        print(e)
    if errors:
        print('ETCTIM.BIN moved its palette rows: update EVL_restorePalettes\'s offsets (decomp src/evl/evl.c)')
        return 1
    print(f'ETCTIM.BIN palette rows for the evolution scene: {len(argv) - 2} copies match')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
