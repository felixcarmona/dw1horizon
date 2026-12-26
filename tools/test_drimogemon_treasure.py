"""Drimogemon's treasure tables (screen 209 script 169 and the library script 205 hold the same code) match the council's tables."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ['story/base/zones/treasure-hunt/s169-209/script.py', 'story/base/zones/libraries/s205/script.py']
CHIPS = ['HP Chip', 'MP Chip', 'Off. Chip', 'Def. Chip', 'Quick Chip', 'Brain Chip']
EXPECT = {
    ('cheap', False): [('Omnipotent', 20), ('Protection', 20), ('Omni Disk', 10), ('S.Off.disk', 10), ('S.Def.disk', 10),
                       ('S.speed.disk', 10), ('Restore', 5), ('Cyber part', 5), ('Mega Hand', 5), ('Fatal Bone', 5)],
    ('cheap', True): [('Omnipotent', 15), ('Omni Disk', 15), ('Protection', 15), ('S.Off.disk', 10), ('S.Def.disk', 10),
                      ('S.speed.disk', 10), ('Restore', 10), ('Cyber part', 5), ('Mega Hand', 5), ('Fatal Bone', 5)],
    ('pricey', False): [('Restore', 10), ('Cyber part', 20), ('Mega Hand', 20), ('Fatal Bone', 20)] + [(c, 5) for c in CHIPS],
    ('pricey', True): [('Restore', 10), ('Cyber part', 10), ('Mega Hand', 10), ('Fatal Bone', 10)] + [(c, 10) for c in CHIPS],
}


class DrimogemonTreasure(unittest.TestCase):
    def test_tables(self):
        for f in FILES:
            text = (ROOT / f).read_text()
            rows = re.findall(r'(cheap|pricey)_roll <= (\d+)\) \{\s*(?:if \(random_roll_screen == 100[^}]*\}\s*)?give_item\(item\("([^"]+)"', text)
            self.assertEqual(len(rows), 40, f)
            got = {}
            for kind, gab in (('pricey', True), ('pricey', False), ('cheap', True), ('cheap', False)):
                got[(kind, gab)] = None
            # the file lists pricey/Gabumon, pricey/no Gabumon, cheap/Gabumon, cheap/no Gabumon, 10 rows each
            for (key, chunk) in zip([('pricey', True), ('pricey', False), ('cheap', True), ('cheap', False)],
                                    [rows[i:i + 10] for i in range(0, 40, 10)]):
                prev, out = -1, []
                for _, top, item in chunk:
                    out.append((item, int(top) - prev))
                    prev = int(top)
                self.assertEqual(prev, 99, (f, key))
                self.assertEqual(out, EXPECT[key], (f, key))

    def test_no_second_item(self):
        """Armadillomon's 30 % second item left with the recruit: one prize a visit, no roll bookkeeping in the script."""
        for f in FILES:
            text = (ROOT / f).read_text()
            self.assertNotIn('Armadillomon', text, f)
            self.assertNotIn('random_roll_screen', text, f)
            self.assertNotIn('prize_roll', text, f)

    def test_full_bag_opens_the_item_menu(self):
        """A prize that does not fit: the room line, the item menu, the same prize again; a cancel keeps the order."""
        for f in FILES:
            text = (ROOT / f).read_text()
            self.assertEqual(text.count('call_routine(routine("choose_item"));'), 1, f)
            self.assertEqual(text.count('call_routine(routine("remove_all_chosen_item"));'), 1, f)
            m = re.search(r'if \(engine\.item_did_not_fit\) \{\s*say\((?:drimogemon|slot1), text\("[^"]+"\)\);\s*'
                          r'engine\.picker_mode = true;\s*call_routine\(routine\("choose_item"\)\);\s*'
                          r'if \(!engine\.picker_mode && engine\.arg != 255\) \{\s*call_routine\(routine\("remove_all_chosen_item"\)\);\s*'
                          r'goto l60;\s*\}\s*engine\.picker_mode = false;\s*'
                          r'(?:camera_on[^\n]*\n\s*await camera;\s*)?return;', text)
            self.assertTrue(m, f)


if __name__ == '__main__':
    unittest.main()
