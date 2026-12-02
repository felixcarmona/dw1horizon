"""MetalSeadramon lies down to sleep and its ice techniques and training play the source's breath (needs the
pre-overlay model that `tools/models/edit.py get 211` writes)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))  # tools/ modules resolve under `python -m unittest tools.<name>`
import hashlib
import os
from pathlib import Path
import unittest

import animsheet
import mmd
from tools.models.field_animations import metal_seadramon, metal_seadramon_care as care


class MetalSeadramonCare(unittest.TestCase):
    def setUp(self):
        folder = os.environ.get('DW_SPECIES_REPAIR_FIXTURES')
        if not folder or not (Path(folder)/'211-MetalSeadramon.MMD').is_file():
            self.skipTest('set DW_SPECIES_REPAIR_FIXTURES to the folder with 211-MetalSeadramon.MMD')
        data = (Path(folder)/'211-MetalSeadramon.MMD').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), metal_seadramon.SOURCE)
        self.skeleton = mmd.exe().skeleton[211]
        self.model = care._parse(data, self.skeleton)

    def test_sleep_lies_on_the_floor(self):
        frames = animsheet.slot_frames(self.model, 18, care.SLEEP)[0]
        self.assertEqual(len(frames), care.TICKS)
        floor = care._Floor(self.model, self.skeleton)
        lows = [floor.low(f) for f in frames]
        self.assertLessEqual(max(lows), 0.5)               # never under the floor
        self.assertLess(abs(lows[-1]), 1.0)                # resting on it at the end
        self.assertLess(lows[0], -60)                      # from the idle's hover
        # the head rests in front of the body, not folded back over it
        last = [list(v) for v in frames[-1]]
        last[0] = [4096] * 3 + [0] * 6
        w = mmd.bone_matrices(self.model, last)
        self.assertLess(w[care.HEAD][2][3], w[care.HIPS][2][3] - 150)

    def test_techniques_and_training_play_the_breath(self):
        breath = animsheet.slot_frames(self.model, 18, care.BREATH)[0]
        for slot in care.TO_BREATH:
            self.assertEqual(animsheet.slot_frames(self.model, 18, slot)[0], breath)
        dip = animsheet.slot_frames(self.model, 18, care.TRAINING)[0]
        self.assertEqual(len(dip), care.DIP_TICKS)
        self.assertEqual(dip[:care.DIP_END + 1], breath[:care.DIP_END + 1])
        self.assertLess(care.HIT_TICK, len(dip))


if __name__ == '__main__':
    unittest.main()
