"""DemiDevimon's wing pieces stay joined at their seams in every clip of the built model (demidevimon_wings.py), and its
own flight, praise and sleep (demidevimon_flight.py) flap the right way, start where the idle starts and land."""
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools'), str(ROOT / 'tools' / 'models')]
import animsheet  # noqa: E402
from tools.models.field_animations import demidevimon_wings as W  # noqa: E402


def built():
    """The newest build folder with DemiDevimon's final model (or WINGS_BUILD)."""
    if os.environ.get('WINGS_BUILD'):
        return Path(os.environ['WINGS_BUILD'])
    found = sorted(ROOT.glob('build/*/imported-species-models/236-mesh-cleanup.MMD'), key=lambda p: p.stat().st_mtime)
    return found[-1].parents[1] if found else None


class DemiDevimonWings(unittest.TestCase):
    def test_seams_closed_in_every_clip(self):
        folder = built()
        if folder is None or not (folder / 'species').is_dir():
            self.skipTest('needs a build with DemiDevimon (236)')
        import preview
        _, model, sk, _ = preview.Build(str(folder), 'extracted').load(236)
        joints = W.seams(model, sk)
        import json
        recipe = json.loads((ROOT / 'content/models/imports/native-bindings.json').read_text())['236']
        # the source game's battle clips (and the victory keyed from them) open their seams up to 6 units themselves
        source = set(recipe['battle_originals']['slots']) | set(recipe['authored_finishes'])
        for slot, index in enumerate(model.anims.table):
            if index is None:
                continue
            frames = animsheet.slot_frames(model, len(sk), slot)[0]
            self.assertLessEqual(W.worst_opening(sk, frames, joints), 6 if slot in source else W.TOLERANCE, slot)

    def test_own_flight(self):
        folder = built()
        if folder is None or not (folder / 'species').is_dir():
            self.skipTest('needs a build with DemiDevimon (236)')
        import math
        import mmd
        import numpy as np
        import preview
        from tools.models.field_animations import demidevimon_flight as F
        _, model, sk, _ = preview.Build(str(folder), 'extracted').load(236)
        mmd.exe().add_type(9236, [tuple(b) for b in sk])   # its generated rig, under a type of its own
        model.type = 9236
        tip =max(model.tmd.obj_verts(sk[8][0]), key=lambda v: abs(v[0]))[:3]

        def tip_angles(pose):   # the right wing tip from its shoulder: (elevation, sweep back) in degrees
            Ws = mmd.bone_matrices(model, [list(v) for v in pose])
            at = [sum(Ws[8][r][j] * tip[j] for j in range(3)) + Ws[8][r][3] for r in range(3)]
            d = [at[r] - Ws[6][r][3] for r in range(3)]
            return math.degrees(math.atan2(-d[1], math.hypot(d[0], d[2]))), math.degrees(math.atan2(d[2], d[0]))

        def clip(slot):
            return animsheet.slot_frames(model, len(sk), slot)

        idle = clip(0)[0]
        angles = [tip_angles(p) for p in idle]
        top, bottom = max(angles), min(angles)
        self.assertGreater(top[0] - bottom[0], 35)        # a full stroke, not a shiver
        self.assertLess(bottom[1], top[1] - 30)           # the downstroke sweeps forward (Birdramon's swept back)
        verts = np.array([v[:3] for v in model.tmd.obj_verts(sk[6][0])], float)
        normal = np.linalg.svd(verts - verts.mean(0))[2][2]   # the shoulder sheet's plane
        for slot in (0, 2, 4):                            # it faces forward, not held flat (edge-on in game)
            facing = [abs((n := np.array(mmd.bone_matrices(model, [list(v) for v in p]))[6][:3, :3] @ normal)[2])
                      / np.linalg.norm(n) for p in clip(slot)[0]]
            self.assertGreater(sum(facing) / len(facing), .5, slot)
        for slot in (9, 11):                              # praise and sleep begin on the idle's first pose
            first = clip(slot)[0][0]
            for b in range(1, len(sk)):
                for a, c in zip(first[b][3:], idle[0][b][3:]):
                    self.assertLessEqual(abs(a - c), 2, (slot, b))
        floor = -F.lowest(model, sk, clip(9)[0][-1])
        self.assertTrue(0 <= floor <= 12, floor)          # asleep on the floor
        self.assertGreater(min(-F.lowest(model, sk, p) for p in idle), 50)   # awake, it hovers
        for slot in (2, 3, 4):                            # a flap sound on every walk and run
            self.assertTrue(any(e[1] == 'sound' for e in clip(slot)[2]), slot)

    def test_hold_lays_a_torn_tip_back_on_its_seam(self):
        # two pieces sharing the seam x = 0..10 on y = 0; the child turned away about the z axis tears it open
        import copy
        import mmd
        sk = [[-1, -1], [0, 0], [1, 1]]
        pairs = [([0, 0, 0], [0, 0, 0]), ([10, 0, 0], [10, 0, 0]), ([5, 0, 0], [5, 0, 0])]
        pose = [[4096] * 3 + [0] * 6, [4096] * 3 + [0] * 6, [4096] * 3 + [0, 0, 500, 3, 4, 0]]
        moved = copy.deepcopy(pose)
        W.hold(sk, moved, {(1, 2): pairs}, {})
        Rm = mmd.rot_matrix(*moved[2][3:6])
        for p, q in pairs:
            at = [sum(Rm[i][j] * p[j] for j in range(3)) + moved[2][6 + i] for i in range(3)]
            for a, b in zip(at, q):
                self.assertAlmostEqual(a, b, delta=0.6)


if __name__ == '__main__':
    unittest.main()
