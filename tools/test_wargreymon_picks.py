"""WarGreymon's and ChaosGreymon's clips retargeted at build time (tools/models/field_animations/wargreymon_picks.py):
its parameters, and the clips of a finished build (build/everything; WARGREYMON_BUILD names another one, skipped without
it)."""
import glob
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animsheet
import mmd
from tools.models.field_animations import wargreymon_picks as picks

ROOT = Path(__file__).resolve().parents[1]
BUILD = Path(os.environ.get('WARGREYMON_BUILD', ROOT / 'build/everything'))


class Recipe(unittest.TestCase):
    def test_holds_only_parameters(self):
        """No list per tick and per bone: no pose or correction tables."""
        def check(value, where):
            if isinstance(value, dict):
                for key, item in value.items():
                    check(item, f'{where}.{key}')
            elif isinstance(value, list):
                self.assertFalse(any(isinstance(x, list) for x in value), where)
                for i, item in enumerate(value):
                    check(item, f'{where}[{i}]')
        check(picks.recipe(), 'recipe')

    def test_both_species_take_the_clips(self):
        rows = json.loads((ROOT / 'content/models/imports/sizes.json').read_text())
        for sid in ('373', '478'):
            self.assertEqual(rows[sid]['clips'], 'tools.models.field_animations.wargreymon_picks')


@unittest.skipUnless(glob.glob(str(BUILD / 'species/373-*.json')), 'no finished build')
class Finished(unittest.TestCase):
    def rig(self, sid):
        record = json.loads(Path(glob.glob(str(BUILD / f'species/{sid}-*.json'))[0]).read_text())
        path = Path(record['model']['file'])
        path = path if path.is_absolute() else ROOT / path
        return picks.Rig(path.read_bytes(), record['model']['skeleton'], sid)

    def lowest(self, rig, slot):
        """How far below the floor (y down) the lowest vertex gets over a clip."""
        low = 0
        for frame in animsheet.slot_frames(rig.model, rig.nb, slot)[0]:
            matrices = mmd.bone_matrices(rig.model, [[4096] * 3 + [0] * 6] + frame[1:])
            for bone, (obj, _) in enumerate(rig.skeleton):
                if obj >= 0 and bone:
                    m = matrices[bone]
                    low = max(low, max(sum(m[1][j] * v[j] for j in range(3)) + m[1][3] for v in rig.verts(bone)))
        return low

    def test_clips(self):
        for sid in (373, 478):
            with self.subTest(species=sid):
                rig = self.rig(sid)
                for slot, ticks in ((4, 16), (35, 20), (1, 20)):
                    self.assertEqual(len(rig.clip(slot)) - 1, ticks, slot)
                    # The run's claws dip below the floor line while the foot swings toe-down, as Agumon's, Greymon's and
                    # MetalGreymon's do (the approved clip reaches 39).
                    self.assertLess(self.lowest(rig, slot), 45 if slot == 4 else 8, slot)


if __name__ == '__main__':
    unittest.main()
