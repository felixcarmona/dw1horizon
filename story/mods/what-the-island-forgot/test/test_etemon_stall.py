#!/usr/bin/env python3
"""Etemon's banana stall on the Digimon Bridge (screen 9, placed by section 9 in story/base/maphead/hooks.py) is empty on the
day he waits in Native Forest 3 as a resident challenger, and stands there on every other day."""
import ast
from pathlib import Path
import unittest

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[2]


class EtemonStall(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / 'story/base/maphead/hooks.py').read_text())
        sec = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'setup'
                   and 'Screen.digimon_bridge_9' in ast.unparse(n.decorator_list))
        self.rule = next(n for n in sec.body if isinstance(n, ast.If) and 'Etemon162' in ast.unparse(n))

    def placed(self, etemon, ninjamon, challenger):
        # evaluate the conditions by hand: outer test, then the inner one
        import types
        S = types.SimpleNamespace(Etemon=types.SimpleNamespace(attr='Etemon'), Ninjamon=types.SimpleNamespace(attr='Ninjamon'))
        env = dict(recruited=lambda sp: {'Etemon': etemon, 'Ninjamon': ninjamon}[sp.attr], Species=S,
                   pstat=lambda n: challenger if n == 15 else 0)
        outer = eval(compile(ast.Expression(self.rule.test), 'b', 'eval'), env)
        if not outer:
            return None
        inner = next(n for n in self.rule.body if isinstance(n, ast.If))
        return bool(eval(compile(ast.Expression(inner.test), 'b', 'eval'), env))

    def test_stall_follows_the_challenger_var(self):
        CH_ETEMON = int(next(l for l in (MOD / 'state.py').read_text().splitlines() if l.startswith('CH_ETEMON =')).split('=')[1])
        self.assertEqual(CH_ETEMON, 40)
        self.assertTrue(self.placed(True, True, 0))
        self.assertTrue(self.placed(True, True, 41))        # another resident is out
        self.assertTrue(self.placed(True, True, CH_ETEMON + 128))   # beaten: back home
        self.assertFalse(self.placed(True, True, CH_ETEMON))        # waiting in the forest: stall empty
        self.assertIsNone(self.placed(False, True, 0))      # the rule is the recruited-both one

    def test_nothing_else_places_etemon_on_the_bridge(self):
        src = ast.unparse(self.rule)
        self.assertEqual(src.count('spawn(Species.Etemon162'), 1)


if __name__ == '__main__':
    unittest.main()
