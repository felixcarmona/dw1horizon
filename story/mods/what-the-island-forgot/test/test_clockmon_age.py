"""Clockmon charges its 1000 bits only when the engine aged the partner (digimon routine age_to_evolution_check)."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot/district/the-courtyard.py'


def run(result, bits=1500, answer=True, hour=9):
    func = next(n for n in ast.parse(MOD.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'talk'
                and ast.unparse(n.decorator_list[0]) == 'clockmon.on_talk')
    func.decorator_list = []
    spoken, charges, calls = [], [], []
    engine = NS(arg=None)

    def routine(n):
        calls.append(n)
        engine.arg = result

    env = dict(say=lambda *pages: spoken.append(pages), ask=lambda **_: answer, bits=bits, clock=NS(hour=hour),
               take=lambda **kw: charges.append(kw['bits']), engine=engine, raw=NS(call_digimon_routine=routine),
               DigimonRoutine=NS(age_to_evolution_check=16))
    exec(compile(ast.Module(body=[func], type_ignores=[]), str(MOD), 'exec'), env)
    env['talk']()
    return spoken, charges, calls


class ClockmonAge(unittest.TestCase):
    def test_aged_partner_pays(self):
        spoken, charges, calls = run(1)
        self.assertEqual((charges, calls), ([1000], [16]))
        self.assertIn('hour has come', spoken[-1][0])

    def test_refusals_cost_nothing(self):
        for result, words in ((0, 'No hour of change'), (2, 'use up the life')):
            with self.subTest(result=result):
                spoken, charges, calls = run(result)
                self.assertEqual((charges, calls), ([], [16]))
                self.assertIn(words, spoken[-1][0])

    def test_declining_or_no_bits_never_calls_the_engine(self):
        self.assertEqual(run(1, answer=False)[1:], ([], []))
        spoken, charges, calls = run(1, bits=999)
        self.assertEqual((charges, calls), ([], []))
        self.assertIn('1000 Bits', spoken[-1][0])


if __name__ == '__main__':
    unittest.main()
