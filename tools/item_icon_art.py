"""Draw our own item icons into the player's item sheet (entry 6 of ETCDAT/ETCTIM.BIN).

Each content/item-icons/<item>.txt is a 16x16 grid of indices into the palette row the item already uses,
so no palette and no other cell changes.
"""
import pathlib
import struct

ICONS = pathlib.Path(__file__).resolve().parents[1] / 'content/item-icons'
ENTRY = 6


def load(path):
    """16 rows of 16 palette indices."""
    rows = [line for line in path.read_text().splitlines() if line and not line.startswith('#')]
    if len(rows) != 16 or any(len(row) != 16 for row in rows):
        raise ValueError(f'{path.name}: an item icon is 16 rows of 16')
    return [[0 if c == '.' else int(c, 16) for c in row] for row in rows]


def sheet(data):
    """Offset of the item sheet's pixels in ETCTIM.BIN."""
    offset = 0
    for index in range(ENTRY + 1):
        magic, flags = struct.unpack_from('<II', data, offset)
        if magic != 0x10:
            raise ValueError('invalid TIM stack')
        pixel = offset + 8
        if flags & 8:
            pixel += struct.unpack_from('<I', data, pixel)[0]
        size, x, y, w, h = struct.unpack_from('<IHHHH', data, pixel)
        if index == ENTRY:
            if (x, y, w, h) != (320, 0, 64, 128):
                raise ValueError('unexpected item sheet placement')
            return pixel + 12
        offset = (pixel + size + 3) & ~3


def build(data):
    """ETCTIM.BIN with our icons in their cells."""
    out = bytearray(data)
    pixels = sheet(out)
    for path in sorted(ICONS.glob('*.txt')):
        item = int(path.stem)
        if not 0 <= item < 128:
            # The sheet is 16x8 cells, one per original item. Items past 127 point at an
            # existing cell (MOD_ITEM_ICON_CELL in utils2.c) until they get room of their own.
            raise ValueError(f'{path.name}: the item sheet holds cells 0..127 only')
        for y, row in enumerate(load(path)):
            offset = pixels + (item // 16 * 16 + y) * 128 + item % 16 * 8
            out[offset:offset + 8] = bytes(row[x] | row[x + 1] << 4 for x in range(0, 16, 2))
    return bytes(out)
