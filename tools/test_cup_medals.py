"""The cup medals' rows (content/tables/medals.json), their encoding and the art: one picture per medal."""
import json
import re
import struct
import unittest
from pathlib import Path

from tools.balance import MEDAL_MAX, MEDAL_ROW, encode_medals

ROOT = Path(__file__).resolve().parents[1]


def rows():
    return json.loads((ROOT / 'content/tables/medals.json').read_text())['medals']


def patched(macro):
    """The last value the patch series gives a #define."""
    value = None
    for name in (ROOT / 'mods/patches/series').read_text().split():
        for n in re.findall(r'^\+#define %s\s+(\d+)' % macro, (ROOT / 'mods/patches' / name).read_text(), re.M):
            value = int(n)
    return value


class CupMedals(unittest.TestCase):
    def cups(self, medal):
        row = next(r for r in rows() if r['medal'] == medal)
        self.assertEqual(row['when'][0], 'allCups')
        return row, set(row['when'][1:])

    def test_type_cups_ask_for_beetle_and_aberration(self):
        self.assertEqual(self.cups(3)[1], {18, 19, 20, 21, 22, 43})

    def test_attribute_cups(self):
        row, cups = self.cups(30)
        self.assertEqual(cups, {27, 28, 29})            # Vaccine, Data, Virus
        self.assertEqual(row['checkedBy'], ['tick'])    # a save that already won them gets it at once
        encoded = encode_medals([row])
        _, _, _, _, _, low, high = struct.unpack_from(MEDAL_ROW, encoded)
        self.assertEqual((low, high), (1 << 27 | 1 << 28 | 1 << 29, 0))

    def test_room_and_art(self):
        self.assertEqual(MEDAL_MAX, patched('MOD_MEDAL_MAX'))
        self.assertLessEqual(len(rows()), MEDAL_MAX)
        art = sorted(p.name for p in (ROOT / 'content/medals').glob('*.txt'))
        self.assertEqual(art, ['%02d.txt' % i for i in range(patched('MOD_MEDAL_COUNT'))])


if __name__ == '__main__':
    unittest.main()
