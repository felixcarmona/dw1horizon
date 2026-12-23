"""Screen 21 (MIHA03) sits between the Spore Area (233) and the Plains (19); only exit targets change."""
import importlib.util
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


if __name__ == '__main__':
    unittest.main()
