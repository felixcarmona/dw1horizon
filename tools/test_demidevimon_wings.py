"""DemiDevimon's wing pieces stay joined at their seams in every clip of the built model (demidevimon_wings.py)."""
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
