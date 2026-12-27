"""Jijimon's newcomer news (script 221, section 5): every species has its own told-flag, so none stays silent."""
import ast
import json
import re
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))


class JijimonNewsFlags(unittest.TestCase):
    def test_each_species_own_flag(self):
        src = (ROOT / 'story/base/zones/libraries/s221/script.py').read_text()
        names = (ROOT / 'story/base/names.dws').read_text()
        flags = {k: int(v, 0) for k, v in re.findall(r'pub alias flag (\w+) = (0x[0-9a-fA-F]+|\d+);', names.split('pub group jijimon_news_told')[1].split('}')[0])}
        flag_of = {}
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.If):
                t = ast.unparse(node.test)
                m = re.match(r'recruited\(Species\.(\w+)\) and \(?not (.+?)\)?$', t)
                if m: flag_of[m.group(1)] = m.group(2)
        for sp in ('Tyrannomon', 'Meramon', 'Kabuterimon'):
            self.assertEqual(flag_of[sp], f'jijimon_news_told.{sp.lower()}')
        self.assertIn('recruited(Species.Elecmon) and not jijimon_news_told.elecmon and not jijimon_news_told.elecmon_old:', src)
        numbers = []
        for sp, f in flag_of.items():
            n = flags[re.match(r'jijimon_news_told\.(\w+)', f).group(1)] if f.startswith('jijimon_news_told.') else int(re.search(r'\d+', f).group())
            numbers.append((n, sp))
        dup = {n for n, _ in numbers if sum(1 for m, _ in numbers if m == n) > 1}
        self.assertEqual(dup, set(), [x for x in numbers if x[0] in dup])
        self.assertEqual([flags[s] for s in ('tyrannomon', 'meramon', 'elecmon', 'kabuterimon')], [580, 581, 0x9042, 590])
        # 585 is what Elecmon used in 0.0.15: read so that a save that heard it does not hear it again, but never set
        self.assertEqual(flags['elecmon_old'], 585)
        self.assertNotIn('jijimon_news_told.elecmon_old.set()', src)
        self.assertEqual(sorted(n for n, _ in numbers).count(585), 0)

    def test_no_told_flag_is_set_on_a_medal_or_cup_trigger(self):
        """585 was both Elecmon's told-flag and the Attribute Cups medal: telling the news gave the medal."""
        from tools.test_cup_medals import medal_flags, won_triggers
        src = (ROOT / 'story/base/zones/libraries/s221/script.py').read_text()
        names = (ROOT / 'story/base/names.dws').read_text()
        flags = {k: int(v, 0) for k, v in re.findall(r'pub alias flag (\w+) = (0x[0-9a-fA-F]+|\d+);', names.split('pub group jijimon_news_told')[1].split('}')[0])}
        written = {flags[n] for n in re.findall(r'jijimon_news_told\.(\w+)\.set\(\)', src)}
        self.assertTrue(written)
        self.assertEqual(written & (medal_flags() | set(won_triggers())), set())
        self.assertEqual(written & set(range(512, 575)), set(), 'a raised flag')


NEWCOMERS = ('Armadillomon', 'Bearmon', 'Candlemon', 'Clockmon', 'Datamon', 'Digmon', 'Floramon', 'Hawkmon', 'Kiwimon', 'Knightmon',
             'Kotemon', 'Mushroomon', 'Myotismon', 'Phantomon', 'Pumpkinmon', 'Starmon', 'Tapirmon', 'Triceramon', 'Wizardmon', 'Zudomon')


class JijimonNewcomerLines(unittest.TestCase):
    """The 20 newcomer lines: each species has its own told-flag (a story bit, the original flags are all taken) and one
    box of at most 3 rows of 29 letters."""

    def test_flags_unique_and_story_bits(self):
        src = (ROOT / 'story/base/zones/libraries/s221/script.py').read_text()
        names = (ROOT / 'story/base/names.dws').read_text()
        group = names.split('pub group jijimon_news_told')[1].split('}')[0]
        flags = {k: int(v, 0) for k, v in re.findall(r'pub alias flag (\w+) = (0x[0-9a-fA-F]+|\d+);', group)}
        numbers = [flags[s.lower()] for s in NEWCOMERS]
        self.assertEqual(len(set(numbers)), 20)
        self.assertEqual(numbers, list(range(0x9022, 0x9036)))
        self.assertEqual(len(set(flags.values())), len(flags), 'a told-flag number is shared')
        for s in NEWCOMERS:
            self.assertIn(f'recruited(Species.{s}) and not jijimon_news_told.{s.lower()}:', src)
            self.assertIn(f'jijimon_news_told.{s.lower()}.set()', src)
        used = re.findall(r'say\(t5\.u(\d+)\)', src)
        self.assertEqual(len(used), len(set(used)), 'one key told twice')

    def test_text_one_box_three_rows_of_29(self):
        src = (ROOT / 'story/base/zones/libraries/s221/script.py').read_text()
        texts = json.loads((ROOT / 'text/ours/dialogue/libraries.json').read_text())
        for s in NEWCOMERS:
            key = 's221.sec5.u' + re.search(rf'Species\.{s}\) and not .*?\n\s+say\(t5\.u(\d+)\)', src).group(1)
            pages = texts[key]
            self.assertEqual(len(pages), 1, key)
            self.assertLessEqual(len(pages[0]), 3, key)
            self.assertTrue(pages[0][0].startswith(s), key)
            for row in pages[0]:
                self.assertLessEqual(len(row), 29, (key, row))
        self.assertIn("didn't understand a word.", texts['s221.sec5.u51'][0][-1])


if __name__ == '__main__':
    unittest.main()
