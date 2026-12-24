#!/usr/bin/env python3
"""Tap mode: write a point into the tap block of an 8 MB machine and watch the Tamer walk to it.

python3 tools/dev/playtest/tap_walk.py build/touch.cue --exe build/touch/exe/SLUS_010.32.elf --out OUT [--tap X Y ...]

Boots the card to a field screen with control, writes the block the host (tools/player/tapmove.h) writes, and every
few frames prints the Tamer's world position; screenshots at the start and the end.
"""
import argparse
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from partner_walk import ROOT, WalkTest  # noqa: E402

MAGIC = 0x43545A48
BLOCK = 0x807F0000


class TapTest(WalkTest):
    def __init__(self, args):
        super().__init__(args)
        self.e.env['EMU_ARGS'] = '-interpreter -debugger -8mb'

    def block(self, seq, x, y, down=0, pic_w=320, game=0):
        self.e.run('poke', hex(BLOCK), struct.pack('<IIhhIII', MAGIC, seq, x, y, down, pic_w, game).hex())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('disc')
    ap.add_argument('--exe', required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--port', type=int, default=41195)
    ap.add_argument('--card', default=str(ROOT / 'tools/dev/saves/corpus/20261027-d2796814.mcd'))
    ap.add_argument('--tap', type=int, nargs='+', default=[70, 0], help='X Y pairs, picture pixels from the centre')
    ap.add_argument('--fake-text', action='store_true', help='mark a text box open (TEXTBOX_DATA.usedRows) before the taps: they must be spent, not walk')
    ap.add_argument('--seconds', type=float, default=4)
    args = ap.parse_args()
    t = TapTest(args)
    e = t.e
    e.start(args.card)
    assert e.continue_game() == 0 and e.in_control(), 'boot did not reach control'
    e.run('pause')
    def pos():
        ram = e.ram()
        b = struct.unpack_from('<I', ram, e.A('TAMER_ENTITY') - 0x80000000 + 4)[0] - 0x80000000 + 0x78
        return struct.unpack_from('<3i', ram, b)

    print('start', pos(), 'screen', e.peek('CURRENT_SCREEN', 'B'))
    t.block(1, 0, 0)
    e.run('resume'); time.sleep(.5); e.run('pause')
    print('game flag', struct.unpack_from('<I', e.ram(), BLOCK - 0x80000000 + 20)[0])
    e.run('shot', str(args.out / 'start.png'))
    if args.fake_text:
        e.run('poke', hex(e.A('TEXTBOX_DATA')), struct.pack('<I', 12).hex())
        e.run('resume'); time.sleep(.5); e.run('pause')
        print('game flag with a text box', struct.unpack_from('<I', e.ram(), BLOCK - 0x80000000 + 20)[0])
    seq = 2
    for i in range(0, len(args.tap), 2):
        x, y = args.tap[i:i + 2]
        t.block(seq, x, y); seq += 1
        e.run('resume'); time.sleep(args.seconds); e.run('pause')
        print('tap', x, y, '->', pos())
        e.run('shot', str(args.out / f'tap{i // 2}.png'))
    e.run('stop')


main()
