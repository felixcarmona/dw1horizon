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
        self.assertIn('TRIANGLE_MENU_STATE = selection == MENU_MAP ? 7 : 8;', gm)
        self.assertRegex(gm, r'case 7:[^\n]*\n\+?\s*/\* MOD \(world map\)')
        self.assertNotRegex(gm, r'\(CHANGED_INPUT & 0x100\)[^\n]*\n[^\n]*modWorldMap')


class Layout(unittest.TestCase):
    def test_a_hub_keeps_its_links_apart_and_off_the_pictures(self):
        import world_map_route as R
        cells = [(1, 1), (0, 1), (2, 1), (1, 0), (1, 2), (3, 2), (0, 0)]
        boxes = [(64, 53)] * len(cells)
        centre = lambda i: (cells[i][0] * 78, cells[i][1] * 70)
        links = [(0, b, centre(0), centre(b)) for b in range(1, 7)]
        res, stats = R.layout((78, 70), (0, 0), cells, boxes, boxes, links)
        self.assertEqual(stats['squeezed'], 0)
        d = dict(nodes=[dict(x=c[0] * 78, y=c[1] * 70, w=64, h=53) for c in cells], links=[], points=[])
        for (a, b, *_), lay in zip(links, res):
            e = []
            for n, side, t in ((a, lay['sa'], lay['ta']), (b, lay['sb'], lay['tb'])):
                e += list(R.border(centre(n), (64, 53), side, t)) * 2
            d['links'].append(dict(a=a, b=b, ends=e, first=len(d['points']), count=len(lay['pts']), hidden=False))
            d['points'] += lay['pts']
        self.assertEqual(W.own_violations(d), [])
        self.assertEqual(W.spacing_violations(d), [])


@unittest.skipUnless(os.path.isdir(os.path.join(ROOT, 'extracted', 'MAP')), 'needs the player\'s disc files')
class Pack(unittest.TestCase):
    def test_file_reads_back(self):
        data = W.pack(ROOT, None, W.load_table())
        d = W.parse(data)
        nodes, hs = len(d['nodes']), d['hdr_sectors']
        self.assertLessEqual(hs, W.MAX_HDR_SECTORS, 'the viewer reads at most that many header sectors')
        self.assertEqual(len(data) % W.SECTOR, 0)
        self.assertGreaterEqual(len(data), (hs + nodes + len(d['areas'])) * W.SECTOR)   # (the sceneries' thumbnails and the areas' tiles follow)
        for t in d['nodes']:
            self.assertTrue(hs <= t['sector'] < hs + len(data) // W.SECTOR)
            self.assertLessEqual(t['w'], W.THUMB_W)
            self.assertLessEqual(t['h'], W.THUMB_H)
            self.assertEqual(t['w'] % 2, 0)
            self.assertLess(t['area'], len(d['areas']))
        for l in d['links'] + d['alinks']:
            self.assertLessEqual(l['first'] + l['count'], len(d['points']))
            self.assertLessEqual(l['count'] + 2, W.MAX_POLY)
        for l in d['links']:
            self.assertLess(l['a'], nodes)
            self.assertLess(l['b'], nodes)
        for l in d['alinks']:
            self.assertLess(l['a'], len(d['areas']))
            self.assertLess(l['b'], len(d['areas']))
        self.assertLessEqual(len(d['areas']), 40)
        self.assertEqual(len({(a['col'], a['row']) for a in d['areas']}), len(d['areas']), 'two areas on one island cell')
        for a in d['areas']:
            self.assertLess(a['rep'], nodes)
            self.assertEqual((a['w'], a['h']), W.STAMP)
            self.assertTrue(len(data) // W.SECTOR > a['sector'] >= hs + nodes)

    def test_no_link_runs_over_a_tile_that_is_not_its_end(self):
        """The area view's links travel in the gaps between the tiles (a tile is at least as big as a "?" tile), the island's too."""
        d = W.parse(W.pack(ROOT, None, W.load_table()))
        self.assertEqual(W.crossings(d), [])
        self.assertEqual(W.island_crossings(d), [])

    def test_links_stop_at_the_border_and_keep_apart(self):
        """A link ends at its tile's border (no line over any picture, the end tiles' own included, with every place visited and
        with every one a "?" tile), parallel stretches of different links keep 4 pixels (a trunk of one place's links may share
        a road), and at most two bends in a link but a handful."""
        d = W.parse(W.pack(ROOT, None, W.load_table()))
        self.assertEqual(W.own_violations(d), [])
        self.assertEqual(W.own_violations(d, True), [])
        self.assertEqual(W.spacing_violations(d), [])
        self.assertEqual(W.spacing_violations(d, True), [])
        self.assertLessEqual(sum(1 for b in W.bends(d) if b > 2), 6)
        self.assertGreater(sum(1 for b in W.bends(d) if b == 0), 50, 'tiles that face each other are one straight line')

    def test_areas_cover_the_new_zones(self):
        table = W.load_table()
        covered = {s for a in table['areas'] for s in a['screens']}
        self.assertTrue({int(c) for c in table['cells']} <= covered, 'a screen of the map is in no area')

    def test_every_thumbnail_is_its_own_screens(self):
        """A packed thumbnail is the fresh downscale of its screen's own map (no id to file mix-up), variants included."""
        table = W.load_table()
        data = W.pack(ROOT, None, table)
        d = W.parse(data)
        nodes, s2t = len(d['nodes']), d['s2t']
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
