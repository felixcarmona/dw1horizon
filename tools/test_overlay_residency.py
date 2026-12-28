"""tools/overlay_residency_check.py: a training overlay that reaches into another overlay fails (v0.0.13 froze at the
end of a training after loading a save), one that stays in itself and the executable passes; an executable root that
reaches into BTL before it is read fails. tools/xref.py pairs each low half (LO16) with the lui (HI16) of its own symbol,
even when the assembler lists that lui later: pairing it with the last lui read made up references from TRN2 into
TRN."""
import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
import overlay_residency_check as orc  # noqa: E402
import xref  # noqa: E402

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

class Hi16Pairing(unittest.TestCase):
    # TRN2_tickHpTrainingMap99 as linked: the table lists PARTNER_ENTITY's two low halves (addiu a0, a0, -0x748 at
    # 800880b8 and addiu a0, s0, -0x748 at 80088374) before its lui a0, 0x801c (800880ac), behind the lui a0, 0x8009 of
    # a TRN2 table. Joined to that lui, PARTNER_ENTITY (801bf8b8) read as 8008f8b8; in builds where its low half
    # fell in TRN's range beyond TRN2's end, the check failed on TRN_tickSlotMachine.
    TABLE, PARTNER = 7, 9
    WORDS = {0x8008808c: 0x3C048009, 0x80088098: 0x2484DA38, 0x800880b8: 0x2484F8B8, 0x80088374: 0x2604F8B8,
             0x800880ac: 0x3C04801C}
    RELS = [(0x8008808c, TABLE << 8 | 5), (0x80088098, TABLE << 8 | 6), (0x800880b8, PARTNER << 8 | 6),
            (0x80088374, PARTNER << 8 | 6), (0x800880ac, PARTNER << 8 | 5)]

    def addr(self, off):
        his = xref.hi16s(self.RELS, self.WORDS.get)
        sym = next(i >> 8 for o, i in self.RELS if o == off)
        w = self.WORDS[off]
        lo = w & 0xFFFF
        return ((xref.pair_hi16(his, sym, off, w) << 16) + (lo - 0x10000 if lo & 0x8000 else lo)) & 0xFFFFFFFF

    def test_low_half_before_its_lui(self):
        self.assertEqual(self.addr(0x800880b8), 0x801BF8B8)

    def test_far_low_half_with_another_base(self):
        # 80088374 reads through s0, which no lui of PARTNER_ENTITY wrote: the symbol's own lui still gives the half
        self.assertEqual(self.addr(0x80088374), 0x801BF8B8)

    def test_ordered_pair(self):
        self.assertEqual(self.addr(0x80088098), 0x8008DA38)

    def test_symbol_without_lui(self):
        self.assertIsNone(xref.pair_hi16({}, self.PARTNER, 0x800880b8, 0x2484F8B8))


if __name__ == '__main__':
    unittest.main()
