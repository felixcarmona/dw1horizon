"""Draw our own item icons into the player's item sheet (entry 6 of ETCDAT/ETCTIM.BIN).

Each content/item-icons/<item>.txt is a 16x16 grid of indices into the palette row the item already uses,
so no palette changes. Items 0..127 replace their own cell of the sheet. The sheet has no free cell, so the
items from 128 on draw from three places of VRAM with nothing else in them (setItemTexture in utils2.c
reads them; its MOD_ITEM_PAGE_* and its static assert hold the numbers of PAGES):

- 128..131: the free corner of the CLUT strip, VRAM 240,488, 16x16 halfwords = four icons in a row,
  one more 4 bpp TIM appended to the stack (rows 504..511 below it are too short for a cell, so the same TIM
  carries the own palette rows there, see below);
- 132..143: the empty last row of the evolution chart's portrait sheet (SBOY.TIM, entry 5 at 512,256):
  VRAM 528..575 x 416..431, twelve cells in a row, written into the sheet's own texels, no byte added. The
  arena reads the loose ETCDAT/SBOY.TIM again (std_setup.c), so that file gets the same cells (sboy());
- 144..151: between the battle effects DEFEFF (768,384, to row 431) and EX (768,448), VRAM 768..799 x
  432..447, eight cells in a row, one more TIM appended to the stack once one of them has a drawing.

Own palettes: the items from 141 on (the LB disks) are blue with their own accents, and no row of the disc's
24-row item palette (VRAM 224,488, all in use) has that, so content/item-icons/palettes.json holds more rows. They
are written as more 16-halfword rows under the first page's cells, VRAM 240,504.. (the page TIM is taller, no new
header); setItemTexture reads ITEM_CLUT_DATA[item] as the row there for items >= MOD_ITEM_CLUT_FIRST.

Every cell must be empty (all texels 0) before it is drawn on, on every base disc, or the build stops.
The last cell of a row is drawn 15 texels wide (u 240, setItemTexture, as the sheet's last column).

The title reads the whole file into the load area at 0x80010000 (loadStackedTIMFile); it may take 63
sectors (to 0x8002F800): nothing lives there at any of its readers (title, new game, continue, New Game
Plus, the VS screens; the VS mode reads the 66-sector STDDAT/STDTIM.BIN to the same place just before
its own ETCTIM.BIN).
"""
import json
import pathlib
import struct

ICONS = pathlib.Path(__file__).resolve().parents[1] / 'content/item-icons'
ENTRY = 6
SBOY_ENTRY = 5
SBOY_PATH = 'ETCDAT/SBOY.TIM'
SBOY_AT = (512, 256, 64, 256)   # the chart sheet's VRAM rectangle (halfwords)
FIRST_EXTRA = 128               # NUM_ORIGINAL_ITEMS
# (first item, VRAM x, y in halfwords, cells in a row, appended): setItemTexture's MOD_ITEM_PAGE_*
PAGES = ((128, 240, 488, 4, 'always'),
         (132, 528, 416, 12, None),
         (144, 768, 432, 8, 'drawn'))
LAST_ITEM = PAGES[-1][0] + PAGES[-1][3] - 1
EXTRA_X, EXTRA_Y, EXTRA_CELLS = PAGES[0][1:4]
PALETTES = ICONS / 'palettes.json'
CLUT_FIRST_ITEM = 141           # MOD_ITEM_CLUT_FIRST: items from here take their palette row from under PAGES[0]
CLUT_MAX_ROWS = 8               # VRAM y 504..511 of the first page's column
MAX_BYTES = 63 * 2048           # 0x80010000..0x8002F800, see above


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


def palette_rows(folder=ICONS):
    """The own palette rows as 16 halfwords each (5 bits a channel; entry 0 and null = 0, transparent)."""
    path = pathlib.Path(folder) / PALETTES.name
    doc = json.loads(path.read_text()) if path.exists() else {}
    rows = doc.get('rows', [])
    if doc and doc['first_item'] != CLUT_FIRST_ITEM:
        raise ValueError('palettes.json: first_item is not MOD_ITEM_CLUT_FIRST')
    if len(rows) > CLUT_MAX_ROWS:
        raise ValueError(f'palettes.json: at most {CLUT_MAX_ROWS} rows fit under the first page')
    out = []
    for row in rows:
        if len(row) != 16 or row[0] is not None:
            raise ValueError('palettes.json: a row is 16 entries with entry 0 transparent (null)')
        halves = []
        for colour in row:
            if colour is None:
                halves.append(0)
                continue
            r, g, b = (round(int(colour[i:i + 2], 16) * 31 / 255) for i in (1, 3, 5))
            halves.append(r | g << 5 | b << 10 or 1)   # a drawn colour is never the transparent 0
        out.append(halves)
    return out


