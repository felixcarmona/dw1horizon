"""Jijimon's newcomer news (script 221, section 5): every species has its own told-flag, so none stays silent."""
import ast
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[4]


class JijimonNewsFlags(unittest.TestCase):
    def test_each_species_own_flag(self):
        src = (ROOT / 'story/base/zones/libraries/s221/script.py').read_text()
        names = (ROOT / 'story/base/names.dws').read_text()
        flags = {k: int(v) for k, v in re.findall(r'pub alias flag (\w+) = (\d+);', names.split('pub group jijimon_news_told')[1].split('}')[0])}
        flag_of = {}
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.If):
                t = ast.unparse(node.test)
                m = re.match(r'recruited\(Species\.(\w+)\) and \(?not (.+?)\)?$', t)
                if m: flag_of[m.group(1)] = m.group(2)
        for sp in ('Tyrannomon', 'Meramon', 'Elecmon', 'Kabuterimon'):
            self.assertEqual(flag_of[sp], f'jijimon_news_told.{sp.lower()}')
        numbers = []
        for sp, f in flag_of.items():
            n = flags[f.split('.')[1]] if f.startswith('jijimon_news_told.') else int(re.search(r'\d+', f).group())
            numbers.append((n, sp))
        dup = {n for n, _ in numbers if sum(1 for m, _ in numbers if m == n) > 1}
        self.assertEqual(dup, set(), [x for x in numbers if x[0] in dup])
        self.assertEqual([flags[s] for s in ('tyrannomon', 'meramon', 'elecmon', 'kabuterimon')], [580, 581, 585, 590])


if __name__ == '__main__':
    unittest.main()
