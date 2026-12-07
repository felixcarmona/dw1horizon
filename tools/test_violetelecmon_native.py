"""VioletElecmon (256) is native Elecmon's mesh and texture, recoloured; its programs are Elecmon's own."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animsheet
import mmd
import motiondiscidentity
from tools.models import violetelecmon

ELEC = Path('extracted/CHDAT/MMD0/ELEC.MMD')


@unittest.skipUnless(ELEC.exists() and Path('extracted/CHDAT/MMD4/EELE.MMD').exists(), 'needs the player extraction')
class VioletElecmonNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.texture = violetelecmon.build('extracted')
        cls.model = mmd.MMD.parse(cls.data, 25)
        cls.native = mmd.MMD.load(str(ELEC), 18)
        cls.record = json.loads(Path('content/species/256-violetelecmon.json').read_text())

    def test_wild_elecmon_is_the_same_mesh_and_texture(self):
        wild = mmd.MMD.load('extracted/CHDAT/MMD4/EELE.MMD', 18)
        self.assertEqual(wild.tmd.build(), self.native.tmd.build())
        self.assertEqual(mmd.load_tim('extracted/CHDAT/ALLTIM.TIM', 140).to_bytes(),
                         mmd.load_tim('extracted/CHDAT/ALLTIM.TIM', 18).to_bytes())

    def test_record_skeleton_is_elecmons(self):
        self.assertEqual(self.record['model']['skeleton'], [list(b) for b in mmd.exe().skeleton[18]])
        self.assertLess(self.record['condition_bubble'][3], 25)

    def test_mesh_is_elecmons_but_six_head_faces(self):
        changed = []
        for o, (a, b) in enumerate(zip(self.native.tmd.objects, self.model.tmd.objects)):
            self.assertEqual(len(a.prims), len(b.prims))
            for i, (p, q) in enumerate(zip(a.prims, b.prims)):
                if p.decode() != q.decode():
                    changed.append((o, i))
                    self.assertEqual(p.decode()['uv'], q.decode()['uv'])
                    self.assertEqual(p.decode()['verts'], q.decode()['verts'])
        self.assertEqual(changed, [(1, i) for i in (14, 31, 38, 46, 59, 68)])
        self.assertEqual([self.model.tmd.obj_verts(o) for o in range(22)], [self.native.tmd.obj_verts(o) for o in range(22)])

    def test_field_and_care_programs_are_elecmons_unchanged(self):
        for slot in range(46):
            if self.native.anims.table[slot] is None:
                self.assertIsNone(self.model.anims.table[slot])
                continue
            with self.subTest(slot=slot):
                self.assertEqual(motiondiscidentity.program(self.model.anims.anims[self.model.anims.table[slot]]),
                                 motiondiscidentity.program(self.native.anims.anims[self.native.anims.table[slot]]))
        for slot in range(5):
            self.assertEqual(animsheet.slot_frames(self.model, 25, slot), animsheet.slot_frames(self.native, 25, slot))

    def test_techniques_play_elecmons_clips(self):
        wanted = {**dict(enumerate(violetelecmon.TECHNIQUE_SLOTS, 46)), **violetelecmon.EXTRA_SLOTS}
        for destination, source in wanted.items():
            with self.subTest(slot=destination):
                self.assertEqual(motiondiscidentity.program(self.model.anims.anims[self.model.anims.table[destination]]),
                                 motiondiscidentity.program(self.native.anims.anims[self.native.anims.table[source]]))

    def test_recolour_touches_only_the_lightnings_and_blue_claws(self):
        native = mmd.load_tim('extracted/CHDAT/ALLTIM.TIM', 18)
        actual = mmd.Tim4(self.texture)
        painted = {v * native.w + u: index for index, rows in violetelecmon.LIGHTNINGS.items()
                   for v, columns in rows.items() for u in columns}
        for at, (before, after) in enumerate(zip(native.idx, actual.idx)):
            self.assertEqual(after, painted.get(at, before))
        for i in range(1, 6):
            r, _, blue = mmd.c15_to_rgba(actual.pal[1][i])[:3]
            self.assertGreater(blue, r)                                     # blue claws
        self.assertEqual(actual.pal[3][6:9], native.pal[3][6:9])           # tongue
        for row in (0, 2, 4):
            self.assertNotEqual(actual.pal[row], native.pal[row])
        for row in (5, 6, 7, 8, 9, 10, 11, 12):
            self.assertEqual(actual.pal[row], native.pal[row])

    def test_pinned(self):
        self.assertEqual(hashlib.sha256(self.texture).hexdigest(), PIN_TEXTURE)


PIN_TEXTURE = '24f7f7eeb1b38777c90b103729e69e2c24bfa92ef95f8930a6b00d8da0991fba'

if __name__ == '__main__':
    unittest.main()
