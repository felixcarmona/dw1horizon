"""Whole-record payload witnesses and generated NULL array fields."""
import copy
import hashlib
import io
from pathlib import Path
import struct
import sys
import types
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent / 'patcher'))
import codecopy
import dwpatch as dw
import tabledata


class TableDataTests(unittest.TestCase):
    def test_legacy_slot_recipe_matches_the_production_c_table(self):
        import ctypes
        import re
        import subprocess
        import tempfile
        from tools.test_technique_coherence import production
        table = re.search(r'static const struct \{ uint16_t type; uint8_t moves\[16\]; \} old\[\] = \{.*?\n\t\};',
                          production(), re.S).group()
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'table.c'
            library = Path(tmp) / 'table.so'
            source.write_text('#include <stdint.h>\n' + table +
                              '\nconst void *records(void){return old;}\n'
                              'unsigned int size(void){return sizeof(old);}\n')
            subprocess.run(['cc', '-shared', '-fPIC', str(source), '-o', str(library)], check=True)
            code = ctypes.CDLL(str(library))
            code.records.restype = ctypes.c_void_p
            data = ctypes.string_at(code.records(), code.size())
        obj = dict(offset=32, length=len(data), section='.rodata.old.0', source='src/main/main_menu.c')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['generator'], 'legacy_technique_slots')
        for base in ('us', 'eu', 'jp1'):
            self.assertEqual(tabledata.tail([recipe], base, None), data)
        self.assertIsNone(tabledata.authored_recipe(obj, data[:-1] + bytes([data[-1] ^ 1])))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, source='other.c'), data))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, section='.rodata.other.0'), data))
        with self.assertRaises(ValueError):
            tabledata.fontcopy.semantic_table('legacy_technique_slots', [data.hex()])

    def test_care_hud_layout_has_an_exact_authored_recipe(self):
        data = bytes([144,178,212,144,178,212,110,224,224,224,237,237,237,242,
                      1,1,1,1,39,39,39,72,72,86,86,65,79,93])
        obj = dict(offset=0, length=28, section='.rodata.uv.0', source='src/main/partner_impl.c')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['generator'], 'care_hud_layout')
        self.assertEqual(tabledata.tail([recipe], 'us', None), data)
        self.assertIsNone(tabledata.authored_recipe(obj, bytes(28)))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, source='other.c'), data))
        with self.assertRaises(ValueError):
            tabledata.fontcopy.semantic_table('care_hud_layout', [1])

    def test_shipped_generator_resources_support_ui_and_chinese_layout(self):
        import json
        import shutil
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = []
            dw.copy_program_runtime(str(root), bundle)
            shutil.copyfile(tabledata.fontcopy.__file__, root / 'fontcopy.py')
            script = """import json,pathlib,sys
sys.path.insert(0,sys.argv[1])
import fontcopy
root=pathlib.Path(sys.argv[1])/'bundle'
profiles=json.loads((root/'tools/patcher/ui-sources.json').read_text())['objects']
for name,profile in profiles.items():
 for base in profile['values']:
  data=fontcopy.ui_table({'ui':name,'size':profile['length']},base,tool_root=root)
  assert len(data)==profile['length'],(name,base)
sys.path.insert(0,str(root))
from tools.localize.executable.chinese_layout import align
assert align('unlisted.label','text')=='text'
assert fontcopy.semantic_table('legacy_technique_slots',[],root)
"""
            cmd = [sys.executable, '-I', '-B', '-E', '-S', '-c', script, str(root)]
            result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            (root / 'bundle/docs/proposals/technique-coherence.csv').unlink()
            result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('technique-coherence.csv', result.stderr)
            dw.copy_program_runtime(str(root), bundle)
            (root / 'bundle/tools/patcher/ui-sources.json').unlink()
            result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('ui-sources.json', result.stderr)
            dw.copy_program_runtime(str(root), bundle)
            (root / 'bundle/tools/localize/executable/chinese_layout.py').unlink()
            result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('chinese_layout', result.stderr)

    def test_single_text_piece_has_a_semantic_origin_and_terminator(self):
        data = struct.pack('<2H', 0, 0xffff)
        obj = dict(offset=100, length=4, section='.sdata.PIECES_.8',
                   source='src/main/game_menu.c')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['generator'], 'text_piece_origin')
        self.assertEqual(recipe['params'], [])
        self.assertEqual(tabledata.tail([recipe], 'us', None), data)
        self.assertIsNone(tabledata.authored_recipe(obj, struct.pack('<2H', 12, 0xffff)))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, source='other.c'), data))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, section='.sdata.OTHER'), data))
        with self.assertRaises(ValueError):
            tabledata.fontcopy.semantic_table('text_piece_origin', [0])

    def test_picker_name_is_rebuilt_from_the_licensed_subset(self):
        from tools.localize.language_flags import payload
        data = payload('chinese_name')
        obj = dict(offset=0, length=len(data), section='.rodata.MOD_CHINESE_NAME',
                   source='src/main/main_menu.c')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['generator'], 'language_flags')
        self.assertEqual(recipe['params'], ['chinese_name'])
        self.assertEqual(tabledata.tail([recipe], 'us', None), data)
        damaged = bytes([data[0] ^ 1]) + data[1:]
        self.assertIsNone(tabledata.authored_recipe(obj, damaged))

    def test_resident_heading_tables_have_checked_semantic_recipes(self):
        from tools.localize.language_flags import payload
        for name, kind in [('MOD_LANGUAGE_TITLES', 'titles'), ('MOD_LANGUAGE_TITLE_GLYPHS', 'title_glyphs')]:
            data = payload(kind)
            obj = dict(offset=0, length=len(data), section='.rodata.'+name, source='src/main/main_menu.c')
            recipe = tabledata.authored_recipe(obj, data)
            self.assertEqual(recipe['params'], [kind])
            self.assertEqual(tabledata.tail([recipe], 'us', None), data)
            self.assertIsNone(tabledata.authored_recipe(obj, bytes([data[0] ^ 1])+data[1:]))

    def fixture(self):
        target = b''.join(struct.pack('<II', i, 0x80090000 + i * 4) for i in range(6))
        original = b'prefix00' + b''.join(struct.pack('<II', i, 0x800a0000 + i * 12) for i in range(6))
        obj = dict(offset=0, length=len(target), section='.data.opcodes', source='src/main/effects.c')
        words = [[i * 8 + 4, '.main', 0x80090000, i * 4] for i in range(6)]
        sources = {'us': {'ORIGINAL': original}, 'eu': {'REGIONAL': original + b'end'}}
        recipes = tabledata.prepare([obj], words, target, sources)
        return target, obj, words, sources, recipes

    def test_whole_masked_record_from_different_player_files(self):
        target, obj, words, sources, recipes = self.fixture()
        self.assertEqual(len(recipes), 1)
        images = {key: types.SimpleNamespace(read=lambda p, files=files: files[p]) for key, files in sources.items()}
        tabledata.verify(recipes, [obj], words, target, images)
        for key, image in images.items():
            self.assertEqual(tabledata.tail(recipes, key, image.read), b''.join(struct.pack('<I', i) for i in range(6)))

    def test_missing_or_disordered_payload_cannot_use_number_dictionary(self):
        target, obj, words, sources, recipes = self.fixture()
        sources['eu']['REGIONAL'] = b''.join(struct.pack('<II', i, 0) for i in reversed(range(6)))
        self.assertEqual(tabledata.prepare([obj], words, target, sources), [])
        # A single four-byte non-pointer field is insufficient evidence.
        self.assertEqual(tabledata.prepare([dict(obj, length=8)], words[:1], struct.pack('<II', 1, 0x80090000), sources), [])

    def test_source_pin_and_object_layout_are_mandatory(self):
        target, obj, words, sources, recipes = self.fixture()
        images = {key: types.SimpleNamespace(read=lambda p, files=files: files[p]) for key, files in sources.items()}
        for bad_obj, bad_words in ((dict(obj, length=40), words), (obj, words[:-1]),
                                   (dict(obj, source='asm/main/data/main_bss_0.data.s'), words)):
            with self.subTest(obj=bad_obj, words=bad_words), self.assertRaises(ValueError):
                tabledata.verify(recipes, [bad_obj], bad_words, target, images)
        sources['eu']['REGIONAL'] += b'changed'
        with self.assertRaisesRegex(ValueError, 'pinned'):
            tabledata.tail(recipes, 'eu', images['eu'].read)

    def test_null_generation_requires_complete_relocated_pointer_array(self):
        obj = dict(offset=0, length=12, section='.data.pointers', source='src/main/example.c')
        words = [[0, '.main', 0x80090000, 4], [8, '.main', 0x80090000, 8]]
        target = struct.pack('<III', 0x80090004, 0, 0x80090008)
        recipes = tabledata.prepare([obj], words, target, {'us': {}})
        self.assertEqual(recipes[0]['kind'], 'nulls')
        tabledata.verify(recipes, [obj], words, target, {'us': None})
        self.assertEqual(tabledata.tail(recipes, 'us', None), bytes(4))
        for changed in (target[:4] + b'ABCD' + target[8:],):
            with self.assertRaises(ValueError):
                tabledata.verify(recipes, [obj], words, changed, {'us': None})

    def test_player_reconstruction_strictly_copies_each_payload_destination(self):
        target, obj, words, sources, recipes = self.fixture()
        old = bytes(len(target))
        tail = tabledata.tail(recipes, 'us', sources['us'].__getitem__)
        cursor = 4 * len(words)
        copies = []
        for offset, size in tabledata.layout(recipes):
            copies.append([offset, size, len(old) + cursor]); cursor += size
        controls, diff, extra = codecopy.generate_linker_words([[len(target), 0, 0]], target, b'', len(old),
            words, copies, tail_size=cursor)
        entry = dict(size=len(target), sha1=hashlib.sha1(target).hexdigest(), linker_words=words,
            table_recipes=recipes, bases={'us': dict(source='BOOT', source_sha1=hashlib.sha1(old).hexdigest(),
                control=controls, diff=[0, len(diff)], extra=[len(diff), len(extra)])})
        reader = lambda path: old if path == 'BOOT' else sources['us'][path]
        self.assertEqual(set(diff), {0})
        self.assertEqual(dw.apply_binary_delta(entry, 'us', reader, diff + extra), target)
        bad = bytearray(diff); bad[0] = 1
        with self.assertRaises(dw.PatchError):
            dw.apply_binary_delta(entry, 'us', reader, bad + extra)
        entry['table_recipes'][0]['fields'][0][0] += 1
        with self.assertRaises((ValueError, dw.PatchError)):
            dw.apply_binary_delta(entry, 'us', reader, diff + extra)


