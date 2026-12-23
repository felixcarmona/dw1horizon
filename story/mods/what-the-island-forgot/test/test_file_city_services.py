"""Andromon's service, in the Power Station at night, must finish ordinary conversations and remodel the partner as the
Guardromon did (the remodel itself in the dispenser's library, script 219 section 54)."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

from test_guardromon_remodel import SP, Bit

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot/district/power-station.py'
AWAY = ROOT / 'story/mods/what-the-island-forgot/arcs/factory/andromon-power.py'
LIB = ROOT / 'story/mods/what-the-island-forgot/city/andromon-remodel.py'


def function(path, name, decorator=None):
    return next(n for n in ast.parse(path.read_text()).body if isinstance(n, ast.FunctionDef)
                and n.name == name and (decorator is None or ast.unparse(n.decorator_list[0]) == decorator))


class Andromon(unittest.TestCase):
    def conversation(self, species, answer='b', bits=3000, roll=99, recruited=True, spent=False, progress=0, beaten=False, jumps=None, greeted=True, bitset=None, not_now=False):
        bitset = ({0x9021} if greeted else set()) if bitset is None else bitset
        if beaten:
            bitset.add(0x9006)
        service = function(MOD, 'remodel')
        self.assertEqual(ast.unparse(service.decorator_list[0]), 'andromon.on_talk')
        library = function(LIB, 'remodel_partner')
        helpers = [function(LIB, n) for n in ('usual_form', 'special_form', 'change_form')]
        lib_guard = next(k.value for k in library.decorator_list[0].keywords if k.arg == 'when')
        self.assertEqual(ast.unparse(library.decorator_list[0].func), 'lib.section')
        self.assertEqual(library.decorator_list[0].args[0].value, 54)
        spoken, charges, evolutions = [], [], []
        target = []

        class Arg:      # engine.arg: 0 asks, 1 starts; the routine answers 2 once this egg had its remodel, 1 it can
            value = 0
            def set(self, n): self.value = n
            def __eq__(self, n): return self.value == n

        arg = Arg()
        pstats = {162: progress, 139: 4 if not_now else 0}       # card_duel_progress: 0 never opened the dispenser, 1 opened

        class Pstat:
            def __init__(self, n): self.n = n
            def set(self, v): pstats[self.n] = v
            def get(self): return arg.value if self.n == 254 else pstats.get(self.n, 0)     # 254: engine.arg
            def __eq__(self, v): return self.get() == v
            def __ne__(self, v): return self.get() != v

        def routine(_):
            if spent:
                arg.value = 2
            else:
                if arg.value:
                    evolutions.append(target[-1])
                arg.value = 1
        env = dict(partner=NS(species=species), Species=NS(**SP),
                   recruited=lambda _: recruited, bits=bits, say=spoken.append,
                   t7=NS(u0='original city greeting'), t=lambda name: name,
                   text=NS(s162=NS(sec7=NS(u0='original city greeting'))),
                   t5=NS(**{f'u{i}': f'remodel {i}' for i in range(11)}, m0=NS(o0='yes', o1='no')),
                   choose=lambda **_: answer, ask=lambda **_: answer == 'a', take=lambda **kw: charges.append(kw['bits']),
                   random=NS(roll=lambda _: roll), hide_hud=lambda: None, wait=lambda _: None,
                   engine=NS(arg=arg),
                   raw=NS(call_digimon_routine=routine, set_wreg=lambda reg, n: target.append(n)),
                   DigimonRoutine=NS(remodel=18), tamer=NS(say=spoken.append), w61=61,
                   pstat=Pstat, CARD_RIVAL_ANDROMON=0x9006, ANDROMON_GREETED=0x9021, trigger=lambda n: Bit(n, bitset),
                   andromon_lib=NS(say=spoken.append))

        def jump(script, section):
            if (script, section) == (219, 54):      # the remodel, in the library: its own guard, then its talk
                if eval(compile(ast.Expression(lib_guard), str(LIB), 'eval'), env):
                    env['remodel_partner']()
                return
            (jumps if jumps is not None else []).append((script, section, pstats.get(138)))
        env['jump_to_script'] = jump
        service.decorator_list = library.decorator_list = []
        exec(compile(ast.Module(body=[service], type_ignores=[]), str(MOD), 'exec'), env)
        lib_env = dict(env, andromon=env['andromon_lib'])
        for helper in helpers:
            helper.decorator_list = []
        exec(compile(ast.Module(body=helpers + [library], type_ignores=[]), str(LIB), 'exec'), lib_env)
        env['remodel_partner'] = lib_env['remodel_partner']
        env['remodel']()
        return spoken, charges, evolutions

    def test_other_partners_hear_the_greeting_once_then_no_remodel(self):
        for species in (3, 318):  # Agumon and Gallantmon
            with self.subTest(species=species):
                bitset = set()
                self.assertEqual(self.conversation(species, greeted=False, bitset=bitset), (['original city greeting', 'remodel.incompatible'], [], []))
                self.assertEqual(self.conversation(species, bitset=bitset), (['remodel.incompatible'], [], []))

    def test_card_rival_greets_then_offers_its_duel_until_beaten(self):
        # no remodel: the greeting (first talk), the offer (the jump ends the talk), "can't remodel" after "Not now"
        for progress, beaten, offered in ((1, False, True), (1, True, False), (0, False, False)):
            with self.subTest(progress=progress, beaten=beaten):
                jumps, bitset = [], set()
                spoken = self.conversation(3, progress=progress, beaten=beaten, jumps=jumps, greeted=False, bitset=bitset)
                self.assertEqual(spoken, (['original city greeting'] + ([] if offered else ['remodel.incompatible']), [], []))
                self.assertEqual(jumps, [(219, 53, 22)] if offered else [])
                jumps = []
                spoken = self.conversation(3, progress=progress, beaten=beaten, jumps=jumps, bitset=bitset)
                self.assertEqual(spoken, ([] if offered else ['remodel.incompatible'], [], []))
                self.assertEqual(jumps, [(219, 53, 22)] if offered else [])
        jumps = []
        self.assertEqual(self.conversation(3, progress=1, not_now=True, jumps=jumps), (['remodel.incompatible'], [], []))
        self.assertEqual(jumps, [])     # no double offer

    def test_remodelable_partner_is_offered_the_duel_before_the_remodel(self):
        for beaten, not_now, offered in ((False, False, True), (True, False, False), (False, True, False)):
            with self.subTest(beaten=beaten, not_now=not_now):
                jumps = []
                spoken, charges, _ = self.conversation(13, progress=1, beaten=beaten, not_now=not_now, jumps=jumps)
                self.assertEqual(jumps, [(219, 53, 22)] if offered else [])
                self.assertEqual(spoken, [] if offered else ['remodel.fee3000'])
        jumps, bitset = [], set()    # first talk: greeting, then the offer, then (after "Not now") the remodel alone
        self.assertEqual(self.conversation(13, progress=1, greeted=False, bitset=bitset, jumps=jumps)[0], ['original city greeting'])
        self.assertEqual(jumps, [(219, 53, 22)])
        self.assertEqual(self.conversation(13, progress=1, bitset=bitset, not_now=True)[0], ['remodel.fee3000'])

    def test_first_talk_greets_once_then_the_remodel_every_time(self):
        bitset = set()
        self.assertEqual(self.conversation(13, greeted=False, bitset=bitset)[0], ['original city greeting', 'remodel.fee3000'])
        self.assertIn(0x9021, bitset)
        self.assertEqual(self.conversation(13, bitset=bitset)[0], ['remodel.fee3000'])

    def test_mamemon_can_decline_without_payment(self):
        self.assertEqual(self.conversation(13), (['remodel.fee3000'], [], []))

    def test_insufficient_bits_do_not_charge_or_evolve(self):
        self.assertEqual(self.conversation(13, answer='a', bits=2999),
                         (['remodel.fee3000', 'remodel 2'], [], []))

    def test_paid_outcomes_follow_the_guardromon_row(self):
        for roll, target in ((0, 41), (9, 41), (10, 27), (49, 27), (50, None), (99, None)):
            with self.subTest(roll=roll):
                _, charges, evolutions = self.conversation(13, answer='a', roll=roll)
                self.assertEqual(charges, [3000])
                self.assertEqual(evolutions, [] if target is None else [target])

    def test_one_remodel_per_life(self):
        self.assertEqual(self.conversation(13, answer='a', roll=0, spent=True), (['remodel.once'], [], []))


class Whereabouts(unittest.TestCase):
    """Recruited: Factorial Town 157 by day, the Power Station at night, neither on his challenge day, never the top map."""
    def test_day_and_night(self):
        station = next(n for n in ast.parse(MOD.read_text()).body if isinstance(n, ast.Assign) and n.targets[0].id == 'andromon')
        kw = {k.arg: k.value for k in station.value.keywords}
        self.assertEqual(ast.literal_eval(kw['section']), 7)        # the entity the remodel library speaks as
        away = function(AWAY, 'andromon_away')
        self.assertEqual(ast.unparse(away.decorator_list[0]), 'town.on_enter(when=recruited(Species.Andromon))')
        away.decorator_list = []
        for recruited in (False, True):
            for hour in range(24):
                for challenger in (0, 39):
                    left = []
                    env = dict(clock=NS(hour=hour), challenger=challenger, CH_ANDROMON=39, Species=NS(Andromon=40),
                               recruited=lambda _: recruited, andromon=NS(leave=lambda: left.append(1)))
                    exec(compile(ast.Module(body=[away], type_ignores=[]), str(AWAY), 'exec'), env)
                    if recruited:        # the decorator's `when=`
                        env['andromon_away']()
                    at_157 = not left
                    at_360 = eval(compile(ast.Expression(kw['when']), str(MOD), 'eval'), env)
                    with self.subTest(recruited=recruited, hour=hour, challenger=challenger):
                        if not recruited:
                            self.assertEqual((at_157, at_360), (True, False))
                        elif challenger:
                            self.assertEqual((at_157, at_360), (False, False))
                        else:
                            day = 7 <= hour < 19
                            self.assertEqual((at_157, at_360), (day, not day))

    def test_the_top_map_never_places_him(self):
        from test_story import Counter

        class Residents(Counter):
            def __gt__(self, other): return self.value > other

        visit = function(ROOT / 'story/base/maphead/hooks.py', 'L231')
        visit.decorator_list = []
        code = compile(ast.Module(body=[visit], type_ignores=[]), 'city visits', 'exec')
        class Ids(NS):
            def __getattr__(self, name): return name    # any other species the hour places
        ids = Ids(Andromon=40, Andromon160=160, Yuramon=43)
        for hour in range(24):
            spawned = []
            env = dict(Species=ids, clock=NS(hour=hour), date_hour=hour, recruited=lambda species: species == ids.Andromon,
                       greymon_challenge_ready=False, mt_infinity_entrance_found=False,
                       city_resident_met=NS(kokatorimon=True), top_map_residents_placed=Residents(1),
                       random=NS(roll=lambda _: 0), load=lambda _: None, trigger=lambda _: False, pstat=lambda _: 0,
                       spawn=lambda species, **_: spawned.append(species))
            exec(code, env)
            env['L231']()
            with self.subTest(hour=hour):
                self.assertNotIn(ids.Andromon160, spawned)
                self.assertEqual(ids.Yuramon in spawned, 7 <= hour < 19)


if __name__ == '__main__':
    unittest.main()
