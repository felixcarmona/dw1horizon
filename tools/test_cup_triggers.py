"""The triggers of the cups won (modCupWonTrigger): one per cup, none shared, as docs/reference/ids.md lists them."""
import unittest
from pathlib import Path

from tools.test_cup_medals import won_triggers

ROOT = Path(__file__).resolve().parents[1]


class CupWonTriggers(unittest.TestCase):
    def test_documented_and_distinct(self):
        won = won_triggers()
        self.assertEqual(len(set(won)), len(won))
        doc = ' '.join((ROOT / 'docs/reference/ids.md').read_text().split())
        for ids in (won[23:30], won[30:38]):
            self.assertIn(', '.join(map(str, ids[:-1])) + ' and %d' % ids[-1], doc)
        for trigger in (won[22], won[43], won[44]):
            self.assertRegex(doc, r'\b%d\b' % trigger)


if __name__ == '__main__':
    unittest.main()
