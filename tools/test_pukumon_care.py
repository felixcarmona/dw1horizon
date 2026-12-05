"""Pukumon's eating and sleeping clips (species 401): the arm stays out of the belly, the sleep lies on the floor with both
fists down. The model is the current one (`tools/models/edit.py get 401`)."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animsheet
import mmd
import motionstorage
from tools.models.field_animations import pukumon_care as care

NB = 16


class PukumonCare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path('build/imported-model-edit/edit/401-Pukumon.MMD')
        if not path.exists():
            raise unittest.SkipTest('reconstruct with tools/models/edit.py get 401')
        rig = json.loads(Path('content/species/401-pukumon.json').read_text())['model']['skeleton']
        mmd.exe().add_type(401, rig)
        cls.data = path.read_bytes()
        cls.model = mmd.MMD.parse(cls.data, NB)
        cls.model.type = 401

    def frames(self, slot):
        return animsheet.slot_frames(self.model, NB, slot)[0]

    def test_storage_fits(self):
        self.assertTrue(motionstorage.require(self.data, NB))

    def test_only_the_care_clips_have_the_ops(self):
        self.assertEqual(sorted(care.OPS), [care.EAT, care.SLEEP])

    def test_sleep_arms_are_alike(self):
        for pose in self.frames(care.SLEEP):
            for r, l in zip((10, 11, 12), (7, 8, 9)):
                self.assertLessEqual(abs((pose[r][4] + pose[l][4] + 2048) % 4096 - 2048), 120)

    def test_sleep_is_not_under_the_floor(self):
        # the pelvis is lifted by the recipe: its height over the clip stays above the import's 41 units under
        for pose in self.frames(care.SLEEP):
            self.assertGreater(pose[1][7], -200)


if __name__ == '__main__':
    unittest.main()
