"""Armadillomon (87) and Triceramon (85) are placed facing their spot, as the Council asked, whether they wait there to be
recruited or as a resident challenge (one NPC, one placement). Angles in 4096ths of a turn, looked at in the field on both screens:
0 faces the bottom of the screen, 1024 the left, 2048 the top, 3072 the right; the odd multiples of 512 are the diagonals."""
import re
import unittest
from pathlib import Path

RESIDENTS = Path(__file__).resolve().parents[1] / 'arcs/residents'
SCREEN = dict(down=0, down_left=512, left=1024, up_left=1536, up=2048, up_right=2560, right=3072, down_right=3584)


class ResidentFacing(unittest.TestCase):
    def source(self, name, var, expected):
        text = (RESIDENTS / f'{name}.py').read_text()
        npc = re.search(rf'^{var} = \w+\.npc\((.*?)when=(.*?),\s+alone=', text, re.S | re.M)
        self.assertIsNotNone(npc, name)
        self.assertEqual(int(re.search(r'facing=(\d+)', npc.group(1)).group(1)), expected)   # placed already facing its spot
        self.assertNotIn(f'{var}.turn(', text)                                               # no arrival turn is seen

    def test_armadillomon_faces_screen_right(self):
        self.source('armadillomon', 'armadillomon', SCREEN['right'])

    def test_triceramon_faces_lower_right(self):
        self.source('triceramon', 'triceramon', SCREEN['down_right'])


if __name__ == '__main__':
    unittest.main()
