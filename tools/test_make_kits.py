"""tools/online/make_kits.py: its kit key is the referee's (referee.KitKey), and the header it writes reads back as
tools/player/online_arenas.h's arena bytes."""

from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/online'))
import make_kits  # noqa: E402


def header_arenas(text):
    return [bytes(int(x, 16) for x in re.findall(r'0x([0-9a-f]{2})', blk))
            for blk in re.findall(r'\{\n(.*?)\}\}', text, re.S)]


class MakeKits(unittest.TestCase):
    def test_kit_key_is_the_referees(self):
        arenas = header_arenas((ROOT / 'tools/player/online_arenas.h').read_text())
        self.assertGreaterEqual(len(arenas), 2)
        for a in arenas:
            self.assertEqual(len(a), make_kits.ARENA_LEN)
        # the forest kit's name in a referee package made by online-server's own referee.KitKey
        self.assertEqual(make_kits.kit_key(arenas[0]), 0xd1493fe1)
        self.assertEqual(len({make_kits.kit_key(a) for a in arenas}), len(arenas))

    def test_header_round_trip(self):
        arenas = header_arenas((ROOT / 'tools/player/online_arenas.h').read_text())
        rows = [{'screen': a[0] << 8 | a[1], 'species': a[7], 'wild': a[47], 'arena_hex': a.hex()} for a in arenas]
        rows.append({'failed': 'no fight', 'arena_hex': '00' * make_kits.ARENA_LEN})
        self.assertEqual(header_arenas(make_kits.header(rows)), arenas)


if __name__ == '__main__':
    unittest.main()
