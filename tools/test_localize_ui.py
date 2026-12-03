"""Regression cases for cropped UI fields and runtime font fitting."""
import unittest
import json
from pathlib import Path

from tools import fontgen
from tools.localize.ui import audit, bounds, fitted_width, name_problems, tab_problems, field_problems, confirmation_problems, answer_problems, pack_head_problems, measure_string2, row_fit, regional_audit, glyphs, trade_row


class CroppedUI(unittest.TestCase):
    def test_shipped_fields_fit_every_language_and_font(self):
        self.assertEqual(audit()['errors'], [])

    def test_missing_settings_notice_has_two_bounded_advice_lines(self):
        for font in ('b', 'original', 'classic'):
            self.assertFalse(field_problems('main.MOD_NOTICE_STR_CPU', 'CPU overclock at 250%', font, 'en'))
            self.assertFalse(field_problems('main.MOD_NOTICE_STR_HEAD2', 'if you turn on these options:', font, 'en'))
        self.assertTrue(field_problems('main.MOD_NOTICE_STR_CPU', 'W' * 40, 'b', 'en'))
        self.assertTrue(field_problems('main.MOD_NOTICE_STR_HEAD2', 'W' * 80, 'b', 'en'))

    def test_notice_keeps_v007_status_words_with_measured_widths(self):
        for language, word in (('de', 'NICHT ERKANNT'), ('pt-br', 'NÃO DETECTADO')):
            for font in ('b', 'original', 'classic'):
                self.assertFalse(field_problems('main.MOD_NOTICE_STR_MISSING', word, font, language))
                self.assertTrue(field_problems('main.MOD_NOTICE_STR_MISSING', word + 'W' * 30, font, language))

    def test_notice_has_only_the_six_v007_text_rows_in_every_language(self):
        root = Path(__file__).resolve().parents[1]
        fields = {'HEAD1', 'HEAD2', 'RAM', 'CPU', 'MISSING', 'READY'}
        for language in ('ours', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id'):
            names = json.loads((root / 'text' / language / 'names.json').read_text())
            notice = {key.removeprefix('main.MOD_NOTICE_STR_'): value
                      for key, value in names.items() if key.startswith('main.MOD_NOTICE_STR_')}
            self.assertEqual(set(notice), fields, language)

    def test_card_pack_head_spaces_are_drawn_8_px_wide_in_the_original_font(self):
        # the reported "54 cartas, 6 nova": drawString2 advances its three spaces 8 px, the glyph is 4
        head = '54 cartas, 6 novas'
        self.assertEqual(bounds(head, 'original', 'pt-br', script=True)[1] - bounds(head, 'original', 'pt-br')[1], 12)
        for font in ('b', 'original', 'classic'):
            self.assertFalse(pack_head_problems({'shop.STR_PACK_CARDS': ' cartas, ', 'shop.STR_PACK_NEW': ' novas'}, font, 'pt-br'))
            self.assertTrue(pack_head_problems({'shop.STR_PACK_CARDS': 'Karten,', 'shop.STR_PACK_NEW': 'Neue'}, font, 'de'))
            self.assertTrue(pack_head_problems({'shop.STR_PACK_CARDS': ' ' + 'W' * 20 + ' ', 'shop.STR_PACK_NEW': ' new'}, font, 'en'))

    def test_reported_tab_cannot_use_full_portuguese_label(self):
        self.assertTrue(tab_problems('main.MAIN_D_801238A0', 'Estado  Técnicas', 'original', 'pt-br'))

    def test_reported_finisher_keeps_its_full_name(self):
        name = 'Síndrome do Pesadelo'
        self.assertGreater(bounds(name, 'original', 'pt-br')[1], 132)
        self.assertLessEqual(fitted_width(name, 'original', 'pt-br'), 136)
        self.assertFalse(name_problems('main.MOVE_NAMES.96', name, 'original', 'pt-br'))

    def test_fitting_does_not_hide_new_font_overflow(self):
        self.assertTrue(name_problems('main.MOVE_NAMES.14', 'Tempestade de Confusão', 'b', 'pt-br'))
        self.assertTrue(name_problems('main.MOVE_NAMES.96', 'W' * 30, 'original', 'pt-br'))

    def test_whole_yes_no_words_fit_smallest_crop_in_every_font(self):
        for font in ('b', 'original', 'classic'):
            self.assertFalse(answer_problems('Sim Não', font, 'pt-br', 36, centred=True))
            self.assertFalse(answer_problems('はい いいえ', font, 'ja', 36, centred=True))
        self.assertTrue(answer_problems('Sim', 'b', 'pt-br', 36))
        self.assertTrue(answer_problems('Yes WWWWWW', 'original', 'en', 36, centred=True))

    def test_confirmation_answers_must_share_second_row(self):
        self.assertTrue(confirmation_problems('m1240.u0', [["D’accord ?", 'Oui', 'Non']], 'b', 'fr'))
        self.assertFalse(confirmation_problems('m1240.u0', ['Tudo certo?', 'Sim Não'], 'original', 'pt-br'))
        self.assertTrue(confirmation_problems('m1240.u0', ['W' * 20, 'Yes No'], 'original', 'en'))

    def test_shop_item_limit_is_narrower_than_inventory(self):
        self.assertTrue(field_problems('main.ITEM_NAMES.123', 'Chave da geladeira', 'b', 'pt-br'))
        self.assertFalse(field_problems('main.ITEM_NAMES.123', 'Chave geladeira', 'b', 'pt-br'))

    def test_item_row_is_measured_as_drawstring2_draws_it(self):
        # font.c textFitCode: drawString2 draws a fitting name with 8-px spaces in the original font, not the glyph's 4
        for text, language, limit in (('Metal Banana', 'en', 96), ('Filet de boeuf', 'fr', 96), ('Bola de plata', 'es', 93)):
            self.assertLessEqual(fitted_width(text, 'original', language), limit)
            self.assertGreater(measure_string2(text, 'original', language), limit)
            mode, width = row_fit(text, 'original', language, limit)
            self.assertIn(mode, ('tight', 'condensed'))
            self.assertLessEqual(width, limit)
        # no space, no difference: a fitting name stays plain; New draws every name as it is
        self.assertEqual(row_fit('Meat', 'original', 'en', 93)[0], 'plain')
        self.assertEqual(row_fit('Metal Banana', 'b', 'en', 96)[0], 'plain')

    def test_trade_row_checks_the_given_and_got_names_together(self):
        # script_common.c calculateItemListStrings: two short names share one line, two long ones take the column
        for font in ('b', 'original', 'classic'):
            self.assertEqual(trade_row('Digisnapper', 'Digipine', font, 'en'), ('inline', []))
            self.assertEqual(trade_row('Happymushroom', 'Deluxe Mushroom', font, 'en')[1], [])
            self.assertEqual(trade_row('Viande géante', 'Digitruite', font, 'fr')[1], [])
            self.assertTrue(trade_row('W' * 30, 'Meat', font, 'en')[1])
            self.assertTrue(trade_row('Meat', 'W' * 30, font, 'en')[1])
        self.assertEqual(trade_row('Happymushroom', 'Deluxe Mushroom', 'original', 'en'), ('column', []))
        self.assertEqual(trade_row('Digipine', 'Digisnapper', 'b', 'zh-hans')[0], 'column')

    def test_shipped_fields_fit_with_every_base_disc_font(self):
        self.assertEqual(fontgen.regional_bases(), {'eu': 0, 'jp': 1})
        self.assertEqual(regional_audit(), [])
        # the European discs' wider lowercase: a name that fits on the USA font can be too wide on theirs
        fontgen.use_region('eu')
        try:
            glyphs.cache_clear()
            self.assertEqual(row_fit('Lunettes de soleil', 'original', 'fr', 93), ('condensed', 95))
        finally:
            fontgen.use_region(None)
            glyphs.cache_clear()
        self.assertEqual(row_fit('Lunettes de soleil', 'original', 'fr', 93), ('condensed', 91))


if __name__ == '__main__':
    unittest.main()
