"""A digimon routine that only asks or teaches (13 rewind_check, 16 age_to_evolution_check, 17 brains_lesson) must leave
SOME_SCRIPT_SYNC_BIT at 1. Left at 0, an evolution that starts after the script ends (Clockmon's wind-on) finds the bit
down at its end, takes it for the script's own scene, sets it and never gives the tamer back (tamer state 6): the
screen freezes with music and idles running (Discord report, Clockmon + Gatomon to LadyDevimon).
Reads the patch that fixes it, so it needs no decompilation."""
from pathlib import Path
import re
import unittest

PATCH = Path(__file__).resolve().parents[1] / 'mods/patches/Routines-that-only-ask-or-teach-leave-the-script-syn.patch'


class SyncBit(unittest.TestCase):
    def test_question_routines_leave_the_bit_up(self):
        lines = PATCH.read_text().splitlines()
        down = [l for l in lines if l.startswith('-\t') and 'SOME_SCRIPT_SYNC_BIT = 0;' in l]
        up = [l for l in lines if l.startswith('+\t') and 'SOME_SCRIPT_SYNC_BIT = 1;' in l]
        self.assertEqual((len(down), len(up)), (3, 3), 'routines 13, 16 and 17: one line each')


if __name__ == '__main__':
    unittest.main()
