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

    def test_groups_are_disjoint_and_the_viewer_knows_them(self):
        """Every group is a place with sceneries: the viewer's modMapPlace (map.c, in the patch) lists the same screens."""
        import re
        seen = set()
        for g in self.t['groups']:
            self.assertFalse(seen & set(g), 'a screen is in two groups')
            seen |= set(g)
        self.assertLessEqual(len(self.t['groups']), 7, 'MOD_MAP_PLACES (mod_world_map.h)')
        patch = open(os.path.join(ROOT, 'mods', 'patches', 'World-Map-a-viewer-of-the-island-s-screens-and-links.patch')).read()
        m = re.search(r'int32_t modMapPlace\(int32_t screen\)\n\+\{(.*?)\n\+\}', patch, re.S)
        self.assertTrue(m, 'modMapPlace not found in the patch')
        body = '\n'.join(l[1:] for l in m.group(1).split('\n'))
        c_places = {}                    # what the C function says, read from its text: the conditions before each "return n;"
        for cond, n in re.findall(r'((?:(?!return).)*?)return (-?\d+);', body, re.S):
            n = int(n)
            if n < 0:
                continue
            for a, b in re.findall(r'screen >= (\d+) && screen <= (\d+)', cond):
                c_places.update({x: n for x in range(int(a), int(b) + 1)})
            for x in re.findall(r'(?:screen == |case )(\d+)', cond):
                c_places[int(x)] = n
        t_places = {s: n for n, g in enumerate(self.t['groups']) for s in g}
        self.assertEqual(c_places, t_places, 'map.c modMapPlace and the table groups differ')

    def test_the_triangle_menu_opens_it_and_select_does_not(self):
        """The Map entry of the Triangle menu is the way in: state 7 calls modWorldMap, the Player tab's SELECT is gone."""
        patch = open(os.path.join(ROOT, 'mods', 'patches', 'World-Map-a-viewer-of-the-island-s-screens-and-links.patch')).read()
        gm = patch[patch.index('diff --git a/src/main/game_menu.c'):]
        gm = gm[:gm.index('\ndiff --git', 1)]
        self.assertIn('TRIANGLE_MENU_STATE = 7;', gm)
        self.assertRegex(gm, r'case 7:[^\n]*\n\+?\s*/\* MOD \(world map\)')
        self.assertNotRegex(gm, r'\(CHANGED_INPUT & 0x100\)[^\n]*\n[^\n]*modWorldMap')


@unittest.skipUnless(os.path.isdir(os.path.join(ROOT, 'extracted', 'MAP')), 'needs the player\'s disc files')
class Pack(unittest.TestCase):
    def test_file_reads_back(self):
        data = W.pack(ROOT, None, W.load_table())
        magic, nodes, links, _, hs = struct.unpack_from('<4sHHHH', data)
        self.assertEqual(magic, b'WMP1')
        self.assertLessEqual(hs, 4, 'the viewer reads at most 4 header sectors')
        self.assertEqual(len(data) % W.SECTOR, 0)
        self.assertGreaterEqual(len(data), (hs + nodes) * W.SECTOR)   # (the sceneries' thumbnails follow)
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

    def test_every_thumbnail_is_its_own_screens(self):
        """A packed thumbnail is the fresh downscale of its screen's own map (no id to file mix-up), variants included."""
        table = W.load_table()
        data = W.pack(ROOT, None, table)
        nodes, links, _, hs = struct.unpack_from('<HHHH', data, 4)
        s2n_at = 16 + 12 * nodes + 8 * links
        s2t = struct.unpack_from(f'<{W.MAX_SCREEN}H', data, s2n_at + 2 * W.MAX_SCREEN)
        files = W.screen_files(ROOT, W.new_screen_dirs(ROOT))
        sector_of = {}
        for i in range(nodes):
            screen, *_, sec = struct.unpack_from('<HhhBBBBH', data, 16 + 12 * i)
            sector_of[screen] = sec
        for sid, sec in enumerate(s2t):
            if sec:
                sector_of[sid] = sec
        checked = 0
        for sid, sec in sector_of.items():
            paths = W.find_map(ROOT, files[sid], None)
            m, t = W.open_map(paths)
            fresh = W.thumb_sector(*W.thumbnail(m, t))
            self.assertEqual(data[sec * W.SECTOR:(sec + 1) * W.SECTOR], fresh, f'screen {sid}')
            checked += 1
        for g in table['groups']:       # every member of a group has its own picture
            for sid in g:
                if sid in files and W.find_map(ROOT, files[sid], None):
                    self.assertIn(sid, sector_of, f'group member {sid} has no picture of its own')
        self.assertGreater(checked, 100)


if __name__ == '__main__':
    unittest.main()
