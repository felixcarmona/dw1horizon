"""City roster invariants and the compiled-story drift gate."""
from collections import Counter
import json
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest.mock import patch

from tools import city_residents as city
from tools.dws import bytecode


class CityResidents(unittest.TestCase):
    def test_owned_roster(self):
        rows = city.residents()
        species = {s['id']: s for p in (city.ROOT / 'content/species').glob('*.json')
                   for s in [json.loads(p.read_text())]}
        self.assertEqual([sum(species[r['id']]['level'] == lv for r in rows)
                          for lv in ('rookie', 'champion', 'ultimate')], [9, 29, 15])      # 2026-12-26: the 19 recruits of Horizon left the roster (content reset); 2026-12-27 Mummymon joined; 2026-12-28 Tortomon
        def points(i, new_digimon=True):
            level = species[i]['level']
            if not new_digimon:
                level = species[i].get('off', {}).get('level', level)
            return 1 if i in (11, 39, 53) else city.LEVELS[level] - 2
        self.assertEqual(sum(points(r['id']) for r in rows), 109)
        original = [r for r in rows if r['id'] < 59]
        self.assertEqual((len(original), sum(points(r['id']) for r in original)), (50, 101))        # and Myotismon, the original recruit, makes 51 and 104
        self.assertEqual(sum(points(r['id'], new_digimon=False) for r in original), 100)
        self.assertEqual({r['id'] for r in rows if r['hidden']}, {6, 7, 12})

    def test_only_the_two_kept_high_residents_can_repeat(self):
        species = {s['id']: s for p in (city.ROOT / 'content/species').glob('*.json')
                   for s in [json.loads(p.read_text())]}
        name = lambda i: species[i]['name'].replace('-', '')
        # (arcs/challenges: a resident's postgame challenge spot, not a second Digimon)
        unique = {name(r['id']) for r in city.residents() if r['id'] > 58} - {'Myotismon', 'WaruMonzaemon'}
        mod = city.ROOT / 'story/mods/what-the-island-forgot'
        placed = Counter()
        for path in mod.rglob('*.py'):
            folder = path.relative_to(mod).parts[0]
            if folder not in ('city', 'district', 'maps', 'test') and path.relative_to(mod).parts[:2] != ('arcs', 'challenges'):
                # a resident's own post-game challenger copy (when=new_challenger == CH_...) is that spot too
                # (the Kennel's `trapped` Bearmon is the same one before its keeper is beaten: never both at once)
                text = '\n'.join(l for l in path.read_text().splitlines()
                                 if 'when=new_challenger ==' not in l and not l.startswith('trapped = '))
                # (a file counts a species once: Tortomon's lake file places him at three points, one site)
                placed.update(set(re.findall(r'\.npc\(Species\.(\w+)', text)))
                placed.update(re.findall(r'take_over\(.*species=Species\.(\w+)', text))
            elif path.relative_to(mod).parts[:2] == ('arcs', 'challenges'):
                # (a recruit that shares a slot with the challenger's NPC, Mummymon's at the cemetery: a spot of his own)
                placed.update(re.findall(r'\.npc\(Species\.(\w+)[^\n]*shares=True', path.read_text()))
        for maps in (city.ROOT / 'content/maps').glob('*.json'):
            for row in json.loads(maps.read_text()).get('digimon', ()):
                if row.get('type') in species:
                    placed[name(row['type'])] += 1
        self.assertEqual({n: placed[n] for n in unique if placed[n] != 1}, {})

    def test_recruit_sites_stand_still(self):
        mod = city.ROOT / 'story/mods/what-the-island-forgot'
        paths = list((mod / 'arcs/residents').glob('*.py'))
        sites = [m[0] for p in paths for m in re.findall(r'\.npc\(Species\.(\w+)[^\n]*(?:\n[^\n]*)?when=not recruited\(Species\.\w+\)()', p.read_text())
                 if 'still=True' not in p.read_text()]
        self.assertEqual(sites, [])

    def test_scan_decodes_instructions(self):
        source = '.section 5 start\nstart:\n SET_TRIGGER 268\n UNSET_TRIGGER 290\n SET_TRIGGER 33009\n UNSET_TRIGGER 33041\n SET_TRIGGER 312\n SET_TRIGGER 33792\n END_SCRIPT\n .byte 0x19\n'
        script = bytecode.assemble_script(source, 'fixture')[0]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'MAPHEAD.SCN'
            path.write_bytes(script)
            self.assertEqual(city.compiled_recruits(path), {68, 241})

    def test_missing_or_new_resident_fails(self):
        ids = {r['id'] for r in city.residents()}
        with patch.object(city, 'compiled_recruits', return_value=ids):
            self.assertEqual(city.verify(['compiled']), 53)
        for bad in (ids - {66}, ids | {59}):
            with patch.object(city, 'compiled_recruits', return_value=bad):
                with self.assertRaisesRegex(ValueError, 'disagrees'):
                    city.verify(['compiled'])

    def test_otamamon_is_a_story_flag(self):
        ids = {r['id'] for r in city.residents()}
        self.assertNotIn(109, ids)
        self.assertFalse(city.membership_bits()[109 // 8] & (1 << (109 % 8)))
        with patch.object(city, 'compiled_recruits', return_value=ids | {109}):
            self.assertEqual(city.verify(['compiled']), 53)

    def test_original_pass_ignores_legacy_enemy_flags(self):
        ids = {r['id'] for r in city.residents() if r['id'] < 59}
        with patch.object(city, 'compiled_recruits', return_value=ids | {74, 83, 88, 100, 101, 105}):
            self.assertEqual(city.verify(['original'], original=True), 50)
            with self.assertRaisesRegex(ValueError, 'disagrees'):
                city.verify(['original'])
        with patch.object(city, 'compiled_recruits', return_value=ids - {3}):
            with self.assertRaisesRegex(ValueError, 'unreachable'):
                city.verify(['original'], original=True)

    def test_out_of_range_listed_id_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'roster.json'
            path.write_text('[{"id":1024,"hidden":false}]')
            with patch.object(city, 'ROSTER', path):
                with self.assertRaisesRegex(ValueError, 'below 1024'):
                    city.residents()

    def test_sparse_high_roster_header_and_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'roster.json'
            path.write_text(json.dumps([{'id': i, 'hidden': False} for i in (294, 112, 241, 273, 290)]))
            with patch.object(city, 'ROSTER', path):
                self.assertEqual({r['id'] for r in city.residents()}, {112, 241, 273, 290, 294})
                self.assertEqual(city.membership_bits(), bytes(14))
                self.assertIn('EXTRA_COUNT 5', city.extra_header())
                self.assertIn('{112, 241, 273, 290, 294}', city.extra_header())
            for ids in ((241, 241), (-1,), (1023,)):
                path.write_text(json.dumps([{'id': i, 'hidden': False} for i in ids]))
                with patch.object(city, 'ROSTER', path), self.assertRaisesRegex(ValueError, 'unique, defined'):
                    city.residents()

    def test_prosperity_overflow_fails(self):
        # (2026-12-26: the 51 residents of the roster cannot reach the saved byte any more: the 70 highest species do)
        high = sorted((-city.LEVELS[s['level']], s['id']) for p in (city.ROOT / 'content/species').glob('*.json')
                      for s in [json.loads(p.read_text())] if s['level'] in ('ultimate', 'mega') and s['id'] < 1024)
        megas = [i for _, i in high[:70]]
        self.assertEqual(len(megas), 70)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'roster.json'
            path.write_text(json.dumps([{'id': i, 'hidden': False} for i in megas]))
            with patch.object(city, 'ROSTER', path), self.assertRaisesRegex(ValueError, 'exceeds'):
                city.residents()


if __name__ == '__main__':
    unittest.main()
