"""Screen 21 (MIHA03) sits between the Spore Area (233) and the Plains (19); only exit targets change."""
import importlib.util
import json
import re
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'story/mods/what-the-island-forgot/maps')]
import dwmap

spec = importlib.util.spec_from_file_location('spore_area_link', ROOT / 'story/mods/what-the-island-forgot/maps/spore-area-link.py')
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)

FILES = {'MIHA05': 'MAP16', 'MIHA03': 'MAP2', 'MIHA01': 'MAP2'}


def load(name):
    path = ROOT / 'extracted/MAP' / FILES[name] / (name + '.MAP')
    if not path.is_file():
        raise unittest.SkipTest('requires the original disc extraction')
    data = path.read_bytes()
    return dwmap.MapFile(data), dwmap.MapFile(recipe.repair(name, data))


class SporeAreaLink(unittest.TestCase):
    def test_only_the_targets_change_and_they_pair_up(self):
        t = {}
        for name, links in recipe.LINKS.items():
            old, new = load(name)
            for slot, was, now in links:
                self.assertEqual((old.warps[slot]['targetMap'], old.warps[slot]['targetExit']), was)
                self.assertEqual((new.warps[slot]['targetMap'], new.warps[slot]['targetExit']), now)
                t[name, slot] = now
                new.warps[slot]['targetMap'], new.warps[slot]['targetExit'] = was
            if name == 'MIHA03':
                # Birdramon's landing (content/maps/MIHA03.json "warps"): exit 9, unused on the disc, gets a position
                self.assertEqual(old.warps[9], {'x': 0, 'y': 0, 'z': 0, 'rotation': 0, 'targetMap': -1, 'targetExit': -1})
                self.assertEqual(new.warps[9], {'x': 123, 'y': 0, 'z': 680, 'rotation': 0, 'targetMap': -1, 'targetExit': -1})
                new.warps[9] = dict(old.warps[9])
            self.assertEqual(new.build(), old.build())
        # 233.2 <-> 21.0 and 19.2 -> 21.2 -> 19.2: every new edge arrives at a warp that is used and leads on.
        self.assertEqual(t['MIHA05', 2], (21, 0))
        self.assertEqual(t['MIHA03', 0], (233, 2))
        self.assertEqual(t['MIHA01', 2], (21, 2))
        m21, _ = load('MIHA03')
        self.assertEqual((m21.warps[2]['targetMap'], m21.warps[2]['targetExit']), (19, 2))
        self.assertEqual((m21.warps[1]['targetMap'], m21.warps[1]['targetExit']), (19, 1))

    def test_walk_through_21_both_ways(self):
        _, m = load('MIHA03')
        self.assertTrue(recipe.joins(m, 0, 2))
        self.assertTrue(recipe.joins(m, 2, 0))


class VariantHoldsNothing(unittest.TestCase):
    """Screen 21 is on the main route now: its Centarumon, Unimon recruit, Vademon circles and chests are gone, 234's stay."""
    ZONE = ROOT / 'story/base/zones/mt-panorama-spore-area'

    def script(self, folder):
        return (self.ZONE / folder / 'script.py').read_text()

    def test_no_placed_digimon(self):
        self.assertEqual(json.loads((ROOT / 'content/maps/MIHA03.json').read_text())['digimon'], [])

    def test_script_of_21_has_no_recruit_circles_or_chests(self):
        s = self.script('s022-21')
        for gone in ('spawn_chest', 'recruit(', 'send_to_city', 'Species.Unimon', 'Species.Vademon', 'area.npc', 'on_talk',
                     'mystery_circles', 'vademon_encounter_ready', '696', '697', '698', 'text.s022.sec5'):
            self.assertNotIn(gone, s)
        self.assertIn('spawn_item(', s)                     # the ground mushrooms stay
        self.assertIn('sections(254, 61)', s)

    def test_the_other_maps_keep_what_21_lost(self):
        s234, s233 = self.script('s190-234'), self.script('s189-233')
        self.assertEqual(len(re.findall(r'spawn_chest\(', s234)), 3)
        for flag in (696, 697, 698):
            self.assertIn(f'trigger({flag})', s234)
        self.assertIn('recruit(Species.Vademon)', s234)
        self.assertIn('mystery_circles_first_seen.set()', s234)
        self.assertIn('send_to_city(line=t5.u15, species=Species.Unimon', s233)
        self.assertIn('area.npc(Species.Unimon153, slot=0)', s233)

    def test_the_three_doors_stay(self):
        for name, slot, target in (('MIHA03', 0, (233, 2)), ('MIHA03', 1, (19, 1)), ('MIHA03', 2, (19, 2))):
            m, new = load(name)
            self.assertEqual((new.warps[slot]['targetMap'], new.warps[slot]['targetExit']), target)

    def test_the_variant_has_day_evening_and_night_palettes(self):
        # the disc's MIHA03.TFS has one palette and the engine reads three (flags 0x82): from 16:00 to 06:00 the background was noise
        base = ROOT / 'extracted/MAP'
        paths = [base / 'MAP2/MIHA03.TFS', base / 'MAP16/MIHA05.TFS', base / 'MAP16/MIHA05.MAP']
        if not all(p.is_file() for p in paths):
            raise unittest.SkipTest('requires the original disc extraction')
        old = dwmap.TfsFile(paths[0].read_bytes())
        self.assertEqual(len(old.cluts), 1)
        new = dwmap.TfsFile(recipe.night_palettes(*(p.read_bytes() for p in paths)))
        self.assertEqual(len(new.cluts), 3)
        self.assertEqual(new.cluts[0], old.cluts[0])
        self.assertEqual([px for _, px in new.tiles], [px for _, px in old.tiles])
        self.assertTrue(sum(new.palette_rgb(2)[i][0] for i in range(1, 256)) < sum(new.palette_rgb(0)[i][0] for i in range(1, 256)))


if __name__ == '__main__':
    unittest.main()
