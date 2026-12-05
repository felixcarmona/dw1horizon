"""Gizamon's sleep and its spin dash (field_animations/gizamon_care.py): asleep, the legs stay on the idle foot spots with
the body above them (no slide of the root, hind knees no wider than the walk's), and the dash of Aqua Jet (slots 0x2E and
0x37 share it) spins the shell once about the vertical and lands as it began, with the head, tail and thighs never
orbiting the shell. Needs the delta model and the DW1 extraction:

    python3 tools/models/edit.py get 239      (writes build/imported-model-edit/edit/239-Gizamon.MMD)"""
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / 'models'))
import animsheet
import mmd

MODEL = Path(os.environ.get('GIZAMON_MODEL', 'build/imported-model-edit/edit/239-Gizamon.MMD'))
RIG = Path(__file__).resolve().parents[1] / 'content/species/239-gizamon.json'
ORBIT = (2, 8, 10, 13)


def wrap(a):
    return (a + 2048) % 4096 - 2048


class GizamonCare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MODEL.exists() or not Path(mmd.EXTRACTED).exists():
            raise unittest.SkipTest('needs the Gizamon delta model and the player DW1 extraction')
        cls.sk = json.loads(RIG.read_text())['model']['skeleton']
        mmd.exe().add_type(239, cls.sk)
        cls.m = mmd.MMD.parse(MODEL.read_bytes(), len(cls.sk))
        cls.m.type = 239

    def frames(self, slot):
        return animsheet.slot_frames(self.m, len(self.sk), slot)[0]

    def test_sleep_does_not_slide_and_keeps_the_feet(self):
        sleep = self.frames(9)
        self.assertEqual({tuple(f[0][6:9]) for f in sleep}, {(0, 0, 0)}, 'the root slides in the sleep')
        feet = [mmd.bone_matrices(self.m, f) for f in sleep]
        rest = mmd.bone_matrices(self.m, sleep[0])
        for mats in feet:
            for b in (11, 14):                       # hind knees stay beside the shell, not thrown out to 130
                self.assertLess(abs(mats[b][0][3]), 105)
            for b in (12, 15):
                for k in (0, 2):
                    self.assertLess(abs(mats[b][k][3] - rest[b][k][3]), 12, f'bone {b} left the idle foot spot')

    def test_spin_dash_turns_the_shell_not_the_parts(self):
        spin = self.frames(55)
        self.assertEqual(self.m.anims.table[46], self.m.anims.table[55])
        ry = [f[1][4] for f in spin]
        total, prev = 0, 0
        for v in ry:
            total += wrap(v - prev)
            prev = v
        self.assertAlmostEqual(abs(total), 4096, delta=60, msg='the shell must turn exactly once')
        self.assertLess(abs(wrap(ry[-1] - ry[0])), 40)
        self.assertGreater(max(abs(wrap(v)) for v in ry), 1500)          # it does turn about the vertical
        for b in ORBIT:
            rx = [wrap(f[b][3] - spin[0][b][3]) for f in spin]
            self.assertLess(max(rx) - min(rx), 800, f'bone {b} still orbits the shell')


if __name__ == '__main__':
    unittest.main()
