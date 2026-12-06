"""Wild evolution: the committed target table matches the tree and the hand rows, every row is one stage up, the
packed tables fit the battle overlay's arrays, and the battle-rules.json table, the C slots and the result-box line
stay in step."""
import json
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import wild_evolve  # noqa: E402
import balance  # noqa: E402

PATCH = ROOT / 'mods/patches/Wild-evolution-a-wild-Digimon-weaker-than-the-partne.patch'
RULES = ROOT / 'content/tables/battle-rules.json'
LANGS = ['ours', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id']
LINE = ('btl.BTL_STR_WILD_EVOLVED_START', 'btl.BTL_STR_WILD_EVOLVED', 'btl.BTL_STR_WILD_EVOLVED_END')


class WildEvolve(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sp = wild_evolve.species()
        cls.rows = wild_evolve.committed()

    def test_committed_rows_are_generated(self):
        self.assertEqual(self.rows, wild_evolve.build())

    def test_one_stage_up(self):
        for f, t, o, _ in self.rows:
            lf = wild_evolve.level(self.sp[f])
            for to in (t, o):
                if to is None:
                    continue
                self.assertEqual(wild_evolve.level(self.sp[to]), lf + 1, (f, to))

    def test_every_source_is_a_wild_species_once(self):
        wild = set(wild_evolve.wild_species(self.sp))
        sources = [f for f, _, _, _ in self.rows]
        self.assertEqual(len(sources), len(set(sources)))
        self.assertLessEqual(set(sources), wild)

    def test_off_column_is_an_original(self):
        for f, _, o, _ in self.rows:
            if o is not None:
                self.assertLess(o, wild_evolve.NUM_ORIGINAL, f)

    def test_packed_sizes(self):
        table = wild_evolve.table_bytes()
        self.assertEqual(len(table), wild_evolve.ROWS * 6)
        first = struct.unpack_from('<3h', table, 0)
        self.assertEqual(first[0], self.rows[0][0])
        pad = struct.unpack_from('<3h', table, len(self.rows) * 6) if len(self.rows) < wild_evolve.ROWS else (-1,)
        self.assertEqual(pad[0], -1)
        moves = wild_evolve.moves_bytes()
        self.assertEqual(len(moves), wild_evolve.MOVE_ROWS * 10)
        for k in range(wild_evolve.MOVE_ROWS):
            t, *rest = struct.unpack_from('<h4B4B', moves, k * 10)
            if t < 0:
                break
            slots = rest[:4]
            self.assertTrue(all(s == 255 or 0x2e <= s < 0x3e for s in slots), t)


class WildEvolutionRules(unittest.TestCase):
    def slots(self):
        text = PATCH.read_text(encoding='utf-8')
        found = re.findall(r'^\+#define BTL_WE_(\w+)\s+(\d+)(?:\s+/\* ([\w.]+))?', text, re.M)
        size = [int(n) for name, n, _ in found if name == 'SIZE']
        paths = [(int(n), path) for name, n, path in found if name not in ('SIZE', 'ROWS', 'MOVE_ROWS')]
        return size, paths

    def test_c_slots_follow_the_named_rule_order(self):
        size, paths = self.slots()
        self.assertEqual(size, [len(balance.NAMED_RULES['wildEvolution'])])
        self.assertEqual([path for _, path in sorted(paths)], balance.NAMED_RULES['wildEvolution'])
        self.assertEqual([n for n, _ in sorted(paths)], list(range(size[0])))
        table = [row for row in balance.TABLES if row[0] == 'wildEvolution']
        self.assertEqual(table, [('wildEvolution', 'BTL_REL.BIN', 'BTL_WILD_EVOLUTION', 2 * size[0])])

    def test_shipped_values(self):
        rules = json.loads(RULES.read_text(encoding='utf-8'))['wildEvolution']
        data = balance.encode_named('wildEvolution', rules, None)
        self.assertEqual(struct.unpack('<11h', data), (10, 15, 2, 50, 150, 30, 200, 180, 140, 60, 200))

    def test_limits_cover_every_slot(self):
        for path in balance.NAMED_RULES['wildEvolution']:
            self.assertIn(('wildEvolution', path), balance.NAMED_LIMITS, path)

    def test_result_line_in_every_language(self):
        for lang in LANGS:
            names = json.loads((ROOT / f'text/{lang}/names.json').read_text(encoding='utf-8'))
            for key in LINE:
                self.assertIn(key, names, (lang, key))
            self.assertNotIn('btl.BTL_STR_WILD_SURGED', names, lang)
            # three rows ("The wild X" / "evolved into" / "Y!"): two row ends, then the wait; the names in yellow
            self.assertRegex(names[LINE[0]], r'^(#C1[^#]+)?#C7$', lang)
            self.assertRegex(names[LINE[1]], r'^#C1[^#]*(#R[^#]*){1,2}#C7$', lang)
            self.assertRegex(names[LINE[2]], r'^#C1[^#]+(#R[^#]+)?#W$', lang)
            self.assertEqual(sum(names[k].count('#R') for k in LINE), 2, lang)


if __name__ == '__main__':
    unittest.main()
