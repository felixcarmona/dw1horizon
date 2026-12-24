"""Armadillomon (87), Triceramon (85) and Mushroomon (21) are placed facing their spot, as the Council asked, whether they wait there to be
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

    def test_mushroomon_stands_on_the_circle_of_screen_21_facing_the_upper_right(self):
        # Panon's yellow circle on the MIHA03 day background, pixel (203, 385) = tile (32, 60) = world (-1750, -1050)
        self.source('mushroomon', 'mushroomon', SCREEN['up_right'])
        text = (RESIDENTS / 'mushroomon.py').read_text()
        self.assertIn('screen(Screen.mt_panorama_spore_area_21)', text)
        self.assertIn('at=(-1750, -1050)', text)
        self.assertNotIn('spore_area_234', text)             # one placement only: the Vademon scene on 234 stands alone


if __name__ == '__main__':
    unittest.main()
