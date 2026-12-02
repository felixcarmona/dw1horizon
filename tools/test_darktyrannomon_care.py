"""Check DarkTyrannomon's planted care clips, weary idle and fire techniques on the real import.

The model is read from build/imported-model-edit/edit (`tools/models/edit.py get 265`), or from the file named by
DARKTYRANNOMON_MODEL. Before the change it is `darktyrannomon_care.SOURCE`: the generator is run on it and its bytes
are checked; afterwards it is the result itself and the checks that need the old clips are skipped.
"""
import hashlib
import json
import os
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None

import animsheet
import mmd
from tools.models.field_animations import darktyrannomon_care as care

EXPECTED = '26737024c656eccf611fff635212a9362a7f0aa7e6c4747fb2c8f8490c32bcb2'
FEET = (6, 7, 8, 9, 10, 11)
TECHNIQUES = range(0x2E, 0x3E)


class DarkTyrannomonCare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if np is None:
            raise unittest.SkipTest('needs numpy')
        path = Path(os.environ.get('DARKTYRANNOMON_MODEL', 'build/imported-model-edit/edit/265-DarkTyrannomon.MMD'))
        if not path.exists():
            raise unittest.SkipTest('reconstruct with tools/models/edit.py get 265')
        cls.rig = json.loads(Path('content/species/265-darktyrannomon.json').read_text())['model']['skeleton']
        mmd.exe().skeleton[265] = cls.rig
        mmd.exe().bone_count[265] = len(cls.rig)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        cls.old = None
        if digest == care.SOURCE:
            cls.old = mmd.MMD.parse(data, care.NB)
            data, cls.report = care.build(data, cls.rig)
        elif digest != EXPECTED:
            raise unittest.SkipTest('the model is neither the one before nor the one after this change')
        cls.data = data
        cls.new = mmd.MMD.parse(data, care.NB)
        from tools.models import battle_qa
        cls.qa = battle_qa
        cls.qa_rig = battle_qa.Rig.from_mmd(data, cls.rig, sid='265')

    def frames(self, slot, model=None):
        return animsheet.slot_frames(model or self.new, care.NB, slot)[0]

    def lowest(self, slot, bones=None):
        """Per tick, the lowest point (y down: the largest y) of the given bones' meshes, root travel kept."""
        rig = self.qa_rig
        fr, loop = rig.frames(slot)
        fr = fr.copy()
        fr[:, 0, 6] = 0
        fr[:, 0, 8] = 0
        clip = self.qa.Clip(rig, fr, loop)
        L = np.zeros((clip.n, rig.nb, 4, 4))
        L[..., :3, :3] = clip.local_rot * (fr[:, :, None, 0:3] / 4096.0)
        L[..., :3, 3], L[..., 3, 3] = fr[..., 6:9], 1
        W = clip._chain(L)
        per = [(np.einsum('fij,nj->fni', W[:, b, :3, :3], v)[..., 1] + W[:, b, None, 1, 3]).max(1)
               for b, v in rig.local.items() if bones is None or b in bones]
        return np.max(np.stack(per), 0)

    def test_reviewed_output_is_exact(self):
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), EXPECTED)

    def test_storage_fits(self):
        from motionstorage import audit
        self.assertTrue(audit(self.data, care.NB)['fits'])

    def test_only_the_listed_slots_change(self):
        if self.old is None:
            self.skipTest('needs the model before this change')
        self.assertEqual(self.old.tmd.build(), self.new.tmd.build())
        listed = care.CONDITION + care.PLANTED + (care.ASLEEP,) + care.BREATH + care.RAISE
        for slot, index in enumerate(self.old.anims.table):
            if index is not None and slot not in listed:
                self.assertEqual(self.frames(slot), self.frames(slot, self.old), hex(slot))

    def test_care_clips_stand_on_the_floor(self):
        # the import's clips lifted the feet up to 218 units while the claws held the body up
        floor = self.lowest(0).mean()
        for slot in care.CONDITION + care.PLANTED + (care.ASLEEP,):
            feet = self.lowest(slot, FEET)
            self.assertLess(abs(feet - floor).max(), 3, hex(slot))
            self.assertLess(abs(self.lowest(slot) - floor).max(), 3, hex(slot))

    def test_fire_techniques_stay_on_the_ground(self):
        # they played the donor's flying dive: the feet rose 253 units and the body tipped head first
        roar, rise = self.frames(care.ROAR), self.frames(care.RISE)
        for slot in care.BREATH:
            self.assertEqual(self.frames(slot), roar, hex(slot))
        for slot in care.RAISE:
            self.assertEqual(self.frames(slot), rise, hex(slot))
        floor = self.lowest(0).mean()
        for slot in TECHNIQUES:
            if slot < len(self.new.anims.table) and self.new.anims.table[slot] is not None:
                self.assertLess((floor - self.lowest(slot, FEET)).max(), 100, hex(slot))


if __name__ == '__main__':
    unittest.main()
