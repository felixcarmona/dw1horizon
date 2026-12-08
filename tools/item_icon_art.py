"""Draw our own item icons into the player's item sheet (entry 6 of ETCDAT/ETCTIM.BIN).

Each content/item-icons/<item>.txt is a 16x16 grid of indices into the palette row the item already uses,
so no palette changes. Items 0..127 replace their own cell of the sheet. The sheet has no free cell, so
items 128 and up get a second, small page: one more 4 bpp TIM appended to the stack, at the free corner
of the CLUT strip (VRAM 240,488, 16x16 halfwords = four 16x16 icons in a row; setItemTexture in
utils2.c reads it). The file stays inside the 62 sectors the title reads it into.
"""
import pathlib
import struct

ICONS = pathlib.Path(__file__).resolve().parents[1] / 'content/item-icons'
ENTRY = 6
FIRST_EXTRA = 128               # NUM_ORIGINAL_ITEMS
EXTRA_X, EXTRA_Y = 240, 488     # MOD_ITEM_ICONS_X/_Y in utils2.c
EXTRA_CELLS = 4                 # 64 pixels of free strip, 16 rows (rows 504..511 are too short for a cell)
MAX_BYTES = 62 * 2048           # the title reads ETCTIM.BIN into 0x80010000..0x8002F000


def load(path):
    """16 rows of 16 palette indices."""
    rows = [line for line in path.read_text().splitlines() if line and not line.startswith('#')]
    if len(rows) != 16 or any(len(row) != 16 for row in rows):
        raise ValueError(f'{path.name}: an item icon is 16 rows of 16')
    return [[0 if c == '.' else int(c, 16) for c in row] for row in rows]


def entries(data):
    """(offset, pixel offset, x, y, w, h) of each TIM in the stack."""
    out = []
    offset = 0
    while offset + 8 <= len(data) and struct.unpack_from('<I', data, offset)[0] == 0x10:
        flags = struct.unpack_from('<I', data, offset + 4)[0]
        pixel = offset + 8
        if flags & 8:
            pixel += struct.unpack_from('<I', data, pixel)[0]
        size, x, y, w, h = struct.unpack_from('<IHHHH', data, pixel)
        out.append((offset, pixel + 12, x, y, w, h))
        offset = (pixel + size + 3) & ~3
    return out


def sheet(data):
    """Offset of the item sheet's pixels in ETCTIM.BIN."""
    stack = entries(data)
    if len(stack) <= ENTRY:
        raise ValueError('invalid TIM stack')
    _, pixels, x, y, w, h = stack[ENTRY]
    if (x, y, w, h) != (320, 0, 64, 128):
        raise ValueError('unexpected item sheet placement')
    return pixels


def pack(row):
    return bytes(row[x] | row[x + 1] << 4 for x in range(0, 16, 2))


def build(data):
    """ETCTIM.BIN with our icons in their cells, and the page of items past 127 appended."""
    out = bytearray(data)
    pixels = sheet(out)
    if any((x, y) == (EXTRA_X, EXTRA_Y) for _, _, x, y, _, _ in entries(out)):
        raise ValueError('ETCTIM.BIN already has the page of new item icons')
    extra = bytearray(EXTRA_CELLS * 8 * 16)
    for path in sorted(ICONS.glob('*.txt')):
        item = int(path.stem)
        if 0 <= item < FIRST_EXTRA:
            for y, row in enumerate(load(path)):
                offset = pixels + (item // 16 * 16 + y) * 128 + item % 16 * 8
                out[offset:offset + 8] = pack(row)
        elif item < FIRST_EXTRA + EXTRA_CELLS:
            cell = item - FIRST_EXTRA
            for y, row in enumerate(load(path)):
                offset = y * EXTRA_CELLS * 8 + cell * 8
                extra[offset:offset + 8] = pack(row)
        else:
            raise ValueError(f'{path.name}: item icons go up to {FIRST_EXTRA + EXTRA_CELLS - 1}')
    end = entries(out)[-1]
    tail = (end[1] + end[4] * end[5] * 2 + 3) & ~3
    words = EXTRA_CELLS * 4
    out[tail:] = struct.pack('<IIIHHHH', 0x10, 0, 12 + len(extra), EXTRA_X, EXTRA_Y, words, 16) + extra
    if len(out) > MAX_BYTES:
        raise ValueError(f'ETCTIM.BIN would be {len(out)} bytes, past the {MAX_BYTES} the title reads')
    return bytes(out)
