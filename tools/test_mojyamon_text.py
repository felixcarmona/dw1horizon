"""Mojyamon's once-per-journey lines must name the item the trade table actually gives."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ONCE_ROW = 8  # the once-per-save exchange (docs/mods/balance.md, group 3)
KEYS = ('m1238.u8', 'm1238.u10')


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf8'))


class MojyamonOnceLines(unittest.TestCase):
    def test_lines_name_the_reward_item_in_every_language(self):
        reward = load('content/tables/shops.json')['mojyamonTakes'][ONCE_ROW]
        for lang in sorted(p.name for p in (ROOT / 'text').iterdir() if (p / 'names.json').exists()):
            name = load(f'text/{lang}/names.json')[f'main.ITEM_NAMES.{reward}']
            for key in KEYS:
                for bank in ('maphead', 'unused'):
                    prefix = key if bank == 'maphead' else 's000.sec' + key[1:]
                    line = load(f'text/{lang}/dialogue/{bank}.json').get(prefix)
                    if line is None:
                        continue
                    if isinstance(line, list):
                        line = ' '.join(line)
                    self.assertIn(name, line, f'{lang} {prefix} must name item {reward} ({name})')


if __name__ == '__main__':
    unittest.main()
