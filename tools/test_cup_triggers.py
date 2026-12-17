"""The triggers of the cups won (modCupWonTrigger): one per cup, none shared, as docs/reference/ids.md lists them."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def table(patch, name):
    text = (ROOT / 'mods/patches' / patch).read_text()
    return [int(n) for n in re.search(name + r'\[\d\] = \{([^}]*)\}', text).group(1).split(',')]


class CupWonTriggers(unittest.TestCase):
    def test_documented_and_distinct(self):
        early = table('Cup-win-triggers-for-cups-23-to-29.patch', 'early')
        field = table('Cup-win-triggers-for-the-Field-cups-and-the-Dark-Hol.patch', 'field')
        new = early + field + list(range(314, 319)) + [327, 328]      # 327: the Aberration Cup (cup 43), 328 the V-H Cup (cup 44)
        self.assertEqual(len(set(new)), 22)
        self.assertFalse(set(new) & set(range(15, 38)))         # the original cups'
        doc = ' '.join((ROOT / 'docs/reference/ids.md').read_text().split())
        for ids in (early, field):
            self.assertIn(', '.join(map(str, ids[:-1])) + ' and %d' % ids[-1], doc)


if __name__ == '__main__':
    unittest.main()
