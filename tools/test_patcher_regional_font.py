"""Regional glyph sources, authored fallbacks and strict generated-byte controls."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / 'patcher'))
import codecopy
import dwpatch as dw
import fontcopy
from tools import fontgen


def fixture(count=992):
    """A Japanese-shaped font (992 entries); count=187 gives the European releases' shape."""
    codes = [0x8141, 0x8142, 0x8145, 0x8146, 0x8148, 0x8149, 0x8158, 0x815b]
    # Deliberately different button glyphs; last entry is a mutable sentinel (zero on the disc).
    codes += [0x817e, 0x81a2, 0x8260]
    codes += [0x8890 + i for i in range(count - 1 - len(codes))] + [0]
    table = struct.pack(f'<{count}H', *codes)
    table += bytes(-len(table) % 4)
    # Distinct one-column glyphs at column 0: each fits every USA cell where it is.
    rows = [struct.pack('<11H', *(0xffff ^ (0x8000 if (i >> r) & 1 or r == 10 else 0) for r in range(11)))
            for i in range(count)]
    return b'prefix' + table + b''.join(rows)


def glyph(*rows):
    """Eleven packed rows from '#'/'.' strings (missing rows blank)."""
    rows = list(rows) + ['.'] * (11 - len(rows))
    return struct.pack('<11H', *(fontgen.row_word(r) for r in rows))


