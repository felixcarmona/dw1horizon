"""Gesomon's care clips (species 240): both arms alike, a sleep on the floor, a closed victory, a punch that retracts.

The model is the current one (`tools/models/edit.py get 240`)."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animsheet
import mmd
import motionstorage
from tools.models.field_animations import gesomon_care as care, gesomon_rest as rest

NB = 29


def delta(a, b):
    return abs((a - b + 2048) % 4096 - 2048)


class GesomonCare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path('build/imported-model-edit/edit/240-Gesomon.MMD')
        if not path.exists():
            raise unittest.SkipTest('reconstruct with tools/models/edit.py get 240')
        cls.rig = json.loads(Path('content/species/240-gesomon.json').read_text())['model']['skeleton']
        mmd.exe().add_type(240, cls.rig)
        cls.data = path.read_bytes()
        cls.model = mmd.MMD.parse(cls.data, NB)
        cls.model.type = 240
        cls.body = rest.Body(cls.model, cls.rig)

    def frames(self, slot):
        return animsheet.slot_frames(self.model, NB, slot)[0]

    def test_storage_fits(self):
        self.assertLessEqual(motionstorage.require(self.data, NB)['resident_bytes'], 100352)

    def test_hanging_clips_have_both_arms_alike(self):
        for slot in (9, 10, 12):
            for pose in self.frames(slot):
                for r, l in zip(care.RIGHT, care.LEFT):
                    self.assertLessEqual(delta(pose[r][3], pose[l][3]), 100)
                    self.assertLessEqual(delta(pose[r][4], -pose[l][4]), 100)
                    self.assertLessEqual(delta(pose[r][5], -pose[l][5]), 100)

    def test_eat_and_praise_are_mirrored(self):
        for slot in (8, 11):
            for pose in self.frames(slot):
                for r, l in zip(care.RIGHT, care.LEFT):
                    self.assertLessEqual(delta(pose[r][4], -pose[l][4]), 100)
                    self.assertLessEqual(delta(pose[r][5], -pose[l][5]), 100)

    def test_sleep_lies_on_the_floor(self):
        low = [self.body.low(self.body.world(p), rest.TENTACLES) for p in self.frames(care.SLEEP)]
        self.assertLessEqual(max(low), 5)
        self.assertGreaterEqual(min(low), -3)

    def test_victory_closes_its_loop(self):
        f = self.frames(care.VICTORY)
        for bone in range(NB):
            for c in (3, 4, 5):
                self.assertLessEqual(delta(f[0][bone][c], f[-1][bone][c]), 100)

    def test_punch_arms_come_back(self):
        f = self.frames(care.PUNCH)
        idle = self.frames(0)[0]
        for bone in care.RIGHT + care.LEFT:
            self.assertLessEqual(delta(f[-1][bone][3], idle[bone][3]), 400)

    def test_unhappy_idle_is_the_tired_one(self):
        self.assertEqual(self.model.anims.table[19], self.model.anims.table[18])


if __name__ == '__main__':
    unittest.main()
