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
        self.assertEqual(len(before), len(after))
        pixels = art.sheet(before)
        allowed = set()
        for path in art.ICONS.glob('*.txt'):
            item = int(path.stem)
            for y in range(16):
                start = pixels + (item // 16 * 16 + y) * 128 + item % 16 * 8
                allowed.update(range(start, start + 8))
        changed = {i for i, (a, b) in enumerate(zip(before, after)) if a != b}
        self.assertTrue(changed)
        self.assertLessEqual(changed, allowed)


if __name__ == '__main__':
    unittest.main()
