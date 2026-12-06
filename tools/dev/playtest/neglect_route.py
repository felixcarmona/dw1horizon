#!/usr/bin/env python3
"""Prove the Rookie -> Numemon sewer sleep in the emulator, on the built disc.

Per Rookie and case, the partner becomes that Rookie through the game's own evolution, gets the case's care values, and
the game's own code picks the target:

  sewer      sleeps (partnerSetState 3, the Sleep command) on screen 220: the wake rule (50 %) gives Numemon; up to --tries nights
  offscreen  the same nights anywhere else with a cared Rookie that has fought: never Numemon

  neglect_route.py DISC.cue --exe EXE --out DIR [--rookies 4,5,...] [--cases sewer,offscreen] [--tries 12]
"""
import argparse
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.playtest.eggs import EggEmu, evolve, to_control
from tools.dev.playtest.qol import test_card
from tools.dev.playtest.training_evolution import call
from tools.langpatch import elf_symbols
import evo_graph

NUMEMON = 11
SEWER = 220
CASES = ('sewer', 'offscreen')
BEST = tuple(f'partner.stats.{n}=999' for n in ('off', 'def', 'speed', 'brain')) + ('partner.stats.hp=9999', 'partner.stats.mp=9999')


def species(e):
    return e.peek('PARTNER_ENTITY', 'i')


def settle(e, sp, wait):
    """the partner leaves its evolution (or never starts one) and the game is in control again"""
    after = sp
    for _ in range(int(wait * 2)):
        e.wait(.5)
        after = species(e)
        if after != sp:
            break
    to_control(e, 90)
    return species(e)


def care(e, battles, discipline, happiness, timer, condition=0):
    e.gs('set', *BEST, 'partner.para.virusBar=0', 'partner.para.foodLevel=100', f'partner.para.condition={condition}',
         'partner.para.careMistakes=0', f'partner.para.battles={battles}', f'partner.para.discipline={discipline}',
         f'partner.para.happiness={happiness}', f'partner.para.evoTimer={timer}', 'hour=10')
    e.poke('HAS_IMMORTAL_HOUR', b'\0')


def night(e, sp, tries, wait):
    """Sleep (the triangle menu's Sleep command: partnerSetState(3)) up to `tries` nights; the wake rules run when it wakes"""
    for n in range(1, tries + 1):
        call(e, 'partnerSetState', 3)
        e.run('resume')
        slept = False
        for _ in range(int(wait * 2)):
            e.wait(.5)
            state = e.peek('PARTNER_STATE', 'b')
            slept |= state == 3
            if species(e) != sp or (slept and state in (1, 13)):
                break
            e.press('CONFIRM', 8)
        after = settle(e, sp, 20)
        if after != sp:
            return after, n
        e.gs('set', 'hour=10')
    return species(e), tries


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--dat', help='the built DIGI.DAT, to list the Rookies')
    p.add_argument('--rookies', help='species ids, comma separated (default: every Rookie of --dat)')
    p.add_argument('--cases', default=','.join(CASES))
    p.add_argument('--tries', type=int, default=12, help='nights the sewer case may take (the wake rule is 50 %%)')
    p.add_argument('--wait', type=float, default=60, help='seconds a case may take to evolve')
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39261)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    if a.rookies:
        rookies = [int(x) for x in a.rookies.split(',')]
    else:
        g = evo_graph.graph(a.dat)
        rookies = sorted(t for t, x in g.items() if x['level'] == 'rookie')
    e = EggEmu(a.disc, a.exe, a.port, str(out / 'emu'))
    e.ram_mb = 2
    e.env['EMU_ARGS'] = '-interpreter -debugger'
    e.out = out
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    results, ok = [], True
    try:
        e.start(test_card(out))
        assert e.continue_game() == 0, 'Continue failed'
        e.wait(5); assert e.in_control()
        e.run('save', str(out / 'start.state'))
        for sp in rookies:
            for kind in a.cases.split(','):
                row = dict(rookie=sp, case=kind)
                try:
                    e.run('load', str(out / 'start.state')); e.run('lua', 'PCSX.resumeEmulator()'); e.wait(1)
                    evolve(e, sp)
                    e.start_species = sp
                    want = kind in ('sewer',)           # Numemon expected, else anything but
                    if kind == 'sewer':
                        assert e.warp(SEWER), 'no warp to the sewer'
                        care(e, 5, 100, 100, 30); after, row['nights'] = night(e, sp, a.tries, a.wait)
                    elif kind == 'offscreen':
                        care(e, 5, 100, 100, 30); after, row['nights'] = night(e, sp, a.tries, a.wait)
                    row['species_after'] = after
                    row['ok'] = (after == NUMEMON) if want else (after != NUMEMON)
                except Exception as error:          # one Rookie that cannot be set up must not hide the rest
                    row.update(ok=False, error=str(error))
                ok &= row['ok']
                results.append(row)
                print(json.dumps(row), flush=True)
    finally:
        (out / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
        e.stop()
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
