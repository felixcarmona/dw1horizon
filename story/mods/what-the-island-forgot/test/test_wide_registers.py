"""The story's saved wide registers (w0-w15) are named in one place: a script that tests or sets a saved wide register must use
one of the registers state.py lists as the story's own, and no register of the executable's (w0-w1, w10-w15)."""
import re
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1]
STORY_OWN = {2}           # state.py, "Saved wide registers"; free: w3-w9
EXECUTABLE_OWN = {0, 1, 10, 11, 12, 13, 14, 15}


def used():
    found = {}
    for path in MOD.rglob('*.py'):
        if 'test' in path.parts or 'maps' in path.parts:
            continue
        for m in re.finditer(r'\braw\.set_wreg\(w(\d+)|\bif w(\d+) *[=<>!]', path.read_text()):
            n = int(m.group(1) or m.group(2))
            if n < 16:
                found.setdefault(n, set()).add(path.name)
    return found


class WideRegisters(unittest.TestCase):
    def test_only_the_story_own_saved_registers_are_used(self):
        found = used()
        self.assertEqual(set(found), STORY_OWN, found)
        self.assertFalse(set(found) & EXECUTABLE_OWN)

    def test_state_lists_them(self):
        text = (MOD / 'state.py').read_text()
        for n in STORY_OWN:
            self.assertRegex(text, rf'#\s+w{n} = ')


if __name__ == '__main__':
    unittest.main()
