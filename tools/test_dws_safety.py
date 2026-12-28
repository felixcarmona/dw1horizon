#!/usr/bin/env python3
"""Regressions for Python story constructs that used to silently lose information."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))  # tools/ modules resolve under `python -m unittest tools.<name>`
import os
import re
from types import SimpleNamespace
import unittest

from dws.alloc import Allocator
from dws.diag import DwsError
from dws.py import lower as PL
from dws.py.lower import PyError, lower_file


def lower(body):
    return lower_file('/tmp/story-safety.py', src='''from dw import *
room = screen(1)
bug = room.npc(Species.Kunemon, slot=1)
''' + body)[1]


class FunctionArguments(unittest.TestCase):
    def reward(self, call, signature='amount=10'):
        return lower(f'''def reward({signature}):
    give(bits=amount)
@bug.on_talk
def talk():
    {call}
''')

    def test_unknown_keyword_is_not_silently_discarded(self):
        with self.assertRaisesRegex(PyError, 'unexpected keyword.*amunt'):
            self.reward('reward(amunt=999)')

    def test_keyword_cannot_replace_positional_argument(self):
        with self.assertRaisesRegex(PyError, 'multiple values.*amount'):
            self.reward('reward(10, amount=999)')

    def test_duplicate_keyword_is_not_last_writer_wins(self):
        with self.assertRaisesRegex(PyError, 'multiple values.*amount'):
            self.reward('reward(amount=10, amount=999)')

    def test_unsupported_signatures_are_reported_at_definition(self):
        for signature in ('*, amount=10', 'amount, /', '*amount', '**amount'):
            with self.subTest(signature=signature):
                with self.assertRaisesRegex(PyError, 'plain parameters'):
                    self.reward('reward()', signature)

    def test_defaults_and_named_arguments_still_bind(self):
        for call, amount in [('reward()', 10), ('reward(20)', 20), ('reward(amount=30)', 30)]:
            with self.subTest(call=call):
                self.assertIn(f'give_bits({amount});', self.reward(call))


class AllocationHints(unittest.TestCase):
    def test_python_range_hint_uses_provenance_not_folder_name(self):
        for path, mapped in [('/tmp/custom-story-output/decl.dws', True),
                             ('/tmp/py-lowered-handwritten.dws', False)]:
            with self.subTest(path=path):
                path = os.path.abspath(path)
                if mapped: PL.LINEMAP[path] = (path, {1: 1}, '/tmp/source.py')
                try:
                    with self.assertRaises(DwsError) as caught:
                        Allocator().declare('var', 'save', 'test.counter', 21, False,
                                            SimpleNamespace(pos=(path, 1, 1)))
                    self.assertIn('[save]' if mapped else 'use `alias', caught.exception.hint)
                finally:
                    if mapped: PL.LINEMAP.pop(path)


class MatchBranches(unittest.TestCase):
    def test_guards_are_never_silently_dropped(self):
        examples = [
            ('choose(yes="Yes", no="No")', '"yes"', '', ''),
            ('pstat(7)', '0', '', '        case 1 | _:\n            give(bits=200)\n'),
            ('Quest1.stage', 'Quest1.OPEN', 'class Quest1(Quest):\n    OPEN = auto()\n    DONE = auto()\n', ''),
        ]
        for subject, pattern, prefix, suffix in examples:
            with self.subTest(subject=subject):
                with self.assertRaisesRegex(PyError, 'case.*takes no `if`'):
                    lower(prefix + f'''@bug.on_talk
def talk():
    match {subject}:
        case {pattern} if pstat(8) == 1:
            give(bits=100)
''' + suffix)

    def test_duplicate_menu_case_cannot_overwrite_first_branch(self):
        with self.assertRaisesRegex(PyError, 'answered above'):
            lower('''@bug.on_talk
def talk():
    match choose(yes="Yes", no="No"):
        case "yes":
            give(bits=100)
        case "yes":
            give(bits=200)
''')

    def test_distinct_menu_branches_are_preserved(self):
        code = lower('''@bug.on_talk
def talk():
    match choose(yes="Yes", no="No"):
        case "yes":
            give(bits=100)
        case "no" | _:
            give(bits=200)
''')
        self.assertIn('give_bits(100);', code)
        self.assertIn('"No" or cancel', code)
        self.assertIn('give_bits(200);', code)




class NewScreenSpeakers(unittest.TestCase):
    def room(self, declarations):
        return lower_file('/tmp/story-speakers.py', src='from dw import *\n'
                          'room = new_screen(311, map="build/test/VALT02.MAP")\n' + declarations)

    def test_shared_speaker_id_preserves_the_physical_slot(self):
        module, script, _ = self.room(
            'keeper = room.npc(Species.Angemon, slot=0, section=6)\n'
            '@keeper.on_talk\ndef talk():\n    jump_to_script(211, 8)\n')
        self.assertEqual(module.npcs['keeper']['slot'], 0)
        self.assertEqual(module.npcs['keeper']['entity'], 6)
        self.assertIn('npc keeper = 6;', script)
        self.assertIn('jump_to_file(211, 8);', script)

    def test_talk_section_must_be_in_the_npc_range(self):
        for section in (4, 51):
            with self.subTest(section=section), self.assertRaisesRegex(PyError, '5-50'):
                self.room(f'keeper = room.npc(Species.Angemon, slot=0, section={section})\n')

    def test_duplicate_explicit_or_default_speakers_are_rejected(self):
        for declaration in ('slot=1', 'slot=1, section=6'):
            with self.subTest(declaration=declaration), self.assertRaisesRegex(PyError, 'already belongs'):
                self.room('keeper = room.npc(Species.Angemon, slot=0, section=6)\n'
                          f'other = room.npc(Species.Poyomon, {declaration})\n')

    def test_existing_screens_keep_their_speaker_contract(self):
        with self.assertRaisesRegex(PyError, 'only for a new screen'):
            lower_file('/tmp/story-speakers.py', src='from dw import *\n'
                       'room = screen(1)\nkeeper = room.npc(Species.Angemon, slot=0, section=6)\n')


class SharedSlots(unittest.TestCase):
    """`npc(..., slot=k, shares=True, when=...)`: a second NPC in a slot another one holds."""
    MOD = '/tmp/scratch/story/mods/scratch/src/shared.py'
    OWNER = ('from dw import *\nsite = screen(Screen.overdell_cemetery)\n'
             'bakemon = site.npc(Species.Bakemon, at=(250, 1750), range=0, still=True, when=trigger(635))\n')
    TALKS = ('@bakemon.on_talk(when=trigger(635))\ndef a():\n    say("bake")\n'
             '@mummy.on_talk(when=not trigger(635))\ndef b():\n    say("mummy")\n')

    def lowered(self, mummy, talks=TALKS):
        return lower_file(self.MOD, src=self.OWNER + mummy + talks)

    def test_two_presence_rules_one_slot_and_one_talk_chain(self):
        _, script, _ = self.lowered('mummy = site.npc(Species.Mummymon, slot=7, shares=True, when=clock.hour >= 19 and not trigger(635))\n')
        self.assertIn('npc species(37) slot 7 when trigger(635);', script)             # the holder's rule, untouched
        self.assertIn('npc species(334) slot 7 when clock.hour >= 19 and not trigger(635);', script)
        self.assertIn('place(species(334), screen: 35, slot: 7, share: true);', script)  # no .MAP entry of its own
        self.assertEqual(script.count('replace {'), 1)                                   # one section, one replacement
        self.assertLess(script.index('if (trigger(635))'), script.index('if (!trigger(635))'))

    def test_shared_at_moves_the_slot_row_through_scratch_registers(self):
        _, script, _ = self.lowered('mummy = site.npc(Species.Mummymon, slot=7, shares=True, at=(-2169, 343), when=clock.hour >= 19)\n')
        self.assertIn('at: (-2169, 343)', script)

    def test_the_other_holders_base_rules_are_not_touched(self):
        _, script, _ = lower_file(self.MOD, src='from dw import *\nfrom dw.base.file_city_168 import yuramon\n'
                                  'sq = screen(Screen.file_city_168)\n'
                                  'mummy = sq.npc(Species.Mummymon, slot=0, shares=True, when=clock.hour >= 19)\n'
                                  '@yuramon.on_talk(when=trigger(84))\ndef night():\n    return yuramon.base_talk()\n')
        self.assertIn('npc species(334) slot 0 when clock.hour >= 19;', script)
        self.assertNotIn('take_over', script)
        self.assertNotIn('Yuramon', script.split('presence')[1].split('script')[0])      # nothing about the base's NPC in the rules

    def test_needs_when_and_a_slot(self):
        for decl, why in (('mummy = site.npc(Species.Mummymon, slot=7, shares=True)\n', 'when='),
                          ('mummy = site.npc(Species.Mummymon, shares=True, when=trigger(1))\n', 'slot=')):
            with self.subTest(decl=decl), self.assertRaisesRegex(PyError, re.escape(why)):
                self.lowered(decl, talks='')

    def test_without_the_keyword_a_held_slot_is_refused(self):
        with self.assertRaisesRegex(PyError, 'already|slot'):
            self.lowered('mummy = site.npc(Species.Mummymon, slot=7, at=(0, 0), when=trigger(1))\n', talks='')


if __name__ == '__main__':
    unittest.main()
