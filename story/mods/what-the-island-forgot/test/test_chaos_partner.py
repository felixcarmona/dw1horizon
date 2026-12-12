"""The Chaos Lords greet a Chaosdramon partner: no fight, a warp out, nothing taken; any other partner still fights them."""
import ast
import hashlib
import json
from pathlib import Path
import unittest

MOD = Path(__file__).resolve().parents[1]
ARCS = MOD / 'arcs'
SPECIES = MOD.parents[2] / 'content/species'
NEO_HEADER = '{color 3}NeoCrimson {color 1}'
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


class ChaosLordFight(unittest.TestCase):
    def setUp(self):
        self.tree = ast.parse((ARCS / 'postgame/chaos-lord.py').read_text())

    def test_boss_sheets(self):
        sheets = {}
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Call) and ast.unparse(n.func) == 'infinity.npc':
                sheets[ast.unparse(n.args[0])] = {k.arg: k.value.value for k in n.keywords if k.arg in
                                                  ('hp', 'mp', 'offense', 'defense', 'speed', 'brain', 'bits')}
        self.assertEqual(sheets['Species.Chaosdramon'], dict(hp=12000, mp=12000, offense=1200, defense=1200, speed=1200,
                                                             brain=1200, bits=0))
        self.assertEqual(sheets['Species.NeoCrimson'], dict(hp=13000, mp=13000, offense=1300, defense=1200, speed=1200,
                                                            brain=1200, bits=0))

    def test_bosses_drop_nothing(self):
        for name in ('289-chaosdramon.json', '402-neocrimson.json'):
            drop = json.loads((SPECIES / name).read_text()).get('drop', {})
            self.assertEqual(drop.get('percent', 0), 0, name)

    def test_neocrimson_named_in_red(self):
        """his lines are the narrator's with a red name row (the engine draws a speaker's own name in yellow)"""
        from tools.dws.text.profiles import header_row
        heads = [n for n in ast.walk(self.tree) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'page'
                 and isinstance(n.args[0], ast.Constant) and n.args[0].value == NEO_HEADER]
        self.assertEqual(len(heads), 2)
        self.assertFalse([n for n in ast.walk(self.tree) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'slot0.say'])
        self.assertTrue(header_row(NEO_HEADER))
        key = 'what-the-island-forgot.' + hashlib.sha1(NEO_HEADER.encode()).hexdigest()[:8]
        for lang in sorted((MOD / 'text').glob('*.json')):
            with self.subTest(lang.name):
                row = json.loads(lang.read_text())[key]
                self.assertTrue(row.startswith('{color 3}') and row.endswith(' {color 1}') and header_row(row), row)


if __name__ == '__main__':
    unittest.main()
