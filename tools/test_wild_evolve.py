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

    def test_no_target_is_off_chart(self):
        for f, t, o, _ in self.rows:
            for to in (t, o):
                if to is not None:
                    self.assertFalse(self.sp[to].get('off_chart'), (f, to))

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
        self.assertEqual(struct.unpack('<13h', data), (10, 15, 2, 50, 150, 30, 200, 180, 140, 60, 200, 10, 33))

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
            self.assertRegex(names[LINE[0]], r'^#C1[^#]*#C7$', lang)  # the codes as in English (localize check)
            self.assertRegex(names[LINE[1]], r'^#C1[^#]*(#R[^#]*){1,2}#C7$', lang)
            self.assertRegex(names[LINE[2]], r'^#C1[^#]+(#R[^#]+)?#W$', lang)
            self.assertEqual(sum(names[k].count('#R') for k in LINE), 2, lang)


class WildEvolutionPatch(unittest.TestCase):
    """The patch's code, read from its added lines: the lethal hold and the OPTIONS row."""

    @classmethod
    def setUpClass(cls):
        cls.text = PATCH.read_text(encoding='utf-8')

    def added(self, path):
        """the lines the patch adds to `path` (a hunk's context lines included), in order"""
        out, on = [], False
        for line in self.text.split('\n'):
            if line.startswith('diff --git '):
                on = line.endswith(' b/' + path)
            elif on and line[:1] in ('+', ' ') and not line.startswith('+++'):
                out.append(line[1:])
        return out

    def test_every_damage_add_is_guarded(self):
        # a hit, a blocked hit or poison that adds damage to an enemy must reach weGuard before anything else reads
        # the HP: else a lethal hit kills an enemy whose evolution was rolled, or a held enemy dies before its freeze
        lines = self.added('src/btl/battle_main.c')
        adds = [k for k, line in enumerate(lines) if re.search(r'hpDamageBuffer = CAPS_ADD_DAMAGE\(fighter->hpDamageBuffer, dmg\)', line)]
        self.assertEqual(len(adds), 3, 'the hit, the blocked hit and poison')
        for k in adds:
            self.assertRegex(lines[k + 1], r'^\s*weGuard\(i\);', lines[k])

    def test_held_damage_comes_back(self):
        lines = '\n'.join(self.added('src/btl/battle_main.c'))
        body = re.search(r'static void weDrop\(int32_t i\)\n\{(.*?)\n\}', lines, re.S).group(1)
        self.assertIn('BTL_WE.held[i]', body)
        self.assertIn('hpDamageBuffer = CAPS_ADD_DAMAGE', body)
        # every way an evolution can fail to start drops it: no row/room/partner HP, another evolution, the wait
        tick = re.search(r'static void weTick\(void\)\n\{(.*?)\n\}', lines, re.S).group(1)
        self.assertGreaterEqual(tick.count('weDrop('), 2)
        # another enemy held when one starts evolving gets its damage back once the freeze ends
        release = re.search(r'static void weRelease\(void\)\n\{(.*?)\n\}', lines, re.S).group(1)
        self.assertIn('weDrop(k)', release)
        # an enemy with no room is told at its roll, so a killing hit kills it at once
        self.assertIn('weRoom(i, 0)', lines)

    def test_option_switches_it_off(self):
        lines = '\n'.join(self.added('src/btl/battle_main.c'))
        self.assertRegex(lines, r'BTL_WE\.on = MOD_OPT_WILD_EVO &&')
        menu = '\n'.join(self.added('src/main/main_menu.c'))
        # inverted in byte 6 bit 0x10: a save from before the row reads ON
        self.assertIn('(MOD_OPT_WILD_EVO ? 0 : 0x10)', menu)
        self.assertIn('MOD_OPT_WILD_EVO = len < 7 || !(d[6] & 0x10);', menu)
        opts = '\n'.join(self.added('src/main/mod_options.c'))
        self.assertIn('int32_t MOD_OPT_WILD_EVO = 1;', opts)

    def test_option_label_in_every_language(self):
        for lang in LANGS:
            names = json.loads((ROOT / f'text/{lang}/names.json').read_text(encoding='utf-8'))
            self.assertTrue(names.get('main.MOD_OPT_STR_WILD'), lang)


if __name__ == '__main__':
    unittest.main()
