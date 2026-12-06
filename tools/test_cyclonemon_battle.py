"""Cyclonemon's battle walk and run (slots 0x23, 0x24) are the field walk and run, planted on the feet
(field_animations/cyclonemon_battle.py). The imported clips dived nose-down with the pelvis about 87 degrees off the
idle and the feet off the floor, so a grounded Digimon seemed to fly in a fight. Needs the model:

    python3 tools/models/edit.py get 281      (writes build/imported-model-edit/edit/281-Cyclonemon.MMD)"""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mmd
from tools.models.field_animations import cyclonemon_battle as battle

MODEL = Path(os.environ.get('CYCLONEMON_MODEL', 'build/imported-model-edit/edit/281-Cyclonemon.MMD'))
RIG = Path(__file__).resolve().parents[1] / 'content/species/281-cyclonemon.json'
BEFORE = 'fae1c00d67ec086701bde8206a9bf431251fe78de480ed449552bacdb5ea4007'
AFTER = '2d9d47b15b4ad68e18806e0ab1245a6514baa3610f7020e4b87a90559a1f2f08'


class CyclonemonBattle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import numpy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('needs numpy')
        if not MODEL.exists() or not Path(mmd.EXTRACTED).exists():
            raise unittest.SkipTest('reconstruct with tools/models/edit.py get 281')
        cls.skeleton = json.loads(RIG.read_text())['model']['skeleton']
        data = MODEL.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest == BEFORE:
            data, _ = battle.build(data, cls.skeleton)
        elif digest != AFTER:
            raise unittest.SkipTest('the model is neither the one before nor the one after this change')
        cls.data = data
        mmd.exe().skeleton[281] = cls.skeleton
        mmd.exe().bone_count[281] = len(cls.skeleton)
        cls.model = mmd.MMD.parse(data, len(cls.skeleton))
        cls.model.type = 281

    def test_battle_movements_play_the_field_programs(self):
        table = self.model.anims.table
        self.assertEqual(table[35], table[2])
        self.assertEqual(table[36], table[4])

    def test_result_is_the_shipped_model(self):
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), AFTER)

    def test_battle_walk_is_upright_and_grounded(self):
        from tools.models import battle_qa as q
        rig = q.Rig.from_mmd(self.data, self.skeleton, 281)
        ref = q.reference(rig)
        for slot in (35, 36):
            m = q.measure(q.Clip(rig, *rig.frames(slot)), ref)
            self.assertLess(m['body_off'], 45, (slot, m['body_off']))      # was 87 degrees
            self.assertLess(m['sink'], 0.05, slot)
            self.assertGreater(m['lift_min'], -0.05, slot)


if __name__ == '__main__':
    unittest.main()
