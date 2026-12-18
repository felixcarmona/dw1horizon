#!/usr/bin/env python3
"""Items 132..140: each turns a Champion partner into one Ultimate (Panon, council). Obtaining is undecided."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ('ours', 'ca', 'de', 'es', 'fr', 'id', 'it', 'ja', 'pt-br', 'zh-hans', 'zh-hant')
# item id, item name, species id, species name
ITEMS = [
    (132, 'V-Wings', 213, 'AeroVeedramon'), (133, 'Norse Hammer', 219, 'Zudomon'),
    (134, 'Spring Flower', 274, 'Blossomon'), (135, 'Marble Bow', 190, 'Angewomon'),
    (136, 'Ebony Chain', 223, 'LadyDevimon'), (137, 'Ancient Horn', 257, 'Triceramon'),
    (138, 'Longsword', 321, 'Knightmon'), (139, 'Mega Horn', 205, 'MegaKabuterimon'),
    (140, 'Gran Jaw', 259, 'Okuwamon'),
]
ZH = {'zh-hans': ['飞行V龙兽', '祖顿兽', '巨花兽', '天女兽', '女恶魔兽', '三角龙兽', '骑士兽', '超比多兽', '大古加兽'],
      'zh-hant': None}


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf8'))


class EvoChampionItems(unittest.TestCase):
    def test_species_are_ultimates(self):
        for _, _, sid, sname in ITEMS:
            sp = load(next((ROOT / 'content/species').glob(f'{sid}-*.json')).relative_to(ROOT))
            self.assertEqual((sp['name'], sp['level']), (sname, 'ultimate'))

    def test_item_rows(self):
        for iid, name, _, _ in ITEMS:
            f = next((ROOT / 'content/items').glob(f'{iid}-*.json'))
            item = load(f.relative_to(ROOT))
            self.assertEqual(item['id'], iid)
            self.assertEqual(item['name'], name)
            self.assertLessEqual(len(name.encode()), 19)
            self.assertNotIn('evolution_target', item)       # only ids 71..114 are native evolution items
            self.assertEqual((item['value'], item['meritValue'], item['droppable'], item['flags']), (0, 0, 0, 1))

    def test_rule_rows_need_a_champion(self):
        rules = {r['item']: r for r in load('content/tables/evolution-rules.json')['evolutionItemRules']}
        self.assertLessEqual(len(rules), 14)                  # MOD_EVO_ITEM_MAX
        for iid, _, sid, _ in ITEMS:
            self.assertEqual((rules[iid]['target'], rules[iid]['partnerLevel']), (sid, 4))

    def test_texts_in_every_language(self):
        for lang in LANGS:
            names = load(f'text/{lang}/names.json')
            for k, (iid, _, _, sname) in enumerate(ITEMS):
                n = names[f'main.ITEM_NAMES.{iid}']
                d = names[f'main.ITEM_DESCS.{iid}']
                self.assertTrue(n and d, (lang, iid))
                self.assertLessEqual(len(n.encode('utf8')) if lang in ('ours', 'ca', 'de', 'es', 'fr', 'id', 'it', 'pt-br') else 0, 19, (lang, n))
                if lang == 'zh-hans':
                    self.assertIn(ZH['zh-hans'][k], d)
                elif lang in ('ja', 'zh-hant'):
                    self.assertTrue(re.search(r'[^\x00-\x7f]', d))
                else:
                    self.assertIn(sname, d, (lang, iid))

    def test_icons_exist_and_are_drawn(self):
        for iid, *_ in ITEMS:
            rows = [l for l in (ROOT / f'content/item-icons/{iid}.txt').read_text().split('\n') if l and not l.startswith('#')]
            self.assertEqual(len(rows), 16)
            self.assertTrue(all(len(r) == 16 for r in rows))
            self.assertGreater(sum(c != '.' for r in rows for c in r), 40)

    def test_no_shop_or_drop_yet(self):
        text = '\n'.join(p.read_text(encoding='utf8') for p in (ROOT / 'content').rglob('*.json')
                         if 'shop' in p.name or 'drop' in p.name)
        for iid, name, _, _ in ITEMS:
            self.assertNotIn(f'"{name}"', text)


if __name__ == '__main__':
    unittest.main()
