"""The story's saved bits (the triggers 0x9020-0x908F, bits of the saved wide registers w2-w8) are named in one place, state.py: a
script that tests or sets one uses a constant declared there, each number is in range and taken once, and no script reaches the
executable's wide registers (w0-w1, w9-w15)."""
import ast
import re
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1]
FIRST, LAST = 0x9020, 0x908F
EXECUTABLE_OWN = {0, 1, 9, 10, 11, 12, 13, 14, 15}


def declared():
    tree = ast.parse((MOD / 'state.py').read_text())
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, int):
            n = node.value.value
            if 0x9000 <= n <= LAST and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper() \
                    and not node.targets[0].id.startswith('CARD_RIVAL_'):
                found[node.targets[0].id] = n
    return found


def scripts():
    for path in MOD.rglob('*.py'):
        if 'test' in path.parts or 'maps' in path.parts or path.name == 'state.py':
            continue
        yield path


class StoryBits(unittest.TestCase):
    def test_declared_bits_are_in_range_and_distinct(self):
        bits = declared()
        self.assertEqual(bits, {'MUMMYMON_MET': 0x9043, 'TORTOMON_TALK1': 0x9044, 'TORTOMON_TALK2': 0x9045, 'TORTOMON_AGREED': 0x9046,
                                'TORTOMON_ARRIVED': 0x9047, 'TORTOMON_SPOKE': 0x9048})      # 0x9020-0x9040 retired by the content reset; Mummymon's first talk and Tortomon's five are the live bits (w5, 0x9050-0x905F, is his saved day)
        for name, n in bits.items():
            self.assertTrue(FIRST <= n <= LAST, name)
        self.assertEqual(len(set(bits.values())), len(bits), bits)
        for name, n in bits.items():
            self.assertFalse(0x9050 <= n <= 0x905F, f'{name}: the bits of w5, which holds Tortomon\'s saved day as a whole')

    def test_scripts_use_only_declared_bits(self):
        bits = declared()
        for path in scripts():
            for m in re.finditer(r'trigger\((0x90[0-9A-Fa-f]{2}|[A-Z_]+)\)', path.read_text()):
                token = m.group(1)
                if token.startswith('CARD_RIVAL_'):
                    continue
                self.assertIn(token, bits, f'{path.name}: {token} is not a story bit of state.py')

    def test_w5_is_tortomons_alone(self):
        users = {p.name for p in scripts() if re.search(r'\bw5\b', p.read_text())}
        self.assertEqual(users, {'tortomon-lake.py', 'tortomon-square.py'})

    def test_no_script_touches_the_executables_wide_registers(self):
        for path in scripts():
            for m in re.finditer(r'\braw\.set_wreg\(w(\d+)|\bif w(\d+) *[=<>!]', path.read_text()):
                n = int(m.group(1) or m.group(2))
                self.assertNotIn(n, EXECUTABLE_OWN, f'{path.name}: w{n}')


if __name__ == '__main__':
    unittest.main()
