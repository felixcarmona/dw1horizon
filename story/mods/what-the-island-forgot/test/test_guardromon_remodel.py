"""Andromon, in the Power Station, remodels the listed species, and only those: each at its price and odds, once per life."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot/city/andromon-remodel.py'
SP = dict(Nanimon=53, BomberNanimon=232, Thundermon=252, Numemon=11, Geremon=87, Sukamon=39, Raremon=264, Garbagemon=269,
          ExVeemon=194, Garurumon=22, Gururumon=105, Lighdramon=201, Dolphmon=238, Submarimon=202, Mamemon=13, MetalMamemon=27, Giromon=41,
          MasterTyrannomon=124, MetalTyrannomon=260, Etemon=42, MetalEtemon=65, MagnaAngemon=206, Andromon=40, Datamon=294,
          Bulbmon=313, Ninjamon=58, Starmon=243, Tekkamon=90, MegaSeadramon=61, WaruSeadramon=112, Gigadramon=64,
          MetalSeadramon=211, Machinedramon=115, Chaosdramon=289, Tyrannomon=8, Greymon=5, MetalGreymon=224,
          Veedramon=203, VirusGreymon=12, Growlmon=320, WarGrowlmon=326, Leomon=48, GrapLeomon=306, Centarumon=36,
          Assaultmon=310, Angemon=20, Devimon=6, HiAndromon=302, Airdramon=7, Megadramon=54, Agumon=3)
# partner: (fee, usual form, its chance in 100, special form or None): the special form's chance is 10
ROWS = {
    'Nanimon': (3000, 'BomberNanimon', 40, 'Thundermon'), 'Numemon': (3000, 'Raremon', 40, 'Garbagemon'),
    'Geremon': (3000, 'Raremon', 40, 'Garbagemon'), 'Sukamon': (3000, 'Raremon', 40, 'Garbagemon'),
    'Mamemon': (3000, 'MetalMamemon', 40, 'Giromon'), 'ExVeemon': (3000, 'Lighdramon', 50, None), 'Garurumon': (3000, 'Lighdramon', 50, None), 'Gururumon': (3000, 'Lighdramon', 50, None),
    'Dolphmon': (3000, 'Submarimon', 50, None), 'MasterTyrannomon': (3000, 'MetalTyrannomon', 50, None),
    'MagnaAngemon': (3000, 'Andromon', 50, None), 'Datamon': (3000, 'Bulbmon', 50, None),
    'Ninjamon': (5000, 'Starmon', 30, 'Tekkamon'), 'MegaSeadramon': (5000, 'Gigadramon', 30, 'MetalSeadramon'),
    'WaruSeadramon': (5000, 'Gigadramon', 30, 'MetalSeadramon'),
    'Tyrannomon': (10000, 'MetalTyrannomon', 30, None), 'Greymon': (10000, 'MetalGreymon', 30, None),
    'Veedramon': (10000, 'VirusGreymon', 30, None), 'Growlmon': (10000, 'WarGrowlmon', 30, None),
    'Leomon': (10000, 'GrapLeomon', 30, None), 'Centarumon': (10000, 'Assaultmon', 30, None),
    'Angemon': (10000, 'Andromon', 30, None), 'Devimon': (10000, 'Andromon', 30, None),
    'Andromon': (10000, 'HiAndromon', 30, None), 'Etemon': (10000, 'MetalEtemon', 30, None),
    'Airdramon': (10000, 'Megadramon', 20, 'Gigadramon'),
}


class Bit:     # the game's trigger form over a set of the bits that are on: truthy when on, .set() turns it on
    def __init__(self, n, on): self.n, self.on = n, on
    def __bool__(self): return self.n in self.on
    def set(self): self.on.add(self.n)


def run(species, roll, bits=20000, answer=True, spent=False, refused=(), want_jumps=False, greeted=True, bitset=None):
    """the conversation with the engine's routine played: -> what was said, charged and started"""
    tree = ast.parse(MOD.read_text())
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('usual_form', 'special_form', 'change_form', 'remodel_partner')]
    for func in funcs:
        func.decorator_list = []
    jumps = []
    bitset = {0x9021} if greeted and bitset is None else (set() if bitset is None else bitset)
    spoken, charges, started, target = [], [], [], [None]

    class Arg:      # engine.arg: 0 asks, anything else starts; back 2 this egg had its remodel, 1 it can, 0 refused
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
    env = dict(partner=NS(species=SP[species]), Species=NS(**SP), t5=NS(**{f'u{i}': f'u{i}' for i in range(11)}, m0=NS(o0='yes', o1='no')),
               andromon=NS(say=spoken.append), text=NS(s162=NS(sec7=NS(u0='greeting'))), pstat=lambda n: 0,
               trigger=lambda n: Bit(n, bitset), CARD_RIVAL_ANDROMON=0x9006, ANDROMON_GREETED=0x9021, jump_to_script=lambda *a: jumps.append(a),
               t=lambda name: name, bits=bits, say=spoken.append, w61=61,
               tamer=NS(arrived=lambda: None, say=spoken.append),
               raw=NS(entity_walk_to_entity=lambda *_: None, call_digimon_routine=routine,
                      set_wreg=lambda reg, n: target.__setitem__(0, n)),
               ask=lambda **_: answer, take=lambda **kw: charges.append(kw['bits']),
               random=NS(roll=lambda _: roll), hide_hud=lambda: None, wait=lambda _: None,
               engine=NS(arg=arg), DigimonRoutine=NS(remodel=18))
    exec(compile(ast.Module(body=funcs, type_ignores=[]), str(MOD), 'exec'), env)
    env['remodel_partner']()
    return spoken, charges, started