def icons(folder=ICONS):
    """{item: rows} of the drawings."""
    out = {}
    for path in sorted(pathlib.Path(folder).glob('*.txt')):
        item = int(path.stem)
        if not 0 <= item <= LAST_ITEM:
            raise ValueError(f'{path.name}: item icons go up to {LAST_ITEM}')
        out[item] = load(path)
    return out


def chart_cell(pixels, cell, row):
    """Offset of a row of a cell of the chart sheet's empty row (pixels: the sheet's first texel)."""
    _, x, y, _, _ = PAGES[1]
    sx, sy, sw, _ = SBOY_AT
    return pixels + ((y - sy + row) * sw + x - sx + cell * 4) * 2


def stamp_sheet(out, pixels, drawn):
    """The chart sheet's empty row gets icons 132..143; fails if any of its cells is not empty."""
    first, _, _, cells, _ = PAGES[1]
    for cell in range(cells):
        for row in range(16):
            offset = chart_cell(pixels, cell, row)
            if any(out[offset:offset + 8]):
                raise ValueError(f'the chart sheet has art where item {first + cell} would go')
    for item, rows in drawn.items():
        if first <= item < first + cells:
            for row, line in enumerate(rows):
                offset = chart_cell(pixels, item - first, row)
                out[offset:offset + 8] = pack(line)


def appended(index, drawn, folder=ICONS):
    """The TIM of an appended page, or None."""
    first, x, y, cells, when = PAGES[index]
    mine = {item - first: rows for item, rows in drawn.items() if first <= item < first + cells}
    if when == 'drawn' and not mine:
        return None
    palettes = palette_rows(folder) if index == 0 else []
    pixels = bytearray(cells * 8 * 16)
    for cell, rows in mine.items():
        for row, line in enumerate(rows):
            offset = row * cells * 8 + cell * 8
            pixels[offset:offset + 8] = pack(line)
    for halves in palettes:
        pixels += struct.pack('<16H', *halves)
    return struct.pack('<IIIHHHH', 0x10, 0, 12 + len(pixels), x, y, cells * 4, 16 + len(palettes)) + bytes(pixels)


def build(data, folder=ICONS):
    """ETCTIM.BIN with our icons in their cells, and the appended pages of the items past 127."""
    out = bytearray(data)
    pixels = sheet(out)
    stack = entries(out)
    if any((x, y) in ((p[1], p[2]) for p in PAGES) for _, _, x, y, _, _ in stack):
        raise ValueError('ETCTIM.BIN already has a page of new item icons')
    if tuple(stack[SBOY_ENTRY][2:]) != SBOY_AT:
        raise ValueError('unexpected chart sheet placement')
    drawn = icons(folder)
    for item, rows in drawn.items():
        if item < FIRST_EXTRA:
            for y, row in enumerate(rows):
                offset = pixels + (item // 16 * 16 + y) * 128 + item % 16 * 8
                out[offset:offset + 8] = pack(row)
    stamp_sheet(out, stack[SBOY_ENTRY][1], drawn)
    end = stack[-1]
    del out[(end[1] + end[4] * end[5] * 2 + 3) & ~3:]
    for index in (0, 2):
        tim = appended(index, drawn, folder)
        if tim is not None:
            out += tim
    if len(out) > MAX_BYTES:
        raise ValueError(f'ETCTIM.BIN would be {len(out)} bytes, past the {MAX_BYTES} the title reads')
    return bytes(out)


def sboy(data, folder=ICONS):
    """The loose ETCDAT/SBOY.TIM (the arena's copy of ETCTIM.BIN's entry 5) with the same cells."""
    out = bytearray(data)
    stack = entries(out)
    if len(stack) != 1 or tuple(stack[0][2:]) != SBOY_AT:
        raise ValueError('unexpected SBOY.TIM')
    stamp_sheet(out, stack[0][1], icons(folder))
    return bytes(out)
