"""Knightmon's brains lesson (digimon routine brains_lesson, patch Add-a-script-routine-that-teaches-the-partner-its-ne):
the main executable's copy of the brains gym's tables picks what TRN_tryLearnMove would, and Knightmon charges its
10000 bits only when the engine taught a technique."""
import ast
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot/district/guard-house.py'
sys.path.insert(0, str(ROOT / 'tools'))


def overlay_pick(techs, weights, special, moves, known):
    """TRN_tryLearnMove (src/trn/trn_reward.c) on the overlay's layout, its roll left out: the technique and weight it
    would roll for (techs: NUM_ELEMENTS rows of 8, weights: 8 rows of 3)."""
    move_id, weight = [-1] * 3, [-1] * 3
    for i in range(3):
        if special[i] == 0xFF:
            continue
        for k in range(8):
            if techs[special[i] * 8 + k] in known:
                continue
            for j in range(16):
                if techs[special[i] * 8 + k] == moves[j]:
                    move_id[i] = techs[special[i] * 8 + k]
                    weight[i] = weights[k][i]
            if move_id[i] != -1 and weight[i] != -1:
                break
    move, best = move_id[0], weight[0]
    if best < weight[1]:
        move, best = move_id[1], weight[1]
    if best < weight[2]:
        move, best = move_id[2], weight[2]
    return move, best


def main_pick(table, special, moves, known, elements):
    """brainLessonMove (src/main/partner.c) on MOD_BRAIN_LEARN: the technique, or 0xff."""
    move, best = 0xFF, 0
    for i in range(3):
        e = special[i]
        if e >= elements:
            continue
        for k in range(8):
            m = table[k * (elements + 3) + e]
            if m in known:
                continue
            if m in moves:
                w = table[k * (elements + 3) + elements + i]
                w = w - 256 if w > 127 else w
                if w > best:
                    best, move = w, m
                break
    return move


class SelectionMatchesBrainsTraining(unittest.TestCase):
    def test_every_species_at_every_step(self):
        import balance
        import species as SP
        bt = json.loads((ROOT / 'content/tables/brain-training.json').read_text())['brainTraining']
        n = len(balance.ELEMENTS)
        techs = bytes(sum((bt['techniques'][e] for e in balance.ELEMENTS), []))
        table = balance.brain_learn_main(bt, 8 * (n + 3))
        self.assertEqual(len(table), 120)
        checked = 0
        for t, s in sorted(SP.load_content(shared=True).items()):
            if 'specialties' not in s or s.get('techniques') is None:
                continue
            special = SP.specialties_from_json(s['specialties'], str(t))
            moves = SP.techniques_from_json(s['techniques'], str(t))
            known = set()
            while True:     # learn what the main executable picks, step by step, until it says nothing is left
                want, best = overlay_pick(techs, bt['weights'], special, moves, known)
                got = main_pick(table, special, moves, known, n)
                self.assertEqual(got, want if best > 0 else 0xFF, f'species {t}, knowing {sorted(known)}')
                checked += 1
                if got == 0xFF:
                    break
                known.add(got)
        self.assertGreater(checked, 300)


def run(result, bits=12000, answer=True, hour=9):
    func = next(n for n in ast.parse(MOD.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'talk'
                and ast.unparse(n.decorator_list[0]) == 'knightmon.on_talk')
    func.decorator_list = []
    spoken, charges, calls, clock, warps = [], [], [], [], []
    engine = NS(arg=None)

    def routine(n):
        calls.append(n)
        engine.arg = result

    raw = NS(call_digimon_routine=routine, store_date=lambda v: clock.append('store'),
             add_minutes_to_date_at=lambda v, m: clock.append(m), advance_to_date_at=lambda v: clock.append('advance'))
    env = dict(say=lambda *pages: spoken.append(pages), ask=lambda **_: answer, bits=bits, clock=NS(hour=hour),
               take=lambda **kw: charges.append(kw['bits']), engine=engine, raw=raw, t=lambda k: k, date_year=105,
               DigimonRoutine=NS(brains_lesson=17), warp=lambda *a, **kw: warps.append((a, kw)))
    exec(compile(ast.Module(body=[func], type_ignores=[]), str(MOD), 'exec'), env)
    env['talk']()
    return spoken, charges, calls, clock, warps


class KnightmonLesson(unittest.TestCase):
    def test_a_lesson_costs_10000_and_one_hour(self):
        spoken, charges, calls, clock, warps = run(37)
        self.assertEqual((charges, calls, clock), ([10000], [17], ['store', 60, 'advance']))
        self.assertEqual(spoken[-1][1], 'knightmon.lesson.learned')
        self.assertEqual(warps, [((359,), {'entry': 0})])

    def test_nothing_left_costs_nothing(self):
        spoken, charges, calls, clock, warps = run(0xFF)
        self.assertEqual((charges, calls, clock, warps), ([], [17], [], []))
        self.assertIn('teach your partner more', spoken[-1][0])

    def test_declining_or_no_bits_never_calls_the_engine(self):
        self.assertEqual(run(37, answer=False)[1:], ([], [], [], []))
        spoken, charges, calls, clock, warps = run(37, bits=9999)
        self.assertEqual((charges, calls, clock), ([], [], []))
        self.assertIn('Ten thousand Bits', spoken[-1][0])


if __name__ == '__main__':
    unittest.main()
