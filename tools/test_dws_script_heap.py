"""The heap check of what a screen's script loads on top of its MAPHEAD setup (tools/dws/backend.py script_heap_check)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dws import backend as BE                       # noqa: E402
import membudget                                    # noqa: E402

MH = 'sec225:\n    SET_SCRIPT 184, 225\n    LOAD_DIGIMON 402\n    SET_DIGIMON 402, 5, 0\n    END_SECTION\n'


class FakeMembudget:                                # a model costs 100, an instance 10, 300 are free
    HEAP_FOR_NPCS = TRIMMED = 0
    _eval_cond = staticmethod(membudget._eval_cond)

    @staticmethod
    def configure(*a, **k): pass

    @staticmethod
    def path_cost(loads, sets, screen=None): return {'peak': 100 * len(set(loads)) + 10 * len(sets)}

    @staticmethod
    def setup_paths(text, screen, hour=None, with_known=False):
        return [((402,), ((402, 5),), ())] if with_known else [((402,), ((402, 5),))]

    @staticmethod
    def screen_budget(screen, maphead_text=None, **k): return {'available': 300}


def script(*ops):
    return ['sec254:', 'END_SECTION', 'sec51:', *ops, 'END_SECTION']


class ScriptHeap(unittest.TestCase):
    def check(self, lines):
        report = []
        with patch.dict(sys.modules, {'membudget': FakeMembudget}), patch.object(BE, 'NPC_SLOTS', {'max': 8}):
            BE.script_heap_check(MH, {184: lines}, report)
        return report

    def test_the_model_operations_and_branches_are_read_from_the_lowered_scripts(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'script_184.scn.txt').write_text('sec0:\n    IF trigger 5, else b1\n    LOAD_DIGIMON16 289\n'
                                                     '    UNLOAD_ENTITY 6\n    SET_DIGIMON 116, 1, 3\n    "text"\nb1:\n    END_SECTION\n')
            Path(d, 'script_001.scn.txt').write_text('sec0:\n    END_SECTION\n')
            self.assertEqual({184: ['sec0:', 'IF trigger 5, else b1', 'LOAD_DIGIMON16 289', 'UNLOAD_ENTITY 6',
                                    'SET_DIGIMON 116, 1, 3', 'b1:', 'END_SECTION']}, BE.script_ops_of(d))

    def test_without_a_model_archive_a_shortage_is_a_warning(self):
        def short(mh, ops, report): raise BE.BackendError('screen 7: short', None)
        with patch.object(BE, 'script_heap_check', short), patch.dict(os.environ):
            os.environ.pop('DW_MODEL_ARCHIVE', None)
            report = []
            BE.script_heap_estimate('', {}, report)
            self.assertTrue(report[0].startswith('warning: screen 7: short'))
            os.environ['DW_MODEL_ARCHIVE'] = 'x'
            with self.assertRaises(BE.BackendError): BE.script_heap_estimate('', {}, [])

    def test_a_load_past_the_free_heap_fails_the_build(self):
        # the setup holds 110; two more models reach 310 > 300
        with self.assertRaises(BE.BackendError) as e:
            self.check(script('LOAD_DIGIMON 1', 'LOAD_DIGIMON 2'))
        self.assertIn('screen 225', str(e.exception))

    def test_unloading_first_makes_room(self):
        # the setup's model has one user for its load and one for its placement: two unloads free it with its instance
        r = self.check(script('UNLOAD_DIGIMON 402', 'UNLOAD_DIGIMON 402', 'LOAD_DIGIMON 1', 'LOAD_DIGIMON 2'))
        self.assertIn('margin', r[0])

    def test_one_unload_of_a_model_with_two_users_frees_nothing(self):
        with self.assertRaises(BE.BackendError):
            self.check(script('UNLOAD_DIGIMON 402', 'LOAD_DIGIMON 1', 'LOAD_DIGIMON 2'))

    def test_a_placement_of_a_model_that_is_not_loaded_costs_nothing(self):
        self.check(script(*['SET_DIGIMON 5, 0, 0'] * 20, 'LOAD_DIGIMON 1'))      # (twenty placements of it would be 200 more)

    def test_a_branch_not_taken_on_this_setup_is_not_counted(self):
        # the setup settled trigger 7 false: its arm loads nothing here
        lines = script('IF trigger 7, else b9', 'LOAD_DIGIMON 1', 'LOAD_DIGIMON 2', 'b9:')
        with patch.object(FakeMembudget, 'setup_paths', staticmethod(lambda t, s, h=None, w=False: [((402,), ((402, 5),), (('trigger 7', False),))])):
            self.check(lines)
        with self.assertRaises(BE.BackendError):
            self.check(lines)                       # unknown: both arms are walked

    def test_the_entry_section_runs_first_and_its_leaving_frees_the_instances(self):
        lines = ['sec254:', 'UNLOAD_ENTITY 10', 'END_SECTION', 'sec51:', 'LOAD_DIGIMON 1', 'LOAD_DIGIMON 2', 'END_SECTION']
        self.check(lines)                           # 110 - 10 + 200 = 300 fits
        with self.assertRaises(BE.BackendError):
            self.check(lines[3:])                   # without the leaving: 310
