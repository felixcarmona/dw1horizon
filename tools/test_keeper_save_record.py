"""The Item Keeper's counts past item 130 (SAVE_TAG_KEEPER_EXT) and the inline extension's byte budget."""
import json
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.dev import memory_card as mcd  # noqa: E402
from tools.dev.saves import measure  # noqa: E402


def patched_define(name):
    """The last value the patch series gives `#define name` (mods/patches, in series order)."""
    value = None
    patches = ROOT / 'mods/patches'
    for patch in (patches / 'series').read_text().split():
        for line in (patches / patch).read_text(errors='replace').splitlines():
            m = re.match(r'\+#define %s\s+(\d+)' % name, line)
            if m:
                value = int(m.group(1))
    return value


class KeeperSaveRecord(unittest.TestCase):
    def test_tag_is_registered_and_decodes(self):
        self.assertEqual(mcd.TAGS[0x0012], 'keeperExt')
        counts = bytes([0, 5, 0, 99]) + bytes(9)
        self.assertEqual(mcd.decode_records([(0x0012, counts)])['keeperExt'], {132: 5, 134: 99})

    def test_a_record_of_any_length_decodes(self):
        self.assertEqual(mcd.decode_records([(0x0012, b'')])['keeperExt'], {})
        self.assertEqual(mcd.decode_records([(0x0012, b'\x07')])['keeperExt'], {131: 7})

    def test_old_extension_without_the_record_still_parses(self):
        recs = [(0x0001, struct.pack('<hh', 5, 4)), (0x0011, bytes(224))]
        e = mcd.build_extension(b'DW4E' + bytes(8), recs, 1120)
        self.assertEqual([t for t, _ in mcd.parse_records(e)], [1, 0x11])

    def test_the_extension_has_room_for_the_worst_case(self):
        worst = measure.inline_worst()
        self.assertLessEqual(worst, measure.INLINE_BYTES)
        self.assertIn(('keeperExt', 32), measure.INLINE_WORST)
        self.assertGreaterEqual(measure.INLINE_BYTES - worst, 64)
        self.assertEqual(worst, 1056)

    def test_ground_registry_fits_the_saved_bitset(self):
        bound = patched_define('MOD_GROUND_PICKUP_MAX')
        self.assertEqual(bound, 176)
        self.assertEqual(bound % 8, 0)
        # the registry holds 502 spots, more than the bits: only the limited spots of one story take a bit (pickups.compact)
        self.assertIn(('groundPickupBits', 4 + bound // 8), measure.INLINE_WORST)

    def test_keeper_counts_cover_every_item_past_130(self):
        items = patched_define('NUM_ITEMS')
        self.assertEqual(items, 151)
        self.assertEqual(items - 131, 20)
        self.assertEqual(patched_define('NUM_KEEPER_IDS') - 131, 28)  # 8 counters reserved for ids 151..158 (144..149 are the Net Harbor prototype fish, 150 the Abyss Scale)


if __name__ == '__main__':
    unittest.main()
