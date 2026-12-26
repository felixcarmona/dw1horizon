#!/usr/bin/env python3
"""Myotismon, on File City's top map from 00:00 to 05:00: slot 2 of the twelve screens (content/maps), placed by L231 in
story/base/maphead/hooks.py, and nowhere else (the Arena lobby has no place for him any more)."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[2]


class Myotismon(unittest.TestCase):
    def test_slot_2_of_every_screen_of_the_top_map(self):
        for n in range(2, 14):
            slot = json.loads((ROOT / f'content/maps/TWNA{n:02d}.json').read_text())['digimon'][2]
            with self.subTest(map=n):
                self.assertEqual((slot['species'], slot['at']), ('Myotismon', [1513, -3350]))

    def test_hours_and_conditions(self):
        tree = ast.parse((ROOT / 'story/base/maphead/hooks.py').read_text())
        visit = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'L231')
        rule = [n for n in visit.body if isinstance(n, ast.If) and 'Species.Myotismon' in ast.unparse(n)]
        self.assertEqual(len(rule), 1)
        # after the returns of the Greymon challenge and of the Airdramon ambush (those scenes load a model: the heap has no room
        # for Myotismon too) and before every other: nothing but its own conditions takes it away
        before = visit.body[:visit.body.index(rule[0])]
        returns = [ast.unparse(n.test) for n in before if isinstance(n, ast.If) and 'Return' in ast.dump(n)
                   or isinstance(n, ast.If) and any(isinstance(b, ast.Return) for b in n.body)]
        self.assertEqual(returns, ['greymon_challenge_ready and (not recruited(Species.Greymon))',
                                   'mt_infinity_entrance_found and (not trigger(355))'])
        when = compile(ast.Expression(rule[0].test), 'L231', 'eval')
        for hour in range(24):
            for root2 in (False, True):
                for challenger in (0, 54):
                    with self.subTest(hour=hour, root2=root2, challenger=challenger):
                        env = dict(trigger=lambda n: n == 727 and root2, pstat=lambda n: challenger if n == 15 else 0,
                                   clock=NS(hour=hour))
                        self.assertEqual(bool(eval(when, env)), root2 and hour < 5 and challenger != 54)

    def test_not_in_the_arena_lobby(self):
        self.assertNotIn('Species.Myotismon', (MOD / 'city/arena-lobby.py').read_text())


if __name__ == '__main__':
    unittest.main()