class GuardromonRemodel(unittest.TestCase):
    def test_every_row_at_every_roll(self):
        for name, (fee, usual, chance, special) in ROWS.items():
            for roll in range(100):
                spoken, charges, started = run(name, roll)
                if special and roll < 10:
                    want = [SP[special]]
                elif roll < chance + (10 if special else 0):
                    want = [SP[usual]]
                else:
                    want = []
                self.assertEqual((charges, started), ([fee], want), (name, roll))
                self.assertEqual(spoken[0], f'remodel.fee{fee}', name)

    def test_declining_or_no_bits(self):
        for name, (fee, *_rest) in ROWS.items():
            self.assertEqual(run(name, 0, answer=False)[1:], ([], []), name)
            spoken, charges, started = run(name, 0, bits=fee - 1)
            self.assertEqual((charges, started, spoken[-1]), ([], [], 'u2'), name)

    def test_first_talk_greets_once_then_goes_straight_to_the_remodel(self):
        bitset = set()
        spoken, charges, started = run('Nanimon', 0, greeted=False, bitset=bitset)
        self.assertEqual((spoken[:2], 0x9021 in bitset), (['greeting', 'remodel.fee3000'], True))
        spoken, *_ = run('Nanimon', 0, bitset=bitset)
        self.assertEqual(spoken[0], 'remodel.fee3000')
        self.assertEqual(run('Nanimon', 0, greeted=False)[0].count('greeting'), 1)

    def test_a_partner_with_no_remodel_hears_the_greeting_on_the_first_talk_only(self):
        bitset = set()
        self.assertEqual(run('Agumon', 0, greeted=False, bitset=bitset)[0], ['greeting', 'remodel.incompatible'])
        self.assertIn(0x9021, bitset)
        for _ in range(2):
            self.assertEqual(run('Agumon', 0, bitset=bitset)[0], ['remodel.incompatible'])

    def test_other_partners_are_turned_away(self):
        for name in sorted(set(SP) - set(ROWS)):
            spoken, charges, started = run(name, 0)
            self.assertEqual((spoken, charges, started), (['remodel.incompatible'], [], []), name)

    def test_one_remodel_per_life(self):
        for name in ROWS:
            self.assertEqual(run(name, 0, spent=True), (['remodel.once'], [], []), name)

    def test_a_result_the_game_refuses_costs_nothing(self):
        for name, (fee, usual, chance, special) in ROWS.items():
            self.assertEqual(run(name, 0, refused={SP[usual]}), (['remodel.incompatible'], [], []), name)

    def test_a_refused_special_form_gives_the_usual_one(self):
        for name, (fee, usual, chance, special) in ROWS.items():
            if special:
                self.assertEqual(run(name, 0, refused={SP[special]})[1:], ([fee], [SP[usual]]), name)

    def test_no_result_is_a_stage_down_and_every_species_exists(self):
        import json
        order = ['fresh', 'in-training', 'rookie', 'champion', 'ultimate', 'mega']
        level = {}
        for path in (ROOT / 'content/species').glob('*.json'):
            data = json.loads(path.read_text())
            level[int(path.name.split('-')[0])] = data.get('level')
        for name, (fee, usual, chance, special) in ROWS.items():
            for result in filter(None, (usual, special)):
                self.assertGreaterEqual(order.index(level[SP[result]]), order.index(level[SP[name]]), (name, result))


if __name__ == '__main__':
    unittest.main()