def decode(tables, index):
    words = struct.unpack('<256H', tables['LATIN_ROW_WORDS'])
    counts = struct.unpack('<16H', tables['LATIN_ROW_COUNTS'])
    bit = struct.unpack_from('<H', tables['LATIN_GLYPH_OFFSETS'], index * 2)[0]
    rows = []
    for _ in range(11):
        code = first = pos = 0
        for length in range(1, 16):
            code = code * 2 + ((tables['LATIN_GLYPH_BITS'][bit // 8] >> (7 - bit % 8)) & 1)
            bit += 1
            count = counts[length]
            if code - first < count:
                rows.append(words[pos + code - first]); break
            pos += count; first = (first + count) * 2
        else:
            raise AssertionError('undecodable glyph')
    width = struct.unpack_from('<H', tables['LATIN_GLYPH_WIDTHS'], index * 2)[0]
    return struct.pack('<12H', *rows, width)


class RegionalFontTests(unittest.TestCase):
    def test_regional_code_lookup_buttons_and_authored_fallback(self):
        raw = fixture()
        glyphs, codes, evidence = fontcopy.regional_glyphs(raw, 'jp1', fontgen)
        for code, source_index in ((0x81a2, 8), (0x817e, 9), (0x8260, 10)):
            got = glyphs[codes.index(code)*24:codes.index(code)*24+24]
            self.assertEqual(got[:22], raw[6+1984+source_index*22:6+1984+(source_index+1)*22])
            self.assertEqual(got[22:], b'\x0c\0')
        index = codes.index(0x8261)  # B absent from this player's synthetic disc
        rows = fontgen.load_font_txt(fontgen.FONT_B)['B'][1]
        self.assertEqual(glyphs[index*24:index*24+22], struct.pack('<11H', *(fontgen.row_word(r) for r in rows)))
        self.assertIn(index, evidence['missing'])
        self.assertEqual(glyphs[codes.index(0x8140)*24:codes.index(0x8140)*24+24], b'\xff'*22+b'\x04\0')

    def test_japanese_lowercase_codes_are_symbols_so_authored_letters_replace_them(self):
        raw = bytearray(fixture())
        struct.pack_into('<3H', raw, 6 + 12 * 2, 0x8281, 0x8285, 0x8142)   # symbols on the lowercase codes and the full stop
        for key, expected_missing in (('jp1', True), ('eu', False)):
            glyphs, codes, evidence = fontcopy.regional_glyphs(bytes(raw), key, fontgen)
            for code in (0x8281, 0x8285) + ((0x8142,) if key == 'jp1' else ()):
                self.assertEqual(codes.index(code) in evidence['missing'], expected_missing)

    def european_font(self, replace):
        """The European shape with some codes' glyphs replaced: {code: (new code or None, rows)}."""
        raw = bytearray(fixture(187))
        table = list(struct.unpack_from('<187H', raw, 6))
        start = 6 + 187 * 2 + 2
        for code, (new_code, rows) in replace.items():
            i = table.index(code)
            if new_code is not None:
                struct.pack_into('<H', raw, 6 + i * 2, new_code)
            raw[start + i * 22:start + (i + 1) * 22] = rows
        return bytes(raw)

    def test_european_ink_past_the_usa_cell_moves_left(self):
        # The European i sits in columns 3-5: in the USA's four-pixel cell the next glyph drew over it.
        i_rows = glyph('', '...#', '', '...#', '...#', '...#', '...#', '...#', '...#', '...#', '....##')
        raw = self.european_font({0x8890: (0x8289, i_rows)})
        glyphs, codes, evidence = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        index = codes.index(0x8289)
        self.assertIn(index, evidence['moved'])
        expected = glyph('', '#', '', '#', '#', '#', '#', '#', '#', '#', '.##')
        self.assertEqual(glyphs[index*24:index*24+22], expected)
        cell = struct.unpack_from('<H', glyphs, index*24+22)[0]
        self.assertLessEqual(fontcopy.ink_box(list(struct.unpack('<11H', expected)))[2], cell - 2)

    def test_european_capitals_end_where_the_usa_capitals_do(self):
        # The European H is seven columns at the cell's left edge, the USA's nine: the gap after it was two columns
        # wider than the USA's. Its ink moves right to end on the USA's last column; the I (a bar, against the
        # USA's eight columns of serifs) is centred on the USA's ink; a small letter is left where it is.
        h_rows = glyph(*['#.....#'] * 11)
        i_rows = glyph(*['#'] * 11)
        o_rows = glyph('', '', '', '', '..###', '.#...#', '#.....#', '#.....#', '#.....#', '.#...#', '..###')
        raw = self.european_font({0x8890: (0x8267, h_rows), 0x8891: (0x8268, i_rows), 0x8892: (0x828f, o_rows)})
        glyphs, codes, evidence = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        usa = json.loads(Path(fontgen.ORIGINAL_METRICS).read_text())
        def ink(code):
            index = codes.index(code)
            return fontcopy.ink_box(list(struct.unpack_from('<11H', glyphs, index*24)))[::2], usa['ink'][index]
        (left, right), usa_h = ink(0x8267)
        self.assertEqual((left, right), (usa_h[1] - 6, usa_h[1]))
        (left, right), usa_i = ink(0x8268)
        self.assertEqual(left, usa_i[0] + (usa_i[1] - usa_i[0]) // 2)
        self.assertEqual(ink(0x828f)[0], (0, 6))

    def test_european_full_stop_takes_the_usa_columns(self):
        # The USA full stop is centred in its five-column cell (columns 2-3); the European one is at the left edge.
        raw = self.european_font({0x8890: (0x8144, glyph(*[''] * 9, '##', '##'))})
        glyphs, codes, _ = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        index = codes.index(0x8142)
        usa = json.loads(Path(fontgen.ORIGINAL_METRICS).read_text())['ink'][index]
        box = fontcopy.ink_box(list(struct.unpack_from('<11H', glyphs, index*24)))
        self.assertEqual((box[0], box[2]), tuple(usa))

    def test_shift_columns_moves_ink_both_ways_and_keeps_the_padding_bits(self):
        rows = list(struct.unpack('<11H', glyph(*['.##'] * 11)))
        for shift in (-1, 0, 2, 5):
            moved = fontcopy.shift_columns(rows, shift)
            self.assertEqual(fontcopy.ink_box(moved)[::2], (1 + shift, 2 + shift))
            self.assertTrue(all(word & 0xf == 0xf for word in moved))

    def test_european_ink_wider_than_the_cell_takes_the_authored_letter_on_the_regional_baseline(self):
        f_rows = glyph('', '...####', '..#', '..#', '..#', '#######', '..#', '..#', '..#', '..#', '..#')
        o_rows = glyph('', '', '', '', '..###', '.#...#', '#.....#', '#.....#', '#.....#', '.#...#', '..###')
        raw = self.european_font({0x8890: (0x8286, f_rows), 0x8891: (0x828f, o_rows)})
        glyphs, codes, evidence = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        index = codes.index(0x8286)
        self.assertIn(index, evidence['missing'])
        rows = list(struct.unpack_from('<11H', glyphs, index*24))
        authored = [fontgen.row_word(r) for r in fontgen.load_font_txt(fontgen.FONT_B)['f'][1]]
        drop = 10 - fontcopy.ink_box([fontgen.row_word(r) for r in fontgen.load_font_txt(fontgen.FONT_B)['o'][1]])[3]
        self.assertEqual(rows, [0xffff] * drop + authored[:11 - drop])
        self.assertEqual(fontcopy.ink_box(rows)[3], 10)

    def test_european_quote_marks_and_full_stop_use_the_right_glyphs(self):
        apostrophe, stop = glyph('##', '##', '.#'), glyph(*[''] * 9, '##', '##')
        raw = self.european_font({0x8890: (0x8166, apostrophe), 0x8891: (0x8144, stop)})
        glyphs, codes, evidence = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        self.assertEqual(glyphs[codes.index(0x8175)*24:codes.index(0x8175)*24+22], apostrophe)
        rows = list(struct.unpack_from('<11H', glyphs, codes.index(0x8142)*24))   # (placed on the USA's columns)
        self.assertEqual(fontcopy.shift_columns(rows, -fontcopy.ink_box(rows)[0]), list(struct.unpack('<11H', stop)))
        self.assertIn(codes.index(0x8176), evidence['missing'])  # the European 0x8176 is a corner bracket

    def test_digits_move_together(self):
        zero = glyph('...######', *['...#....#'] * 7, '...######')
        one = glyph('....##', *['.....#'] * 8)
        raw = self.european_font({0x8890: (0x824f, zero), 0x8891: (0x8250, one)})
        glyphs, codes, _ = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        left = [fontcopy.ink_box(list(struct.unpack_from('<11H', glyphs, codes.index(c)*24)))[0] for c in (0x824f, 0x8250)]
        self.assertEqual(left, [1, 2])  # both two columns left: the 1 stays centred on the 0

    def test_european_table_length_comes_from_its_sentinel(self):
        # 187 codes and two bytes of padding: the glyphs start right after them, not 992 codes in.
        raw = fixture(187)
        glyphs, codes, evidence = fontcopy.regional_glyphs(raw, 'it', fontgen)
        start = 6 + 187 * 2 + 2
        self.assertEqual(evidence['glyph_offset'], start)
        got = glyphs[codes.index(0x8260)*24:codes.index(0x8260)*24+22]
        # (a capital is placed on the USA's columns: compare the glyph by its ink, from the first column)
        def flat(data):
            rows = list(struct.unpack('<11H', data))
            return fontcopy.shift_columns(rows, -fontcopy.ink_box(rows)[0])
        self.assertEqual(flat(got), flat(raw[start+10*22:start+11*22]))

    def test_every_glyph_keeps_the_usa_advance(self):
        # The build measures and fits every text with these advances; a 12-pixel cell overflows the boxes.
        cells = json.loads(Path(fontgen.ORIGINAL_METRICS).read_text())['cells']
        for raw in (fixture(), fixture(187)):
            glyphs, _, _ = fontcopy.regional_glyphs(raw, 'eu', fontgen)
            self.assertEqual([struct.unpack_from('<H', glyphs, i*24+22)[0] for i in range(79)], cells)

    def test_misplaced_digits_fail_closed(self):
        codes = [0x8141, 0x8142, 0x8145, 0x8146, 0x8148, 0x8149, 0x8158, 0x815b, 0x824f, 0x8250, 0]
        raw = b'prefix' + struct.pack('<11H', *codes) + bytes(2) + b'\xff' * 22 * 11 + bytes(2000)
        with self.assertRaisesRegex(ValueError, 'digits'):
            fontcopy.regional_glyphs(raw, 'eu', fontgen)

    def test_all_original_glyphs_roundtrip_through_native_decoder(self):
        raw = fixture()
        glyphs, _, _ = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        tables, _ = fontcopy.regional_tables(raw, 'eu', fontgen)
        for index in range(79):
            self.assertEqual(decode(tables, index), glyphs[index*24:(index+1)*24])
        self.assertEqual({k: len(v) for k,v in tables.items()}, fontcopy.CAPACITIES)

    def test_missing_truncated_ambiguous_code_tables_fail_closed(self):
        raw = fixture()
        for bad in (b'', raw[:100], raw + raw):
            with self.subTest(size=len(bad)), self.assertRaises(ValueError):
                fontcopy.regional_tables(bad, 'eu', fontgen)

    def test_sentinel_never_supplies_a_missing_glyph(self):
        raw = bytearray(fixture())
        struct.pack_into('<H', raw, 6+991*2, 0x8261)
        glyphs, codes, evidence = fontcopy.regional_glyphs(raw, 'eu', fontgen)
        self.assertIn(codes.index(0x8261), evidence['missing'])

    def test_capacity_overflow_and_incomplete_layout_are_rejected(self):
        tables, _ = fontcopy.regional_tables(fixture(), 'eu', fontgen)
        tables['LATIN_GLYPH_BITS'] += b'x'
        with self.assertRaisesRegex(ValueError, 'exceeds native capacity'):
            fontcopy.pad_tables(tables)
        with self.assertRaisesRegex(ValueError, 'incomplete regional'):
            fontcopy.generated_tail([], fixture(), 'eu')

    def test_native_layout_requires_current_capacities(self):
        objects = [dict(section='.rodata.'+name, offset=i*5000, length=size, source='src/main/font.c')
                   for i, (name,size) in enumerate(fontcopy.CAPACITIES.items())]
        layout = fontcopy.native_layout(objects, b'', fontgen)
        self.assertEqual(len(layout), 5)
        objects[0]['length'] -= 1
        with self.assertRaisesRegex(ValueError, 'stale'):
            fontcopy.native_layout(objects, b'', fontgen)

    def test_generated_font_bytes_cannot_be_subtraction_or_a_byte_palette(self):
        original = fixture()
        tables, _ = fontcopy.regional_tables(original, 'eu', fontgen)
        layout, tail = [], b''
        for name, data in tables.items():
            layout.append([len(tail), name, len(data)]); tail += data
        e = dict(size=len(tail), sha1=hashlib.sha1(tail).hexdigest(), font_layout=layout, bases={})
        copies, at = [], 0
        for offset, name, size in layout:
            copies.append([offset, size, len(original)+at]); at += size
        controls, diff, extra = codecopy.generate_linker_words([[0,len(tail),0]], b'', tail,
            len(original), [], copies, tail_size=len(tail))
        e['bases']['eu'] = dict(source='BOOT', source_sha1=hashlib.sha1(original).hexdigest(),
            control=controls, diff=[0,len(diff)], extra=[len(diff),len(extra)])
        self.assertEqual(set(diff), {0})
        self.assertEqual(extra, b'')
        self.assertEqual(dw.apply_binary_delta(e,'eu',lambda _:original,diff),tail)
        bad = bytearray(diff); bad[0] = 1
        with self.assertRaises(dw.PatchError):
            dw.apply_binary_delta(e,'eu',lambda _:original,bad)
        bad = copy.deepcopy(e); bad['font_layout'][0][0] = 1
        with self.assertRaises(dw.PatchError):
            dw.apply_binary_delta(bad,'eu',lambda _:original,diff)


if __name__ == '__main__':
    unittest.main()
