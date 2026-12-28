#!/usr/bin/env python3
"""A menu opened and its pages visited, then a quick battle in the field: the chain behind the 0.0.12 quick-battle freeze.

  menu_then_quick_battle.py DISC.cue --exe EXE --out DIR [--port N] [--plant-fault]

QUICK BATTLES reads BTL_REL ahead on a field screen; the menus load their own code (MENU_REL, and the Cards tab's
CARDTAB over it) into the same memory, so a battle that starts after a menu must not trust what was read ahead. The test
turns QUICK BATTLES on, enters the Native Forest and waits until the read ahead is done (MOD_BTL_PRELOAD 2), opens the
triangle menu and visits the Items list and every tab of the Digimon and Player pages (the Player page holds the Cards
tab; tools/dev/saves/tour.py), closes it and, with no new screen in between, plays a wild fight to the end on the
original 2 MB console. A page that never opens, a fight that never starts or ends, or a stopped frame counter is a FAIL
row and exit 1, with the last screenshot in OUT.

--plant-fault shows the test can fail: after the menus it makes the game trust the stale read ahead (the flag says
ready and the stored checksum is the one of the memory as the menus left it), so the battle runs the menu's code as its
own; the run must fail.
"""
import argparse
import json
import os
from pathlib import Path
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.saves import tour as T
from tools.dev.playtest.qol import test_card
from tools.dev.playtest.analogman_cycle import Run
from tools.dev.playtest.ngplus_after_fight import wild_fight, NATIVE_FOREST
from tools.langpatch import elf_symbols


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--plant-fault', action='store_true')
    p.add_argument('--interpreter', action='store_true', help='the CPU interpreter, as --plant-fault runs (a control run)')
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39561)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    r = Run(e, out)
    if a.plant_fault or a.interpreter:
        e.env['EMU_ARGS'] = '-interpreter'
    try:
        e.start(test_card(out))
        error = e.continue_game()
        assert error == 0, f'Continue failed: {error}'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        e.poke('MOD_OPT_QUICK_BATTLE', struct.pack('<i', 1))
        r.warp(NATIVE_FOREST)
        end = time.monotonic() + 60
        while e.peek('MOD_BTL_PRELOAD', 'b') != 2 and time.monotonic() < end:
            e.wait(.3)
        r.check('QUICK BATTLES read the battle code ahead on the screen', e.peek('MOD_BTL_PRELOAD', 'b') == 2,
                e.peek('MOD_BTL_PRELOAD', 'b'))
        rows = []
        T.menus(e, rows, str(out))
        T.close_menus(e)
        for ok, name, why in rows:
            r.check(name, ok, why or None)
        r.check('the screen is the same one (no warp between the menus and the fight)', r.screen() == NATIVE_FOREST, r.screen())
        r.shot('after-menus')
        if a.plant_fault:
            start, end = e.A('btl_START'), e.A('btl_END')
            words = struct.unpack(f'<{(end - start) // 4}I', bytes(e.raw('btl_START', end - start, e.ram())))
            total = 0
            for w in words:
                total = (((total << 1) | (total >> 31)) + w) & 0xffffffff
            e.poke('modBtlPreloadSum', struct.pack('<I', total))
            e.poke('MOD_BTL_PRELOAD', b'\2')
            e.poke('MOD_BTL_PRELOAD_BLOCKED', b'\0')
        before, after = wild_fight(r, warp=False)
        r.check('a wild fight after the menus was played to its end and counted', after > before, (before, after))
        r.check('the game loop runs after the fight', T.alive(e, 3))
    except BaseException as error:
        r.check('the test ran to its end', False, f'{type(error).__name__}: {error}')
        r.shot('failure')
    finally:
        (out / 'results.json').write_text(json.dumps(r.results, indent=1, default=repr) + '\n')
        e.stop()
    bad = [x for x in r.results if not x['ok']]
    print(f'{len(r.results) - len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