class AuthoredPayloadTests(unittest.TestCase):
    def test_single_letter_tournament_grades_are_bound_to_their_symbols(self):
        import fontcopy
        for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            data = letter.encode() + b'\0'
            obj = dict(offset=0, length=2, section='.sdata.STR_TOURNAMENT_GRADE_' + letter,
                       source='src/main/script_common.c')
            recipe = tabledata.authored_recipe(obj, data)
            self.assertEqual(recipe['generator'], 'tournament_grade')
            self.assertEqual(fontcopy.table_tail([recipe], 'us', None), data)
            self.assertIsNone(tabledata.authored_recipe(obj, b'?\0'))
            self.assertIsNone(tabledata.authored_recipe(dict(obj, source='other.c'), data))
        for value in ('AB', 'a', '', '\0'):
            with self.assertRaises(ValueError):
                fontcopy.semantic_table('tournament_grade', [value])

    def test_type_factors_come_from_the_authored_table(self):
        import json
        import fontcopy
        path = Path(__file__).resolve().parents[1] / 'content/tables/type-factors.json'
        data = bytes(sum(json.loads(path.read_text())['typeFactors'], []))
        obj = dict(offset=0, length=49, section='.data.TYPE_FACTORS', source='src/main/item.c')
        self.assertEqual(fontcopy.semantic_table('type_factors', []), data)
        self.assertEqual(tabledata.authored_recipe(obj, data)['generator'], 'type_factors')
        self.assertIsNone(tabledata.authored_recipe(obj, bytes(49)))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, source='src/main/other.c'), data))

    def test_tournament_schedule_comes_from_the_authored_table(self):
        import json
        import fontcopy
        path = Path(__file__).resolve().parents[1] / 'content/tables/tournaments.json'
        data = bytes(sum(json.loads(path.read_text())['tournaments']['schedule'], []))
        obj = dict(offset=0, length=180, section='.data.TOURNAMENT_SCHEDULE', source='src/main/script_common.c')
        self.assertEqual(fontcopy.semantic_table('tournament_schedule', []), data)
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['generator'], 'tournament_schedule')
        self.assertEqual(fontcopy.table_tail([recipe], 'us', None), data)
        self.assertIsNone(tabledata.authored_recipe(obj, bytes(180)))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, source='src/main/other.c'), data))

    def test_brain_techniques_come_from_the_authored_table(self):
        import json
        import fontcopy
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import balance
        self.assertEqual(list(fontcopy.ELEMENTS), balance.ELEMENTS)
        path = Path(__file__).resolve().parents[1] / 'content/tables/brain-training.json'
        techniques = json.loads(path.read_text())['brainTraining']['techniques']
        for count in (7, 12):
            data = bytes(sum((techniques[e] for e in balance.ELEMENTS[:count]), []))
            obj = dict(offset=0, length=8 * count, section='.data.TRN_D_8008F14C', source='src/trn/trn_reward.c')
            recipe = tabledata.authored_recipe(obj, data)
            self.assertEqual((recipe['generator'], recipe['params']), ('brain_techniques', [count]))
            self.assertEqual(fontcopy.table_tail([recipe], 'us', None), data)
            self.assertIsNone(tabledata.authored_recipe(obj, bytes(8 * count)))
            self.assertIsNone(tabledata.authored_recipe(dict(obj, source='src/trn/other.c'), data))
        for count in (0, 13, '12'):
            with self.assertRaises(ValueError):
                fontcopy.semantic_table('brain_techniques', [count])

    def test_technique_panel_lines_match_the_patched_c_table(self):
        import re
        import fontcopy
        patch = (Path(__file__).resolve().parents[1] / 'mods/patches'
                 / 'Techset-the-scroll-bar-s-thumb-fits-twelve-rows-Span.patch').read_text()
        block = re.search(r'Line DIGIMON_MOVE_INFO_LINES_RIGHT\[18\] = \{\n(.*?)\n \};', patch, re.S).group(1)
        rows = [[int(v, 16) for v in re.findall(r'0x[0-9a-f]+', line)]
                for line in block.splitlines() if line.startswith('+\t{')]
        self.assertEqual(len(rows), 18)
        data = b''.join(struct.pack('<4h2B', *row) for row in rows)
        self.assertEqual(fontcopy.semantic_table('technique_panel_lines', []), data)
        obj = dict(offset=0, length=180, section='.data.DIGIMON_MOVE_INFO_LINES_RIGHT', source='src/main/game_menu.c')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['generator'], 'technique_panel_lines')
        self.assertIsNone(tabledata.authored_recipe(obj, bytes(180)))
        self.assertIsNone(tabledata.authored_recipe(dict(obj, section='.data.DIGIMON_MOVE_INFO_LINES_LEFT'), data))

    def test_card_shop_start_is_generated_inside_the_new_game_table(self):
        import json
        import fontcopy
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import balance
        self.assertEqual(balance.NAMED_RULES['newGame'][14:20], [f'cardShopStart[{i}]' for i in range(6)])
        self.assertEqual(balance.NAMED_FMT['newGame'], 'i')
        path = Path(__file__).resolve().parents[1] / 'content/tables/new-game.json'
        values = json.loads(path.read_text())['newGame']['cardShopStart']
        data = bytes(range(56)) + struct.pack('<6i', *values) + b'\xff' * 232
        obj = dict(offset=0, length=len(data), section='.data.MOD_NEWGAME', source='src/main/main_menu.c')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual((recipe['generator'], recipe['fields']), ('card_shop_start', [[56, 24]]))
        self.assertEqual(fontcopy.table_tail([recipe], 'us', None), data[56:80])
        self.assertIsNone(tabledata.authored_recipe(obj, bytes(len(data))))

    def test_banner_and_standard_encoding_have_no_supplied_byte_payload(self):
        import fontcopy
        for language in ('es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'id'):
            data = fontcopy.semantic_table('banner', [language])
            obj = dict(offset=7, length=len(data), section='.data.BTL_BATTLE_START_TEXT_POSITIONS', source='src/btl/battle_effect.c')
            recipe = tabledata.authored_recipe(obj, data)
            self.assertIsNotNone(recipe)
            self.assertEqual(fontcopy.table_tail([recipe], 'eu', None), data)
            changed = bytes([data[0] ^ 1]) + data[1:]
            self.assertIsNone(tabledata.authored_recipe(obj, changed))
        codes = fontcopy.semantic_table('sjis', [])
        self.assertEqual(len(codes), 33 * 4)
        for jis, ascii_code in struct.iter_unpack('<HH', codes):
            self.assertTrue(0x20 <= ascii_code < 0x7f)
            self.assertEqual(len(jis.to_bytes(2, 'big').decode('cp932')), 1)
        with self.assertRaises(ValueError):
            fontcopy.semantic_table('sjis', ['byte palette'])

    def test_complete_authored_bank_text_is_generated_and_stale_content_fails(self):
        import fontcopy
        root = str(Path(__file__).resolve().parents[1])
        bank = fontcopy.authored_bank(root, 'en')
        key = 'main.ITEM_NAMES.1'
        data = fontcopy.semantic_table('text', ['en', key, 20])
        obj = dict(offset=3, length=20, section='.data.label', source='src/main/test.c')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertIsNotNone(recipe)
        self.assertEqual(fontcopy.table_tail([recipe], 'us', None), data)
        with self.assertRaises(ValueError):
            tabledata.verify([recipe], [obj], [], b'abc' + b'X' * 20, {'us': None})

    def test_items_generate_all_numeric_fields_from_owned_json(self):
        import fontcopy
        root = str(Path(__file__).resolve().parents[1])
        bank = fontcopy.authored_bank(root, 'en')
        content = fontcopy.item_content(root)
        target = bytearray()
        for index in range(128):
            name = fontcopy.encode_bank(bank['text'][f'main.ITEM_NAMES.{index}'], bank)
            target.extend(name.ljust(20, b'\0'))
            for field, fmt in fontcopy.ITEM_NUMERIC_FIELDS:
                target.extend(struct.pack('<' + fmt, content[index][field]))
        original = bytearray(target)
        struct.pack_into('<H', original, 3 * 32 + 24, 20)
        sources = {'us': {'ORIGINAL': bytes(original)}}
        obj = dict(offset=0, length=4096, section='.data.ITEM_PARA', source='src/main/item.c')
        recipe = tabledata.item_recipe(obj, target, sources)
        self.assertEqual(recipe['sources'], {})
        image = types.SimpleNamespace(read=sources['us'].__getitem__)
        tabledata.verify([recipe], [obj], [], target, {'us': image})
        self.assertEqual(fontcopy.item_table(recipe, 'us', lambda _: self.fail('disc data read')), target)
        # Unsupported target numeric data cannot acquire an authored override.
        struct.pack_into('<H', target, 3 * 32 + 24, 65530)
        self.assertIsNone(tabledata.item_recipe(obj, target, sources))


    def test_aura_rows_are_owned_even_when_disc_values_match(self):
        import fontcopy
        root = Path(__file__).resolve().parents[1]
        rows = __import__('json').loads((root / 'content/tables/effects.json').read_text())['auraTypes']
        fields = ('type', 'unk2', 'unk4', 'unk6', 'unk8', 'u')
        target = b''.join(struct.pack('<6h', *(row[k] for k in fields)) for row in rows)
        obj = dict(offset=0, length=len(target), section='.data.BTL_AURA_PROJECTILE_TYPES', source='src/btl/battle.c')
        recipe = tabledata.aura_recipe(obj, target, {})
        self.assertEqual(recipe['sources'], {})
        self.assertEqual(fontcopy.aura_table(recipe, 'us', lambda _: self.fail('disc read')), target)
        tabledata.verify([recipe], [obj], [], target, {'us': None})
        self.assertIsNone(tabledata.aura_recipe(obj, b'\xff' * len(target), {}))

    def test_deleted_item_is_empty_without_disc_defaults(self):
        import fontcopy
        from unittest.mock import patch
        root = str(Path(__file__).resolve().parents[1])
        content = {i: row for i, row in fontcopy.item_content(root).items() if i != 3}
        with patch.object(fontcopy, 'item_content', return_value=content):
            data = fontcopy.item_table({'language': 'en', 'size': (max(content) + 1) * 32}, 'us', lambda _: self.fail('disc read'), root)
        self.assertEqual(data[3 * 32:4 * 32], bytes(32))


class RegionalLayoutTests(unittest.TestCase):
    def test_header_payload_comes_from_each_player_without_replacing_linked_address(self):
        def header(size):
            return struct.pack('<8I', 0x316f574d, 1, 0x80010000, size, 48, 0, 0, 0) + b'BTL_REL.BIN\0'.ljust(32, b'\0')
        obj = dict(offset=16, length=64, section='.rodata.header', source='asm/btl/data/header.rodata.s')
        words = [[24, '.BTL', 0x80060000, 0]]
        sources = {'us': {'BTL_REL.BIN': header(100)}, 'eu': {'BTL_REL.BIN': header(120)}}
        target = b'X' * 16 + header(100)
        recipe = tabledata.header_recipe(obj, target[16:], sources, words)
        self.assertIsNotNone(recipe)
        self.assertNotIn([8, 4], recipe['fields'])
        images = {key: types.SimpleNamespace(read=files.__getitem__) for key, files in sources.items()}
        regional = {'us': target, 'eu': b'X' * 16 + header(120)}
        tabledata.verify([recipe], [obj], words, target, images, regional)
        with self.assertRaises(ValueError):
            tabledata.verify([recipe], [obj], words, target, images, {'us': target, 'eu': target})

    def test_ui_coordinates_come_only_from_json(self):
        import fontcopy
        profiles = __import__('json').loads(Path('tools/patcher/ui-sources.json').read_text())['objects']
        for name, profile in profiles.items():
            recipe = dict(ui=name, size=profile['length'], sources={})
            for key, values in profile['values'].items():
                got = fontcopy.ui_table(recipe, key, lambda _: self.fail('disc coordinate read'))
                self.assertEqual(len(got), recipe['size'])
                self.assertEqual(got[:4], struct.pack('<hh', *values[:2]))
            with self.assertRaises(KeyError):
                fontcopy.ui_table(recipe, 'unknown')
        recipe = dict(ui='STATS_VIEW_TEXT', size=72, sources={})
        self.assertEqual(struct.unpack_from('<hBB', fontcopy.ui_table(recipe, 'eu'), 4), (48, 72, 48))
        # The amount box string has the USA columns on every base: a European 13-cell name crop garbled it.
        recipe = dict(ui='AMOUNT_BOX_LAYOUT', size=30, sources={})
        for key in profiles['AMOUNT_BOX_LAYOUT']['values']:
            if key == 'jp1':
                continue
            self.assertEqual(fontcopy.ui_table(recipe, key), fontcopy.ui_table(recipe, 'us'))

    def test_zeros_do_not_supply_nonzero_adjacent_payload(self):
        fixture = TableDataTests()
        target, obj, words, sources, unused = fixture.fixture()
        for key, files in sources.items():
            path = next(iter(files)); raw = bytearray(files[path])
            struct.pack_into('<I', raw, 8, 0x12345678)
            files[path] = bytes(raw)
        recipes = tabledata.prepare([obj], words, target, sources)
        self.assertEqual(recipes[0]['zeros'], [0])
        images = {key: types.SimpleNamespace(read=files.__getitem__) for key, files in sources.items()}
        tabledata.verify(recipes, [obj], words, target, images)
        recipes[0]['zeros'].append(8)
        with self.assertRaisesRegex(ValueError, 'zero words'):
            tabledata.verify(recipes, [obj], words, target, images)




class NaturalMemberTests(unittest.TestCase):
    def test_sized_jump_table_null_is_generated_without_clearing_its_gap(self):
        target = struct.pack('<III', 0x80090000, 0, 0xdeadbeef)
        member = dict(offset=0, length=8, section='.rodata.jtbl', source='asm/main/data/psyq/libspu.rodata.s')
        outer = dict(offset=0, length=12, section='.rodata', source=member['source'], members=[member])
        words = [[0, '.main', 0x80090000, 0]]
        recipes = tabledata.prepare([outer], words, target, {'us': {'MAIN': bytes(12)}})
        self.assertEqual(tabledata.layout(recipes), [[4, 4]])
        tabledata.verify(recipes, [outer], words, target, {'us': types.SimpleNamespace(read=lambda _: bytes(12))})
        changed = copy.deepcopy(outer); changed['members'][0]['length'] = 12
        with self.assertRaisesRegex(ValueError, 'natural'):
            tabledata.verify(recipes, [changed], words, target, {'us': None})

    def test_nested_diagnostic_formats_keep_their_distinct_slots(self):
        import fontcopy
        import json
        rows = json.loads((Path(__file__).parent/'patcher/sdk-messages.json').read_text())['libgs']
        data = b''.join((r['text'].encode()+b'\0').ljust(r['size'], b'\0') for r in rows[1:3])
        obj = dict(offset=0, length=len(data), section='.rodata.diagnostics', source='asm/main/data/psyq/libgs.rodata.s')
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['fields'], [[0, len(data)]])
        self.assertEqual(fontcopy.semantic_table(recipe['generator'], recipe['params']), data)
        corrupted = data[:-1]+b'x'
        self.assertIsNone(tabledata.authored_recipe(obj, corrupted))

    def test_sound_index_builder_passes_current_pointer_evidence_to_generator(self):
        import fontcopy
        limits = fontcopy.semantic_table('sound_index_limits', [])
        target = b''.join(struct.pack('<II', 0x80090000+i*8, 0x80140000+i*8) + limits[i*4:i*4+4]
                          for i in range(4))
        obj = dict(offset=0, length=48, section='.rodata.SOUND_INDEX_FILES', source='src/main/sound.c')
        words = [[i*12+j, '.main', 0x80090000, i*8] for i in range(4) for j in (0, 4)]
        recipes = tabledata.prepare([obj], words, target, {'us': {'MAIN': bytes(48)}})
        self.assertEqual(len(recipes), 1)
        self.assertEqual(recipes[0]['generator'], 'sound_index_limits')
        self.assertEqual(tabledata.tail(recipes, 'us', lambda _: bytes(48)), limits)
        tabledata.verify(recipes, [obj], words, target, {'us': None})
        self.assertEqual(tabledata.prepare([obj], [], target, {'us': {'MAIN': bytes(48)}}), [])

    def test_mmio_constants_require_reviewed_name_and_exact_hardware_value(self):
        obj = dict(offset=0, length=4, section='.data.COMMON_DELAY', source='asm/main/data/psyq/libcd.data.s')
        data = struct.pack('<I', 0x1f801020)
        recipe = tabledata.authored_recipe(obj, data)
        self.assertEqual(recipe['generator'], 'cd_register')
        self.assertIsNone(tabledata.authored_recipe(obj, struct.pack('<I', 0x1f801024)))
        obj['source'] = 'src/arbitrary.c'
        self.assertIsNone(tabledata.authored_recipe(obj, data))


if __name__ == '__main__':
    unittest.main()
