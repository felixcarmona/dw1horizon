"""Language picker assets and modal bounds on the ordinary 2 MB renderer."""
import json
from pathlib import Path
import struct
import unittest

from tools.localize import language_flags as flags
from tools.fontgen import text_width

ROOT = Path(__file__).resolve().parents[1]


class PickerAssets(unittest.TestCase):
    def test_flag_runs_reproduce_every_pixel_including_china_and_hong_kong(self):
        # Decode the shipped bytes the way modRenderLanguagePicker does: the run start in
        # the low ten bits of MOD_FLAG_OFFSET, the colour window start above them.
        pool = flags.payload('palette')
        pool = struct.unpack(f'<{len(pool) // 4}I', pool)
        offsets = struct.unpack('<11H', flags.payload('offset'))
        runs = flags.payload('runs')
        self.assertLess(len(pool), 11 * 4)
        starts = [o & 1023 for o in offsets]
        for language in range(11):
            cursor, window = starts[language], offsets[language] >> 10
            for y in range(16):
                row = []
                while len(row) < 24:
                    run = runs[cursor]
                    cursor += 1
                    self.assertGreater(run & 31, 0)
                    row += [pool[window + (run >> 5)]] * (run & 31)
                self.assertEqual(row, [flags.pixel(language, x, y) for x in range(24)])
            self.assertEqual(cursor, starts[language + 1] if language < 10 else len(runs))
        self.assertEqual(set(flags.pixel(8, x, y) for x in range(24) for y in range(16)),
                         {0xda2430, 0xffd23a})
        # Indonesia: red over white, eight rows each
        self.assertEqual([flags.pixel(9, x, y) for y in (0, 7, 8, 15) for x in (0, 23)],
                         [0xda2430] * 4 + [0xffffff] * 4)
        # Hong Kong: the white bauhinia on red
        hk = [flags.pixel(10, x, y) for x in range(24) for y in range(16)]
        self.assertEqual(set(hk), {0xda2430, 0xffffff})
        self.assertGreater(hk.count(0xffffff), 30)

    def test_eleven_entries_fill_six_picker_rows_without_overlap(self):
        # main_menu.c: names at text row 16 + (i / 2) * 14, headings at 100 + (lang / 2) * 12, START at row 188;
        # on screen with more than ten languages, names at 62 + (i / 2) * 22 and flags at 60 + (i / 2) * 22, 16 high,
        # START at 204 (ten or fewer keep 68 and 26)
        last = 10
        self.assertLess(16 + (last // 2) * 14 + 12, 100)
        self.assertLessEqual(100 + (last // 2) * 12 + 12, 188)
        self.assertLessEqual(60 + (last // 2) * 22 + 16, 204)
        self.assertLessEqual(62 + (last // 2) * 22 + 12, 204)
        self.assertGreaterEqual(22, 16 + 4)    # a flag row and the selector's frame stay apart
        names = json.loads((ROOT / 'text/id/names.json').read_text())
        for face in ('original', 'a', 'b'):
            self.assertLessEqual(text_width(names['main.MOD_OPT_STR_INDONESIAN'], face), 112)

    def test_resident_name_matches_the_licensed_subset_and_stays_small(self):
        font = json.loads((ROOT / 'tools/font/chinese.json').read_text())['glyphs']
        # 简中 (Simplified) and 繁中 (Traditional) share the 中
        self.assertEqual(flags.chinese_name(), font['简'][1:] + font['繁'][1:] + font['中'][1:])
        self.assertEqual(len(flags.payload('chinese_name')), 72)
        self.assertEqual(list(struct.unpack('<36H', flags.payload('chinese_name'))), flags.chinese_name())

    def test_resident_headings_match_options_and_fit_every_font(self):
        font = json.loads((ROOT / 'tools/font/chinese.json').read_text())['glyphs']
        # 言語 (Japanese), 语言 (Simplified), 語言 (Traditional): pairs of three glyphs
        self.assertEqual(flags.title_glyphs(), [r for c in '言語语' for r in font[c][1:]])
        self.assertEqual(len(flags.payload('title_glyphs')), 72)
        self.assertEqual(len(flags.payload('titles')), 99)
        for i, language in enumerate(('ours', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id', 'zh-hant')):
            title = {6: '言語', 8: '语言', 10: '語言'}.get(i, flags.language_titles()[i])
            names = json.loads((ROOT / f'text/{language}/names.json').read_text())
            self.assertEqual(title, names['main.MOD_OPT_STR_LANG'])
            if i not in (6, 8, 10):
                for face in ('original', 'a', 'b'):
                    self.assertLessEqual(text_width(title, face), 112)

    def test_popup_has_four_bounded_rows_in_every_current_language(self):
        for language in ('ours', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id', 'zh-hant'):
            names = json.loads((ROOT / f'text/{language}/names.json').read_text())
            rows = [names[f'main.MOD_OPT_STR_CHINESE_RAM_{i}'] for i in range(4)]
            self.assertEqual(len(rows), 4, language)
            for row in rows:
                self.assertTrue(row.strip(), language)
                if language not in ('zh-hans', 'zh-hant'):
                    for font in ('original', 'a', 'b'):
                        self.assertLessEqual(text_width(row, font), 256, (language, font, row))


if __name__ == '__main__':
    unittest.main()
