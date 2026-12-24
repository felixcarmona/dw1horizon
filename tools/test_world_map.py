#!/usr/bin/env python3
"""The world map's table (content/tables/world-map.json) and WMAP.DAT (tools/world_map.py)."""
import json
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world_map as W  # noqa: E402

ROOT = W.ROOT


class Table(unittest.TestCase):
    def setUp(self):
        self.t = W.load_table()

    def test_cells_are_unique(self):
        cells = [tuple(v) for v in self.t['cells'].values()]
        self.assertEqual(len(set(cells)), len(cells), 'two places share a cell')
        self.assertGreater(len(cells), 150)

    def test_screens_fit_the_save_bits_and_the_index(self):
        from_table = {s for l in self.t['links'] for s in (l[0], l[2])} | {int(k) for k in self.t['cells']}
        self.assertLess(max(from_table), 384, 'MOD_MAP_SEEN_BYTES (mod_world_map.h) holds ids below 384')
        self.assertLess(max(from_table), W.MAX_SCREEN)


@unittest.skipUnless(os.path.isdir(os.path.join(ROOT, 'extracted', 'MAP')), 'needs the player\'s disc files')
class Pack(unittest.TestCase):
    def test_file_reads_back(self):
        data = W.pack(ROOT, None, W.load_table())
        magic, nodes, links, _, hs = struct.unpack_from('<4sHHHH', data)
        self.assertEqual(magic, b'WMP1')
        self.assertEqual(len(data) % W.SECTOR, 0)
        self.assertEqual(len(data), (hs + nodes) * W.SECTOR)
        for i in range(nodes):
            screen, x, y, w, h, area, _, sector = struct.unpack_from('<HhhBBBBH', data, 16 + 12 * i)
            self.assertTrue(hs <= sector < hs + nodes)
            self.assertLessEqual(w, W.THUMB_W)
            self.assertLessEqual(h, W.THUMB_H)
            self.assertEqual(w % 2, 0)
        for i in range(links):
            a, b = struct.unpack_from('<HH', data, 16 + 12 * nodes + 8 * i)
            self.assertLess(a & 0x7FFF, nodes)
            self.assertLess(b, nodes)


if __name__ == '__main__':
    unittest.main()
