"""Lillymon's idle, walk and run are three different, seamless flights that keep the field speed.

Needs the reviewed imported model (tools/models/edit.py get 209 writes it to build/imported-model-edit/edit)."""
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animsheet
import mmd
import species
from tools.models.field_animations import celebrations, lillymon_flight as flight

SOURCE = Path(os.environ.get('LILLYMON_MODEL', 'build/imported-model-edit/edit/209-Lillymon.MMD'))


class LillymonFlight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SOURCE.exists() or not Path(mmd.EXTRACTED).exists():
            raise unittest.SkipTest('needs the imported Lillymon model and the player DW1 extraction')
        cls.record = json.loads(next(Path('content/species').glob('209-*.json')).read_text())
        cls.skeleton = cls.record['model']['skeleton']
        data = SOURCE.read_bytes()
        cls.before, _ = celebrations.build(data, cls.skeleton)
        cls.after, cls.proof = flight.build(data, cls.skeleton)

    def clips(self, data):
        mmd.exe().add_type(209, self.skeleton)
        model = mmd.MMD.parse(data, 23)
        model.type = 209
        return {s: animsheet.slot_frames(model, 23, s) for s in flight.CHANGED}, model

    def test_only_the_field_slots_change_and_the_speed_stays(self):
        before, old = self.clips(self.before)
        after, new = self.clips(self.after)
        for slot in (2, 3, 4):
            self.assertEqual(len(after[slot][0]), len(before[slot][0]))
            self.assertEqual(after[slot][0][-1][0][8], before[slot][0][-1][0][8])
            self.assertEqual([e[0] for e in after[slot][2]], [e[0] for e in before[slot][2]])
        self.assertEqual(new.tmd.build(), old.tmd.build())

    def test_the_battle_movement_is_the_walk_and_the_run_at_native_speed(self):
        after, _ = self.clips(self.after)
        for slot, field, floor in ((35, 2, 15), (36, 4, 35)):
            self.assertEqual(len(after[slot][0]), len(after[field][0]), slot)
            self.assertEqual([f[1:] for f in after[slot][0]], [f[1:] for f in after[field][0]], slot)
            frames = after[slot][0]
            speed = abs(frames[-1][0][8] - frames[0][0][8]) / (len(frames) - 1)
            self.assertGreaterEqual(speed, floor, slot)
            # alive, not a sliding statue: the bones turn from tick to tick
            self.assertTrue(any(frames[i][1:] != frames[0][1:] for i in range(1, len(frames))), slot)

    def test_loops_are_seamless_and_the_clips_differ(self):
        after, _ = self.clips(self.after)
        for slot, (frames, loop, _) in after.items():
            self.assertEqual(loop, 0)
            for bone in range(1, 23):
                for channel in range(3, 9):
                    gap = abs(frames[-1][bone][channel] - frames[0][bone][channel]) % 4096
                    self.assertLessEqual(min(gap, 4096 - gap), 1, (slot, bone, channel))
        pose = lambda slot, tick: after[slot][0][tick][1][3:6]  # noqa: E731
        lean = {s: after[s][0][0][1][3] for s in (0, 2, 4)}
        self.assertEqual(len(set(lean.values())), 3)
        for slot in (2, 3, 4):
            frames = after[slot][0]
            steps = [frames[i + 1][0][8] - frames[i][0][8] for i in range(len(frames) - 1)]
            self.assertTrue(all(s < 0 for s in steps), slot)
        self.assertEqual({f[0][8] for f in after[0][0]}, {0})
        # the wings beat (idle three, walk and run two beats per tick) without jumps
        for slot, beats in ((0, 3), (2, 2), (4, 2)):
            wing = [f[18][4] for f in after[slot][0]]
            self.assertGreater(max(wing) - min(wing), 60)
            self.assertLess(max(abs(b - a) for a, b in zip(wing, wing[1:])), 200)
            moves = [b - a for a, b in zip(wing, wing[1:]) if b != a]
            turns = sum(1 for a, b in zip(moves, moves[1:]) if a * b < 0)
            self.assertGreaterEqual(turns, 2 * beats - 1)
        del pose


if __name__ == '__main__':
    unittest.main()
