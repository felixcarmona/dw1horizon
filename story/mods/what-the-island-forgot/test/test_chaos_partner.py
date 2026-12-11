"""The Chaos Lords greet a Chaosdramon partner: no fight, a warp out, nothing taken; any other partner still fights them."""
import ast
from pathlib import Path
import unittest

ARCS = Path(__file__).resolve().parents[1] / 'arcs'
SCENES = {   # file: the function that holds the fight
    'postgame/fragment-fortress.py': 'station', 'postgame/fragment-sanctuary.py': 'station',
    'postgame/fragment-basement.py': 'station', 'postgame/chaos-lord.py': 'the_chaos_lord',
    'factory/machinedramon.py': 'machinedramon_rebuilt',
}


def is_chaos_partner(test):
    return (isinstance(test, ast.Compare) and ast.unparse(test.left) == 'partner.species'
            and isinstance(test.ops[0], ast.Eq) and ast.unparse(test.comparators[0]) == 'Species.Chaosdramon')


def calls(nodes):
    return [ast.unparse(n.func) for stmt in nodes for n in ast.walk(stmt) if isinstance(n, ast.Call)]


class ChaosPartner(unittest.TestCase):
    def test_greeting_instead_of_fight(self):
        for rel, name in SCENES.items():
            with self.subTest(rel):
                tree = ast.parse((ARCS / rel).read_text())
                func = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)
                branches = [n for n in ast.walk(func) if isinstance(n, ast.If) and is_chaos_partner(n.test)]
                self.assertEqual(len(branches), 1)
                body = calls(branches[0].body)
                self.assertNotIn('fight', body)
                self.assertIn('warp', body)                       # the scene ends there: the fight below never runs
                self.assertFalse([c for c in body if c.endswith('.set') or c.startswith('take') or c == 'give'])
                self.assertIn('fight', calls(func.body))          # every other partner still meets the fight


if __name__ == '__main__':
    unittest.main()
