"""Armadillomon (87) and Triceramon (85) are turned on entering their site, as the Council asked, whether they wait there to be
recruited or as a resident challenge (one NPC, one placement). Angles in 4096ths of a turn, looked at in the field on both screens:
0 faces the bottom of the screen, 1024 the left, 2048 the top, 3072 the right; the odd multiples of 512 are the diagonals."""
import re
import unittest
from pathlib import Path

RESIDENTS = Path(__file__).resolve().parents[1] / 'arcs/residents'
SCREEN = dict(down=0, down_left=512, left=1024, up_left=1536, up=2048, up_right=2560, right=3072, down_right=3584)


class ResidentFacing(unittest.TestCase):
    def source(self, name, var, screen, expected):
        text = (RESIDENTS / f'{name}.py').read_text()
        npc = re.search(rf'^{var} = \w+\.npc\(.*?when=(.*?), alone=', text, re.S | re.M).group(1)
        hook = re.search(rf'@{screen}\.on_enter\(when=(.*?)\)\ndef \w+\(\):\n    {var}\.turn\((\d+)\)', text)
        self.assertIsNotNone(hook, name)
        self.assertEqual(hook.group(1), npc.strip())              # present exactly when the NPC is
        self.assertEqual(int(hook.group(2)), expected)

    def test_armadillomon_faces_screen_right(self):
        self.source('armadillomon', 'armadillomon', 'valley', SCREEN['right'])

    def test_triceramon_faces_lower_right(self):
        self.source('triceramon', 'triceramon', 'region', SCREEN['down_right'])


if __name__ == '__main__':
    unittest.main()
