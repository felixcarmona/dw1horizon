"""tools/overlay_residency_check.py: a training overlay that reaches into another overlay fails (v0.0.13 froze at the
end of a training after loading a save), one that stays in itself and the executable passes; an executable root that
reaches into BTL before it is read fails."""
import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
import overlay_residency_check as orc  # noqa: E402

SIZE = {('.main', 'handleBattleStart'): 4, ('.main', 'modCapGain'): 4, ('.TRN', 'TRN_createPostTrainingStatsBox'): 4,
        ('.TRN2', 'TRN2_createPostTrainingStatsBox'): 4, ('.BTL', 'modCapStatsGains'): 4}
BOX = ('.TRN', 'TRN_createPostTrainingStatsBox')
FOREIGN = '8007fc7c BTL:modCapStatsGains|MOV:MOV_RUN_LEVEL_BUFFER_0'


def run(edges, cross):
    def graph(path, out=None):
        if out is not None:
            out.extend(cross)
        return SIZE, {}, edges
    with mock.patch.object(orc, 'graph', graph), mock.patch('builtins.print'):
        return orc.check('x.elf')


class TrainingOverlays(unittest.TestCase):
    def test_call_into_btl_fails(self):
        errors = run({}, [(BOX, 'call', FOREIGN)])
        self.assertEqual(len(errors), 1)
        self.assertIn('TRN:TRN_createPostTrainingStatsBox -> 8007fc7c BTL:modCapStatsGains', errors[0])

    def test_resident_call_passes(self):
        self.assertEqual(run({('.main', 'modCapGain'): {(BOX, 'call')}}, []), [])

    def test_other_overlays_are_not_isolated(self):
        self.assertEqual(run({}, [(('.MENU', 'renderMainMenu'), 'call', '8006a9d0 EVL:renderOptionsMenu')]), [])

    def test_executable_root_into_btl_fails(self):
        errors = run({('.BTL', 'BTL_hasAnimation'): {(('.main', 'handleBattleStart'), 'call')}}, [])
        self.assertEqual(len(errors), 1)
        self.assertIn('handleBattleStart -> BTL:BTL_hasAnimation', errors[0])


class Ratchet(unittest.TestCase):
    """A reference that is not in the known list fails: a new executable function that touches the overlay area (v0.0.13
    handleBattleStart), a new overlay-to-overlay reference (v0.0.13 TRN), a new static only an overlay writes (v0.0.10
    EVL_cancelPhase)."""
    KNOWN = {'main modCapGain': '', 'cross EVL modOptHelpRender': '', 'static EVL_cancelPhase': ''}

    def run_known(self, edges, cross, kind=None):
        def graph(path, out=None):
            if out is not None:
                out.extend(cross)
            return SIZE, kind or {}, edges
        with mock.patch.object(orc, 'graph', graph), mock.patch('builtins.print'):
            return [e for e in orc.check('x.elf', self.KNOWN) if 'new reference' in e]

    def test_known_main_reference_passes(self):
        self.assertEqual(self.run_known({('?overlay', '8005c0fc BTL:f'): {(('.main', 'modCapGain'), 'call')}}, []), [])

    def test_new_main_reference_fails(self):
        errors = self.run_known({('.BTL', 'BTL_hasAnimation'): {(('.main', 'handleBattleStart2'), 'call')}}, [])
        self.assertEqual(len(errors), 1)
        self.assertIn('main handleBattleStart2', errors[0])

    def test_new_overlay_to_overlay_reference_fails(self):
        errors = self.run_known({}, [(('.MENU', 'drawThing'), 'call', '80053ec4 EVL:x')])
        self.assertEqual(len(errors), 1)
        self.assertIn('cross MENU drawThing', errors[0])

    def test_known_overlay_to_overlay_reference_passes(self):
        self.assertEqual(self.run_known({}, [(('.EVL', 'modOptHelpRender'), 'call', '80052500 MENU:renderText')]), [])

    def test_new_static_written_only_by_an_overlay_fails(self):
        phase = ('.main', 'EVL_cancelPhase2')
        errors = self.run_known({phase: {(('.EVL', 'EVL_tick'), 'gpw')}}, [], {phase: 'data'})
        self.assertEqual(len(errors), 1)
        self.assertIn('static EVL_cancelPhase2', errors[0])

    def test_static_the_executable_also_touches_or_only_reads_passes(self):
        a, b = ('.main', 'SHARED'), ('.main', 'TABLE')
        edges = {a: {(('.EVL', 'f'), 'gpw'), (('.main', 'g'), 'gp')}, b: {(('.EVL', 'f'), 'gp')}}
        self.assertEqual(self.run_known(edges, [], {a: 'data', b: 'data'}), [])

    def test_compiler_suffixes_are_not_part_of_the_name(self):
        self.assertEqual(orc.stem('bumped.16'), 'bumped')
        self.assertEqual(orc.stem('modX.constprop.0'), 'modX')
        self.assertEqual(orc.stem('?80114b78'), '?literal')


if __name__ == '__main__':
    unittest.main()
