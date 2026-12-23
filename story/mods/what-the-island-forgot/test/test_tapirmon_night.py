"""Tapirmon sleeps at night; only after a night talk does it stand at Dragon Eye Lake 6 in the day, and a day talk recruits."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot/arcs/residents/tapirmon.py'
TREE = ast.parse(MOD.read_text())


class Flag:
    def __init__(self, on): self.on = on
    def __bool__(self): return self.on
    def set(self): self.on = True


def expr(node):
    return compile(ast.Expression(node), str(MOD), 'eval')


def scene(hour, stirred, recruited=False):
    """Returns (present, spoken, flag after one talk, walked/sent) for one visit."""
    stirred = Flag(stirred)
    spoken, sent = [], []
    env = dict(clock=NS(hour=hour), tapirmon_stirred=stirred, recruited=lambda species: recruited,
               Species=NS(Tapirmon='Tapirmon'), new_challenger=0, CH_TAPIRMON=7, say=lambda *p: spoken.append(p[0]),
               walk_away=lambda *a, **k: sent.append('walk'), send_to_city=lambda **k: sent.append('city'),
               challenge_tapirmon=lambda: spoken.append('challenge'))
    npc = next(n.value for n in ast.walk(TREE) if isinstance(n, ast.Assign) and n.targets[0].id == 'tapirmon')
    present = eval(expr(next(k.value for k in npc.keywords if k.arg == 'when')), env)
    handlers = []
    for fn in (n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.decorator_list):
        deco = fn.decorator_list[0]
        if ast.unparse(deco.func if isinstance(deco, ast.Call) else deco) != 'tapirmon.on_talk': continue
        when = next((k.value for k in getattr(deco, 'keywords', []) if k.arg == 'when'), None)
        handlers.append((fn, True if when is None else eval(expr(when), env)))
    fired = next((fn for fn, ok in handlers if ok), None)
    if present and fired:
        fn = ast.FunctionDef(name=fired.name, args=fired.args, body=fired.body, decorator_list=[], type_params=[])
        ast.fix_missing_locations(fn)
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(MOD), 'exec'), env)
        env[fired.name]()
    return bool(present), spoken, bool(stirred), sent


class TapirmonNight(unittest.TestCase):
    def test_night_before_the_first_talk_it_sleeps_and_stirs(self):
        for hour in (20, 23, 0, 4):
            present, spoken, stirred, sent = scene(hour, False)
            self.assertTrue(present, hour)
            self.assertTrue(spoken[0].startswith('Zzz'), hour)
            self.assertTrue(stirred)
            self.assertEqual(sent, [])

    def test_day_before_a_night_talk_it_is_absent(self):
        for hour in (5, 9, 12, 19):
            self.assertFalse(scene(hour, False)[0], hour)

    def test_day_after_a_night_talk_it_recruits(self):
        for hour in (5, 9, 19):
            present, spoken, stirred, sent = scene(hour, True)
            self.assertTrue(present, hour)
            self.assertTrue(spoken[0].startswith('Mmf?'), hour)
            self.assertEqual(sent, ['walk', 'city'])

    def test_night_after_a_night_talk_it_still_sleeps(self):
        present, spoken, stirred, sent = scene(22, True)
        self.assertTrue(present)
        self.assertTrue(spoken[0].startswith('Zzz'))
        self.assertEqual(sent, [])


if __name__ == '__main__':
    unittest.main()
