#!/usr/bin/env python3
"""Our item icons replace only their own cells of the player's item sheet."""
import pathlib
import unittest

from tools import item_icon_art as art


class ItemIconArt(unittest.TestCase):
    def test_icons_are_grids(self):
        for path in art.ICONS.glob('*.txt'):
            art.load(path)

    def test_only_the_icon_cells_change(self):
        source = pathlib.Path('extracted/ETCDAT/ETCTIM.BIN')
        if not source.exists():
            self.skipTest('needs the player DW1 extraction')
        before = source.read_bytes()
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
        changed = {i for i, (a, b) in enumerate(zip(before, after[:len(before)])) if a != b}
        self.assertTrue(changed)
        self.assertLessEqual(changed, allowed)

    def test_new_items_get_an_appended_page(self):
        source = pathlib.Path('extracted/ETCDAT/ETCTIM.BIN')
        if not source.exists():
            self.skipTest('needs the player DW1 extraction')
        before = source.read_bytes()
        after = art.build(before)
        self.assertEqual(len(art.entries(after)), len(art.entries(before)) + 1)
        offset, pixels, x, y, w, h = art.entries(after)[-1]
        self.assertEqual((offset, x, y, w, h), (len(before), art.EXTRA_X, art.EXTRA_Y, art.EXTRA_CELLS * 4, 16))
        self.assertEqual(len(after), pixels + w * h * 2)
        self.assertLessEqual((len(after) + 2047) // 2048, (len(before) + 2047) // 2048)
        for path in art.ICONS.glob('*.txt'):
            item = int(path.stem)
            if item < art.FIRST_EXTRA:
                continue
            for row, line in enumerate(art.load(path)):
                start = pixels + row * w * 2 + (item - art.FIRST_EXTRA) * 8
                self.assertEqual(after[start:start + 8], art.pack(line))
        with self.assertRaises(ValueError):
            art.build(after)


if __name__ == '__main__':
    unittest.main()
