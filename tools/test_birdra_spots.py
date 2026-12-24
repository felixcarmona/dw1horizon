"""Birdramon's transport: the original 6 landings plus Horizon's 3, gated by Hawkmon's recruit bit.

Checks the table (content/tables/shops.json "birdraTransport"), the C patch (row count, label, way back), and the
landing points the maps get (exit 9 via content/maps "warps"): docs/reference/world.md "Birdramon".
    python3 -m unittest tools/test_birdra_spots.py
"""
import json
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import content
import dwmap
from check_entry_overlap import check_start, species_radii
from dws.recruitment import recruit_trigger
from maps import reach

HAWKMON = 184
# target screen, .MAP, cost, landing (x, z), screen changeMap names as the way back, the exit of it that leads in
NEW = [(21, 'MIHA03', 1000, (123, 680), 19, 2),
       (35, 'DGHA02', 1000, (-2006, 3719), 34, 0),
       (140, 'GKYO01', 3000, (-2642, 1459), 139, 1)]
PATCH = ROOT / 'mods/patches/Birdramon-spots-three-more-landings-once-Hawkmon-is-.patch'


def rows():
    return json.loads((ROOT / 'content/tables/shops.json').read_text())['birdraTransport']


class Table(unittest.TestCase):
    def test_nine_targets_the_last_three_need_hawkmon(self):
        r = rows()
        self.assertEqual(len(r), 9)
        self.assertEqual(recruit_trigger(HAWKMON), 0x8000 + HAWKMON)
        for row, (screen, _, cost, _, _, _) in zip(r[6:], NEW):
            self.assertEqual((row['map'], row['unk1'], row['trigger'], row['cost']),
                             (screen, 9, recruit_trigger(HAWKMON), cost))
        # the original 6 are untouched and none of them needs Hawkmon
        self.assertEqual([x['map'] for x in r[:6]], [38, 70, 79, 93, 119, 105])
        self.assertNotIn(recruit_trigger(HAWKMON), [x['trigger'] for x in r[:6]])

    def test_original_six_match_the_disc(self):
        import balance
        exe = ROOT / 'extracted/SLUS_010.32'
        if not exe.exists():
            self.skipTest('no USA extraction')
        addr, size = balance.original_symbols()['birdraTransport']
        self.assertEqual(size, 6 * struct.calcsize('<BBHI'))
        off = addr - balance.FILE_BASE['SLUS_010.32']
        disc = list(struct.iter_unpack('<BBHI', exe.read_bytes()[off:off + size]))
        self.assertEqual([(x['map'], x['unk1'], x['trigger'], x['cost']) for x in rows()[:6]], disc)

    def test_balance_writes_nine_rows(self):
        import balance
        self.assertEqual(balance._SMALL_COUNTS['birdraTransport'], 9)
        self.assertEqual(balance._ORIGINAL_COUNTS['birdraTransport'], 6)


class Patch(unittest.TestCase):
    def setUp(self):
        # the added lines, without the diff's '+'
        self.text = '\n'.join(l[1:] for l in PATCH.read_text().splitlines() if l.startswith('+'))

    def test_menu_holds_every_row(self):
        self.assertIn('#define BIRDRA_TRANSPORT_COUNT 9', self.text)
        self.assertIn('BIRDRA_TRANSPORT_TARGETS[BIRDRA_TRANSPORT_COUNT]', self.text)
        self.assertIn('allocateItemMenuBox(&ITEM_MENU_LEFT, BIRDRA_TRANSPORT_COUNT * 2,', self.text)
        self.assertIn('for (i = 0; i < BIRDRA_TRANSPORT_COUNT; i++)', self.text)

    def test_return_trip_neighbour_leads_into_each_target(self):
        found = {int(m, 16): (int(s, 16), int(e)) for m, s, e in re.findall(
            r'if \(mapId == (0x[0-9a-f]+)\) \{\s*PREVIOUS_SCREEN = (0x[0-9a-f]+);\s*PREVIOUS_EXIT = (\d+);', self.text)}
        from world_audit import World
        _, horizon = World().graphs()
        for screen, _, _, _, back, exit_ in NEW:
            self.assertEqual(found.get(screen), (back, exit_), screen)
            # the neighbour's exit is a real way in, so the way back is by land
            self.assertTrue(any(e.source == back and e.slot == exit_ and e.target == screen and e.kind == 'map'
                                for e in horizon), (back, exit_, screen))

    def test_mt_panorama_row_label(self):
        self.assertIn('BIRDRA_TRANSPORT_TARGETS[raw].mapId == 0x15', self.text)
        for lang in ('ours', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id', 'zh-hant'):
            names = json.loads((ROOT / 'text' / lang / 'names.json').read_text())
            self.assertTrue(names.get('main.STR_BIRDRA_MT_PANORAMA'), lang)


class Landings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ROOT / 'extracted/MAP').is_dir():
            raise unittest.SkipTest('no USA extraction')
        cls.radii = species_radii()

    def built(self, name):
        path = next((ROOT / 'extracted/MAP').glob(f'*/{name}.MAP'))
        return dwmap.MapFile(content.build_map(name, path.read_bytes()))

    def test_exit_9_is_a_free_reachable_landing(self):
        for screen, name, _, (x, z), _, _ in NEW:
            with self.subTest(name):
                m = self.built(name)
                w = m.warps[9]
                self.assertEqual((w['x'], w['y'], w['z'], w['targetMap'], w['targetExit']), (x, 0, z, -1, -1))
                tx, tz = reach.col(x), reach.row(z)
                self.assertFalse(reach.blocked(m, tx, tz))
                # no exit tile (110 + exit) next to it: the player would leave at once
                near = {m.collision[(tz + dz) * 100 + tx + dx] for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
                self.assertFalse(near & set(range(110, 120)), near)
                bodies = [(e['posX'], e['posZ'], self.radii[e['type']]) for e in m.digimon
                          if e['type'] in self.radii and e['currentHP'] != 0]
                errors, _ = check_start(m, x, z, bodies, name)
                self.assertEqual(errors, [])
                # walkable from the screen's own entrances: it is the same ground, not a closed pocket
                seen = reach.reach(m)
                self.assertIn((round(x / 10) * 10, round(z / 10) * 10), seen)

    def test_spore_area_retouch_keeps_the_landing(self):
        src = (ROOT / 'story/mods/what-the-island-forgot/maps/spore-area-link.py').read_text()
        self.assertIn("content.apply_map_warps(m, (content.load_maps().get(name) or {}).get('warps', []), name)", src)
        recipe = json.loads((ROOT / 'tools/derive/recipes/everything.json').read_text())
        text = json.dumps(recipe)
        self.assertIn('content/maps/MIHA03.json', text)


if __name__ == '__main__':
    unittest.main()
