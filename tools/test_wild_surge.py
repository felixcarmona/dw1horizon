"""Wild surge: the battle-rules.json table, the C slots and the result-box line stay in step."""
import json
from pathlib import Path
import re
import struct
import unittest

from tools import balance

ROOT = Path(__file__).resolve().parent.parent
PATCH = ROOT / 'mods/patches/Wild-surge-a-wild-Digimon-weaker-than-the-partner-ca.patch'
RULES = ROOT / 'content/tables/battle-rules.json'
LANGS = ['ours', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id']
KEY = 'btl.BTL_STR_WILD_SURGED'


class WildSurge(unittest.TestCase):
    def slots(self):
        text = PATCH.read_text(encoding='utf-8')
        found = re.findall(r'^\+#define BTL_WS_(\w+)\s+(\d+)(?:\s+/\* ([\w.]+))?', text, re.M)
        size = [int(n) for name, n, _ in found if name == 'SIZE']
        paths = [(int(n), path) for name, n, path in found if name != 'SIZE']
        return size, paths

    def test_c_slots_follow_the_named_rule_order(self):
        size, paths = self.slots()
        self.assertEqual(size, [len(balance.NAMED_RULES['wildSurge'])])
        self.assertEqual([path for _, path in sorted(paths)], balance.NAMED_RULES['wildSurge'])
        self.assertEqual([n for n, _ in sorted(paths)], list(range(size[0])))
        table = [row for row in balance.TABLES if row[0] == 'wildSurge']
        self.assertEqual(table, [('wildSurge', 'BTL_REL.BIN', 'BTL_WILD_SURGE', 2 * size[0])])

    def test_shipped_values(self):
        rules = json.loads(RULES.read_text(encoding='utf-8'))['wildSurge']
        data = balance.encode_named('wildSurge', rules, None)
        values = struct.unpack('<12h', data)
        self.assertEqual(values, (10, 15, 2, 20, 50, 25, 35, 150, 30, 150, 60, 200))
        first = rules['firstRoll']
        self.assertLessEqual(max(first['evolveChance'], first['evolveChanceFar']) + first['surgeChance'], 100)
        self.assertLess(rules['secondRoll']['hpPercent'], first['hpPercent'])
        self.assertGreater(rules['surge']['hpPercent'], first['hpPercent'])

    def test_limits_cover_every_slot(self):
        for path in balance.NAMED_RULES['wildSurge']:
            self.assertIn(('wildSurge', path), balance.NAMED_LIMITS, path)

    def test_result_line_in_every_language(self):
        for lang in LANGS:
            names = json.loads((ROOT / f'text/{lang}/names.json').read_text(encoding='utf-8'))
            self.assertIn(KEY, names, lang)
            self.assertRegex(names[KEY], r'^#C1#R.+#W$', lang)


if __name__ == '__main__':
    unittest.main()
