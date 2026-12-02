"""Check Armageddemon's care clips and condition idles on the real import: planted, above the floor, alive, joined to the
idle and cheap.

The model is read from build/imported-model-edit/edit (`tools/models/edit.py get 407`). Before the change it is
`armageddemon_care.SOURCE`: the generator is run on it and its bytes are checked; afterwards it is the result itself and
the checks that need the old clips are skipped."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animsheet  # noqa: E402
import mmd  # noqa: E402
import motionstorage  # noqa: E402
from motiondiscidentity import changed_programs  # noqa: E402
from tools.models.field_animations import armageddemon_care as gen  # noqa: E402
from tools.models.field_animations import armageddemon_gait as gait  # noqa: E402

EXPECTED = '6afb03061c11072cfceeb1c2051fc5e0cfd1dffd8e250ac92bb3d6be8da93aa6'
NB = gen.NB
TICKS = {5: 57, 7: 47, 10: 51, 12: 41, 13: 55}
LOOPS = {14: 72, 15: 72, 16: 72, 17: 72, 19: 72}
ALL = {**TICKS, **LOOPS}


class ArmageddemonCare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path('build/imported-model-edit/edit/407-Armageddemon.MMD')
        if not path.exists():
            raise unittest.SkipTest('reconstruct with tools/models/edit.py get 407')
        cls.rig = json.loads(Path('content/species/407-armageddemon.json').read_text())['model']['skeleton']
        mmd.exe().add_type(407, cls.rig)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        cls.old = None
        if digest == gen.SOURCE:
            cls.old = mmd.MMD.parse(data, NB)
            cls.old.type = 407
            data, cls.report = gen.build(data, cls.rig)
        elif digest != EXPECTED:
            raise unittest.SkipTest('the model is neither the import before nor after this change')
        cls.data = data
        cls.model = mmd.MMD.parse(data, NB)
        cls.model.type = 407
        cls.idle = animsheet.slot_frames(cls.model, NB, 0)[0]
        cls.o = gait.Spider(cls.model, cls.rig, cls.idle[0])
        cls.floor = max(gen.lowest_all(cls.o, f) for f in cls.idle)

    def frames(self, slot):
        return animsheet.slot_frames(self.model, NB, slot)

    def points(self, pose):
        p = copy.deepcopy(pose)
        p[0] = [4096] * 3 + [0] * 6
        return self.o.body.points(self.o.body.world(p)[1], [b for b, (obj, _) in enumerate(self.rig) if obj >= 0])

    def test_the_bytes_are_the_recorded_result(self):
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), EXPECTED)

    def test_only_the_authored_slots_change(self):
        if self.old is None:
            self.skipTest('needs the model before the change')
        self.assertEqual(self.model.tmd.build(), self.old.tmd.build())
        self.assertEqual(set(changed_programs(self.old, self.model)), set(gen.SLOTS))

    def test_lengths_cues_and_one_shot(self):
        for slot, n in TICKS.items():
            frames, loop, events = self.frames(slot)
            self.assertEqual(len(frames) - 1, n, slot)
            self.assertIsNone(loop, slot)
            self.assertTrue(any(kind == 'sound' for _, kind, _ in events), slot)
            for f in frames:
                self.assertEqual(list(f[0][6:9]), [0, 0, 0], f'slot {slot}: no root travel')
        for slot, n in LOOPS.items():
            frames, loop, events = self.frames(slot)
            self.assertEqual((len(frames) - 1, loop), (n, 0), slot)
            for f in frames:
                self.assertEqual(list(f[0][6:9]), [0, 0, 0], f'slot {slot}: no root travel')

    def test_nothing_goes_under_the_floor(self):
        for slot in ALL:
            worst = max(gen.lowest_all(self.o, f) for f in self.frames(slot)[0]) - self.floor
            self.assertLessEqual(worst, 2., slot)

    def test_at_most_two_feet_in_the_air(self):
        lifted = {}
        for slot in ALL:
            most = max(sum(1 for leg in gait.LEGS if self.o.lowest(f, leg) < -gen.LIFTED) for f in self.frames(slot)[0])
            self.assertLessEqual(most, gen.MAX_LIFTED, slot)
            lifted[slot] = most
        self.assertGreaterEqual(max(lifted.values()), 1)          # the gestures do step

    def test_planted_soles_do_not_slide(self):
        for slot in ALL:
            frames = self.frames(slot)[0]
            for leg in gait.LEGS:
                tips = [self.o.tip_world(f, leg) for f in frames if self.o.lowest(f, leg) > -1.]
                if len(tips) > 1:
                    spread = np.ptp(np.array(tips)[:, [0, 2]], axis=0).max()
                    self.assertLess(spread, 12., (slot, leg))

    def test_each_clip_starts_and_ends_on_the_idle_without_a_pop(self):
        start = self.points(self.idle[0])
        for slot in TICKS:
            frames = self.frames(slot)[0]
            pts = [self.points(f) for f in frames]
            self.assertLess(np.linalg.norm(pts[0] - start, axis=1).max(), 3., slot)
            self.assertLess(np.linalg.norm(pts[-1] - start, axis=1).max(), 3., slot)
            steps = [np.linalg.norm(b - a, axis=1).max() for a, b in zip(pts, pts[1:])]
            self.assertLess(max(steps[0], steps[-1]), 20., slot)
            self.assertLess(max(steps), 120., slot)

    def test_the_condition_idles_close_and_stand_apart(self):
        start = self.points(self.idle[0])
        for slot in LOOPS:
            pts = [self.points(f) for f in self.frames(slot)[0]]
            self.assertLess(np.linalg.norm(pts[-1] - pts[0], axis=1).max(), 3., slot)
            steps = [np.linalg.norm(b - a, axis=1).max() for a, b in zip(pts, pts[1:])]
            self.assertLess(max(steps), 60., slot)          # the sleepy head catching itself is the quickest
            self.assertGreater(np.mean([np.linalg.norm(p - start, axis=1).mean() for p in pts]), 15., slot)

    def test_the_clips_move_and_differ(self):
        mids = {}
        for slot in TICKS:
            pts = [self.points(f) for f in self.frames(slot)[0]]
            travel = max(np.linalg.norm(p - pts[0], axis=1).max() for p in pts)
            self.assertGreater(travel, 150., slot)
            mids[slot] = pts[len(pts) // 2]
        slots = list(TICKS)
        for i, a in enumerate(slots):
            for b in slots[i + 1:]:
                self.assertGreater(np.linalg.norm(mids[a] - mids[b], axis=1).mean(), 15., (a, b))

    def test_the_field_clips_stay(self):
        if self.old is None:
            self.skipTest('needs the model before the change')
        for slot in (0, 1, 2, 3, 4, 11, 18):
            self.assertEqual(animsheet.slot_frames(self.old, NB, slot)[0], self.frames(slot)[0], slot)

    def test_animation_storage(self):
        self.assertTrue(motionstorage.require(self.data, NB)['fits'])


if __name__ == '__main__':
    unittest.main()
