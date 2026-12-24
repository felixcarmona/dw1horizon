#!/usr/bin/env python3
"""OPTHELP.BIN (tools/options_help.py): every language fits the box and the blocks read back."""
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import options_help as oh  # noqa: E402
from tools.languages import ENGINE  # noqa: E402


class OptionsHelp(unittest.TestCase):
    def test_every_language_fits(self):
        for lang in ENGINE:
            of, rows = oh.layout(lang)
            self.assertEqual(len(rows), len(oh.ROWS))
            for lines in rows:
                self.assertLessEqual(len(lines), oh.MAX_LINES)

    def test_blocks_read_back(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'OPTHELP.BIN')
            size = oh.build(path)
            self.assertEqual(size, len(ENGINE) * oh.BLOCK_SECTORS * oh.SECTOR)
            data = open(path, 'rb').read()
            for i, lang in enumerate(ENGINE):
                b = data[i * oh.BLOCK_SECTORS * oh.SECTOR:(i + 1) * oh.BLOCK_SECTORS * oh.SECTOR]
                magic, rows, of = struct.unpack_from('<IHH', b)
                self.assertEqual(magic, oh.MAGIC)
                self.assertEqual(rows, len(oh.ROWS))
                self.assertLess(of, len(b))
                offsets = struct.unpack_from(f'<{rows}H', b, 8)
                self.assertEqual(sorted(offsets), list(offsets))
                self.assertEqual(b[of:of + 1] != b'\0', True)


if __name__ == '__main__':
    unittest.main()
