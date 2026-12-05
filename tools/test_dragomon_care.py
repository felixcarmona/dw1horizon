"""Dragomon's care, condition, training and technique clips keep the feet on the floor (`edit.py get 291`; skipped when absent)."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motionstorage
from tools.models.field_animations import dragomon_care as care
from tools.models.field_animations import dragomon_gait as gait

PLANTED = care.CONDITION + (0x22, 8, 0x16, 0x0B, 0x0C, 0x36, 0x3A)


class DragomonCare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path('build/imported-model-edit/edit/291-Dragomon.MMD')
        if not path.exists():
            raise unittest.SkipTest('reconstruct with tools/models/edit.py get 291')
        cls.sk = json.loads(Path('content/species/291-dragomon.json').read_text())['model']['skeleton']
        cls.data = path.read_bytes()
        cls.model = gait.parse(cls.data, cls.sk)

    def test_soles_on_the_floor(self):
        import animsheet
        rig = gait.Rig(self.model, self.sk)
        for s in PLANTED:
            frames = animsheet.slot_frames(self.model, care.NB, s)[0]
            for f in frames:
                R, P = care.world(f)
                for shin in (5, 7):
                    h = care.FLOOR - rig.lowest(shin, R[shin], P[shin])
                    self.assertLess(h, 25, (hex(s), shin))
                    self.assertGreater(h, -15, (hex(s), shin))

    def test_battle_run_touches_the_floor(self):
        import animsheet
        rig = gait.Rig(self.model, self.sk)
        for s in (0x1B, 0x24):
            low = care.lowest_above(rig, [list(map(list, f)) for f in animsheet.slot_frames(self.model, care.NB, s)[0]])
            self.assertLess(min(low), 3, hex(s))

    def test_buffer(self):
        self.assertLess(motionstorage.audit(self.data, care.NB)['resident_bytes'], 100352)


if __name__ == '__main__':
    unittest.main()
