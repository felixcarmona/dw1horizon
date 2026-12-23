#!/usr/bin/env python3
"""Electro Ring (item 83) is a native evolution item for Thundermon (252), a Champion, so only a Rookie takes it."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THUNDERMON = 252


class ElectroRing(unittest.TestCase):
    def test_target_is_thundermon_a_champion(self):
        item = json.loads((ROOT / 'content/items/83-electo-ring.json').read_text())
        self.assertEqual(item['evolution_target'], THUNDERMON)
        species = json.loads(next((ROOT / 'content/species').glob(f'{THUNDERMON}-*.json')).read_text())
        self.assertEqual(species['name'], 'Thundermon')
        self.assertEqual(species['level'], 'champion')   # item evolutions need the stage before the target: a Rookie

    def test_no_rule_row_needed(self):
        rules = json.loads((ROOT / 'content/tables/evolution-rules.json').read_text())['evolutionItemRules']
        self.assertNotIn(83, [r['item'] for r in rules])
        self.assertLessEqual(len(rules), 14)              # MOD_EVO_ITEM_MAX

    def test_description_names_thundermon_in_every_language(self):
        zh = {'zh-hans': '雷电球兽', 'zh-hant': '雷電球獸'}
        for lang in ('ours', 'ca', 'de', 'es', 'fr', 'id', 'it', 'ja', 'pt-br', 'zh-hans', 'zh-hant'):
            text = json.loads((ROOT / f'text/{lang}/names.json').read_text(encoding='utf8'))['main.ITEM_DESCS.83']
            self.assertIn(zh.get(lang, 'ンダーボールモン' if lang == 'ja' else 'Thundermon'), text, lang)


if __name__ == '__main__':
    unittest.main()
