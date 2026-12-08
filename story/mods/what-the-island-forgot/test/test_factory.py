"""The healthy sewer conversation must still unlock the original factory inquiry."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

from test_story import Counter

ROOT = Path(__file__).resolve().parents[4]


class Dummy:
    def __getattr__(self, name): return self
    def __call__(self, *args, **kwargs): pass


def handler(path, name, env, decorator=None):
    tree = ast.parse((ROOT / path).read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name
              and (decorator is None or ast.unparse(n.decorator_list[0]).startswith(decorator)))
    fn.decorator_list = []
    exec(compile(ast.Module(body=[fn], type_ignores=[]), path, 'exec'), env)
    return env[name]


class Factory(unittest.TestCase):
    def test_clean_sewer_reaches_andromons_refusal(self):
        # Run the authored talk, then the unchanged base guard and Andromon
        # handlers. No saved progression flags are supplied by the test.
        env = {name: Counter() for name in (
            'sewer_numemon_met', 'guard_shift_change_heard', 'factory_check_refused',
            'factory_permit_required', 'island_history_read', 'factorial_town_reopened',
            'factory_giromon_beaten', 'factory_shut_down')}
        dummy = Dummy()
        env.update(tamer=dummy, partner=dummy, guardromon6=dummy, t5=dummy, t11=dummy,
                   say=dummy, sound=dummy, wait=dummy, anim=dummy,
                   clock=SimpleNamespace(hour=10, minute=0), recruited=lambda _: False,
                   Species=dummy, trigger=lambda _: False)
        env['rookie_hint'] = handler('story/mods/what-the-island-forgot/arcs/factory/sewer-numemon.py',
                                     'rookie_hint', env)
        healthy = handler('story/mods/what-the-island-forgot/arcs/factory/sewer-numemon.py', 'feeling_fine', env)
        guard = handler('story/base/zones/factorial-town/s149-155/script.py', 'talk', env, 'guardromon6.')
        andromon = handler('story/base/zones/factorial-town/s151-157/script.py', 'talk', env)
        healthy()
        self.assertTrue(env['sewer_numemon_met'])
        guard()
        self.assertTrue(env['factory_permit_required'])
        andromon()
        self.assertTrue(env['factory_check_refused'])


class Warped(Exception): pass


class CalmGiromon(unittest.TestCase):
    """With SkullGreymon laid to rest Giromon is calm at 160: it talks, points the way, and still joins at 159."""
    SANE = 'story/mods/what-the-island-forgot/arcs/factory/giromon-sane.py'

    def env(self, recruits=()):
        said = []
        env = {name: Counter() for name in (
            'root2', 'factory_giromon_beaten', 'factory_shut_down', 'factorial_town_reopened', 'island_history_read')}
        dummy = Dummy()
        env.update(tamer=dummy, partner=dummy, giromon=dummy, camera=dummy, narrator=dummy, t5=dummy,
                   sound=dummy, wait=dummy, anim=dummy, turn=dummy, face=dummy, swing_door=dummy,
                   recruited=lambda species: species in recruits, Species=SimpleNamespace(
                       Andromon='Andromon', Numemon='Numemon', Giromon='Giromon', Meramon='Meramon',
                       Tyrannomon='Tyrannomon', Garurumon='Garurumon', Frigimon='Frigimon'),
                   trigger=lambda n: n == 329 and bool(env['factorial_town_reopened']),
                   say=lambda *lines: said.append(lines), said=said)
        return env

    def test_calm_giromon_answers_when_talked_to(self):
        tree = ast.parse((ROOT / self.SANE).read_text())
        talk = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'awake')
        self.assertEqual(ast.unparse(talk.decorator_list[0]),
                         'giromon.on_talk(when=root2 and (not recruited(Species.Giromon)), scene=True)')
        env = self.env()
        env['root2'].set()
        handler(self.SANE, 'in_its_right_mind', env)()
        self.assertTrue(env['factory_giromon_beaten'])
        awake = handler(self.SANE, 'awake', env)
        awake()
        self.assertIn('Andromon', env['said'][-1][0])
        # Andromon's own talk (151:5) still shuts the factory down after the calm scene
        handler('story/base/zones/factorial-town/s151-157/script.py', 'talk', env)()
        self.assertTrue(env['factory_shut_down'])
        awake()
        self.assertTrue(any('cook' in line for line in env['said'][-1]))

    def test_the_door_leads_to_giromons_room_with_a_cook(self):
        def door(env):
            def warp(screen, entry): raise Warped(screen)
            env.update(warp=warp, Screen=SimpleNamespace(factorial_town_159=159, factorial_town_160=160))
            try:
                handler('story/base/zones/factorial-town/s152-158/script.py', 'use1', env, 'town.on_use(1)')()
            except Warped as w:
                return w.args[0]
        env = self.env(recruits=('Meramon',))
        self.assertEqual(door(env), 160)                  # the town has not reopened yet
        env['factorial_town_reopened'].set()
        self.assertEqual(door(env), 159)
        env = self.env()
        env['factorial_town_reopened'].set()
        self.assertEqual(door(env), 160)                  # no cook in the city


if __name__ == '__main__': unittest.main()
