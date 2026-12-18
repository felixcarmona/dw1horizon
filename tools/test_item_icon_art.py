#!/usr/bin/env python3
"""Our item icons replace only their own cells of the player's item sheet; the items past 127 draw from
three pages of otherwise empty VRAM (tools/item_icon_art.py, setItemTexture in utils2.c)."""
import pathlib
import re
import tempfile
import unittest

from tools import item_icon_art as art

ETCTIM = pathlib.Path('extracted/ETCDAT/ETCTIM.BIN')
SBOY = pathlib.Path('extracted', art.SBOY_PATH)
PATCH = pathlib.Path(__file__).resolve().parents[1] / 'mods/patches/Items-up-to-151-twenty-more-item-icon-cells-in-the-c.patch'


def glyph(n):
    """A distinct 16x16 test drawing: the cell number in binary as bars, framed."""
    rows = []
    for y in range(16):
        row = ''
        for x in range(16):
            edge = x in (0, 15) or y in (0, 15)
            bar = 2 <= y <= 13 and 2 <= x <= 13 and (n >> ((x - 2) // 3)) & 1
            row += 'f' if edge else ('9' if bar else '.')
        rows.append(row)
    return '\n'.join(rows) + '\n'


def drawn_folder(folder, items):
    for item in items:
        (pathlib.Path(folder) / f'{item}.txt').write_text(glyph(item))
    return folder


class ItemIconArt(unittest.TestCase):
    def test_icons_are_grids(self):
        for path in art.ICONS.glob('*.txt'):
            art.load(path)

    def test_pages_are_the_c_side_numbers(self):
        """The pages of tools/item_icon_art.py are setItemTexture's (the patch's defines and static assert)."""
        text = PATCH.read_text()
        defines = dict(re.findall(r'^\+#define (MOD_ITEM_PAGE\w+)\s+(\d+)', text, re.M))
        for i, (first, x, y, cells, _) in enumerate(art.PAGES):
            self.assertEqual((int(defines[f'MOD_ITEM_PAGE{i}_X']), int(defines[f'MOD_ITEM_PAGE{i}_Y']),
                              int(defines[f'MOD_ITEM_PAGE{i}_CELLS'])), (x, y, cells))
        self.assertEqual(sum(p[3] for p in art.PAGES), art.LAST_ITEM + 1 - art.FIRST_EXTRA)
        self.assertEqual(art.LAST_ITEM, 151)
        self.assertIn('NUM_ITEMS - NUM_ORIGINAL_ITEMS <= MOD_ITEM_PAGE0_CELLS + MOD_ITEM_PAGE1_CELLS + '
                      'MOD_ITEM_PAGE2_CELLS', text)

    def test_only_the_icon_cells_change(self):
        if not ETCTIM.exists():
            self.skipTest('needs the player DW1 extraction')
        before = ETCTIM.read_bytes()
        after = art.build(before)
        pixels = art.sheet(before)
        allowed = set()
        for path in art.ICONS.glob('*.txt'):
            item = int(path.stem)
            if item >= art.FIRST_EXTRA:
                continue
            for y in range(16):
                start = pixels + (item // 16 * 16 + y) * 128 + item % 16 * 8
                allowed.update(range(start, start + 8))
        # the drawn items 132..143 sit in the chart sheet's empty row (their cells are new, not the 128-cell sheet's)
        sboy = art.entries(before)[art.SBOY_ENTRY][1]
        for cell in range(12):
            allowed.update(art.chart_cell(sboy, cell, r) + k for r in range(16) for k in range(8))
        changed = {i for i, (a, b) in enumerate(zip(before, after[:len(before)])) if a != b}
        self.assertTrue(changed)
        self.assertLessEqual(changed, allowed)

    def test_new_items_get_an_appended_page(self):
        if not ETCTIM.exists():
            self.skipTest('needs the player DW1 extraction')
        before = ETCTIM.read_bytes()
        after = art.build(before)
        self.assertEqual(len(art.entries(after)), len(art.entries(before)) + 1)
        offset, pixels, x, y, w, h = art.entries(after)[-1]
        self.assertEqual((offset, x, y, w, h), (len(before), art.EXTRA_X, art.EXTRA_Y, art.EXTRA_CELLS * 4, 16))
        self.assertEqual(len(after), pixels + w * h * 2)
        self.assertLessEqual((len(after) + 2047) // 2048, (len(before) + 2047) // 2048)
        for path in art.ICONS.glob('*.txt'):
            item = int(path.stem)
            if not art.FIRST_EXTRA <= item < art.FIRST_EXTRA + art.EXTRA_CELLS:
                continue
            for row, line in enumerate(art.load(path)):
                start = pixels + row * w * 2 + (item - art.FIRST_EXTRA) * 8
                self.assertEqual(after[start:start + 8], art.pack(line))
        with self.assertRaises(ValueError):
            art.build(after)

    def test_every_new_cell_lands_in_its_page(self):
        """All 24 cells past 127 drawn: the first page and the sheet stay as they were, the chart sheet's empty
        row and the third page carry the drawings, the loose SBOY.TIM gets the same row, and the file fits."""
        if not ETCTIM.exists() or not SBOY.exists():
            self.skipTest('needs the player DW1 extraction')
        before = ETCTIM.read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            items = range(art.FIRST_EXTRA, art.LAST_ITEM + 1)
            after = art.build(before, drawn_folder(folder, items))
            loose = art.sboy(SBOY.read_bytes(), folder)
            drawn = art.icons(folder)
        stack = art.entries(after)
        self.assertEqual(len(stack), len(art.entries(before)) + 2)
        self.assertLessEqual(len(after), art.MAX_BYTES)
        # the 128-cell sheet: untouched by items past 127
        sheet = art.sheet(before)
        self.assertEqual(after[sheet:sheet + 64 * 128 * 2], before[sheet:sheet + 64 * 128 * 2])
        # the chart sheet changes only in its empty row, in both copies
        sboy = stack[art.SBOY_ENTRY][1]
        changed = {i for i, (a, b) in enumerate(zip(before, after[:len(before)])) if a != b}
        row = {art.chart_cell(sboy, cell, r) + k for cell in range(12) for r in range(16) for k in range(8)}
        self.assertTrue(changed)
        self.assertLessEqual(changed, row)
        loose_pixels = art.entries(loose)[0][1]
        self.assertEqual(loose[loose_pixels:], after[sboy:sboy + 64 * 256 * 2])
        for item in items:
            index = next(i for i, p in enumerate(art.PAGES) if p[0] <= item < p[0] + p[3])
            first, x, y, cells, _ = art.PAGES[index]
            for r, line in enumerate(drawn[item]):
                if index == 1:
                    start = art.chart_cell(sboy, item - first, r)
                else:
                    tim = next(e for e in stack if (e[2], e[3]) == (x, y))
                    self.assertEqual(tim[4:], (cells * 4, 16))
                    start = tim[1] + r * cells * 8 + (item - first) * 8
                self.assertEqual(after[start:start + 8], art.pack(line))

    def test_an_occupied_cell_stops_the_build(self):
        if not SBOY.exists():
            self.skipTest('needs the player DW1 extraction')
        data = bytearray(SBOY.read_bytes())
        data[art.chart_cell(art.entries(data)[0][1], 11, 15) + 7] = 0x10
        with self.assertRaises(ValueError):
            art.sboy(bytes(data))

    def test_icons_past_the_last_page_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            drawn_folder(folder, [art.LAST_ITEM + 1])
            with self.assertRaises(ValueError):
                art.icons(folder)


if __name__ == '__main__':
    unittest.main()
