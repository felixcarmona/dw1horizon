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
