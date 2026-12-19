"""Datamon rewrites the listed species into their recolour, and only those: 1000 Bits, always works, once per life."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot/district/power-station.py'
SPECIES = {int(p.name.split('-')[0]): json.loads(p.read_text()) for p in (ROOT / 'content/species').glob('*.json')}
ROWS = {  # partner: the versions, in the order of the choice
    3: (71, 482), 17: (82,), 31: (96,), 32: (74,), 57: (93,), 122: (251,), 18: (256,), 109: (233,), 5: (483,), 6: (100,),
    11: (87,), 20: (85,), 21: (106,), 22: (105,), 34: (89, 72), 35: (91,), 37: (107,), 53: (232, 487), 234: (222,),
    241: (242,), 58: (489,), 224: (12,), 14: (70,), 41: (90,), 54: (64,), 61: (112,), 62: (484,), 373: (478,),
    191: (485,), 461: (486,),
}


class NamedSpecies:     # Species.X in the source -> the id of the partner species of that name (84 of the others: none)
    def __getattr__(self, name):
        if name == 'WereGarurumon':
            return 62
        found = [i for i, d in SPECIES.items() if d['name'] == name and 'partner' in d]
        assert len(found) == 1, (name, found)
        return found[0]


def run(species, pick=0, bits=5000, answer=True, spent=False, refused=()):
    """the conversation with the engine's routine played: -> what was said, charged and started"""
    tree = ast.parse(MOD.read_text())
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('version', 'rewrite_partner')]
    for func in funcs:
        func.decorator_list = []
    spoken, charges, started, target = [], [], [], [None]

    class Arg:
        value = 0
        def set(self, n): self.value = n
        def __eq__(self, n): return self.value == n

    arg = Arg()

    def routine(_):
        start = arg.value
        if spent:
            arg.value = 2
        elif target[0] in refused:
            arg.value = 0
        else:
            arg.value = 1
            if start:
                started.append(target[0])

    def choose(**options):
        return None if pick is None else list(options)[pick]

    env = dict(partner=NS(species=species), Species=NamedSpecies(), datamon=NS(say=spoken.append), tamer=NS(say=spoken.append),
               t=lambda name: name.removeprefix('datamon.rewrite.'), bits=bits, w61=61, engine=NS(arg=arg), choose=choose,
               raw=NS(call_digimon_routine=routine, set_wreg=lambda reg, n: target.__setitem__(0, n)),
               ask=lambda **_: answer, take=lambda **kw: charges.append(kw['bits']), hide_hud=lambda: None,
               wait=lambda _: None, DigimonRoutine=NS(rewrite=22))
    exec(compile(ast.Module(body=funcs, type_ignores=[]), str(MOD), 'exec'), env)
    env['rewrite_partner']()
    return spoken, charges, started


class DatamonRewrite(unittest.TestCase):
    def test_every_version_is_picked_and_paid(self):
        for species, versions in ROWS.items():
            for pick, want in enumerate(versions):
                spoken, charges, started = run(species, pick)
                self.assertEqual((charges, started), ([1000], [want]), (species, pick))
                self.assertEqual(spoken[-2:], ['success', 'colours'], species)
                self.assertEqual('branch' in spoken, len(versions) > 1, species)

    def test_declining_no_bits_or_leaving_the_choice_costs_nothing(self):
        for species, versions in ROWS.items():
            self.assertEqual(run(species, answer=False)[1:], ([], []), species)
            self.assertEqual(run(species, answer=False)[0][-1], 'decline')
            self.assertEqual(run(species, bits=999), (['intro', 'offer', 'no_bits'], [], []), species)
            if len(versions) > 1:
                self.assertEqual(run(species, pick=None)[1:], ([], []), species)

    def test_once_per_life_for_any_partner(self):
        for species in (*ROWS, 71, 482, 4):
            self.assertEqual(run(species, spent=True), (['intro', 'used'], [], []), species)

    def test_no_other_version(self):
        for species in set(SPECIES) - set(ROWS):
            self.assertEqual(run(species), (['intro', 'none'], [], []), species)

    def test_a_result_the_game_refuses_costs_nothing(self):
        for species, versions in ROWS.items():
            self.assertEqual(run(species, refused=set(versions)), (['intro', 'none'], [], []), species)

    def test_a_refused_second_version_costs_nothing(self):
        for species, versions in ROWS.items():
            if len(versions) > 1:
                spoken, charges, started = run(species, 1, refused={versions[1]})
                self.assertEqual((spoken[-1], charges, started), ('none', [], []), species)

    def test_every_version_is_a_partner_of_the_same_level(self):
        for species, versions in ROWS.items():
            for version in versions:
                self.assertIn('partner', SPECIES[version], version)
                self.assertEqual(SPECIES[version]['level'], SPECIES[species]['level'], version)

    def test_every_language_has_the_lines(self):
        english = json.loads((MOD.parents[1] / 'text/en.json').read_text())
        keys = {k for k in english if k.startswith('datamon.rewrite.')}
        self.assertEqual(len(keys), 18)
        for path in (MOD.parents[1] / 'text').glob('*.json'):
            self.assertLessEqual(keys, set(json.loads(path.read_text())), path.name)


if __name__ == '__main__':
    unittest.main()
