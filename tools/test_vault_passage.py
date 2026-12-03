"""The statue room's band (97, step 1) is the only way on to the rest of the Ice Sanctuary (BlueMeramon, the gym):
the descent to the Vault may be offered, but never again once answered, or the Sanctuary is lost behind it."""
import ast
from pathlib import Path
import unittest

ARCS = Path(__file__).resolve().parent.parent / 'story/mods/what-the-island-forgot/arcs/vault'


def step1_handlers():
    tree = ast.parse((ARCS / 'statue-room.py').read_text())
    out = {}
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            for dec in fn.decorator_list:
                if isinstance(dec, ast.Call) and ast.unparse(dec.func) == 'sanctuary.on_step' \
                        and ast.unparse(dec.args[0]) == '1':
                    when = next((ast.unparse(k.value) for k in dec.keywords if k.arg == 'when'), 'True')
                    out[fn.name] = (when, ast.unparse(fn))
    return out


class VaultPassage(unittest.TestCase):
    def test_descent_is_offered_once_and_leaves_the_way_open(self):
        h = step1_handlers()
        when, body = h['the_voice_below']
        self.assertIn('not vault_kept', when)
        self.assertNotIn('vault_kept.clear', body, 'asking again on every crossing closes the Sanctuary')

    def test_melted_wall_lets_the_tamer_pass_after_the_thaw(self):
        when, _ = step1_handlers()['to_the_door']
        self.assertIn('not thaw_told', when)

    def test_declining_at_the_wall_records_the_answer(self):
        self.assertIn('vault_kept.set()', (ARCS / 'wall-of-hearts.py').read_text())


ROOT = ARCS.parents[4]


@unittest.skipUnless((ROOT / 'extracted/SCN/DG.SCN').exists(), 'needs extracted/')
class AngemonKeepsTheDoor(unittest.TestCase):
    """After "Stay" Angemon is unrecruited, and the pedestal's awakening (93:5: the statue's talk, and the then=5 of every
    climb back up from 98) recruits whoever is not recruited: it must end at once while Angemon keeps the door."""

    def test_awakening_does_not_run_again_after_stay(self):
        import json, os, sys
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / 'tools'))
        from dws.build import compile_sources
        lock = ROOT / 'story/mods/what-the-island-forgot/save.lock'
        root3 = json.loads(lock.read_text())['flags']['root3']
        real = os.path.exists
        with patch('os.path.exists', side_effect=lambda p: 'what-the-island-forgot-maps' in str(p) or real(p)):
            prog = compile_sources([str(ROOT / 'story/base/zones/ice-sanctuary/s093-97/script.py'), str(ARCS / 'statue-room.py')],
                                   exe='story-state', lock=str(lock))
        sec5 = [e for e in prog.b.scripts[93]['events'] if e[0] == 5]
        guards = [e[2] for e in sec5 if not e[1]]
        self.assertEqual(len(guards), 1, 'the mod guards section 5 ahead of the base awakening')
        code = [l.strip() for l in guards[0]]
        self.assertIn('not trigger 220', code[0])               # Angemon not recruited
        self.assertIn(f'IF trigger {root3},', code[0])          # after "Stay"
        self.assertEqual(code[1], 'END_SECTION')
        self.assertTrue(any(e[1] for e in sec5), 'the base awakening stays for the first recruit')


if __name__ == '__main__':
    unittest.main()
