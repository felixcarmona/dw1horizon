#!/usr/bin/env python3
"""WALK AS ROOKIE on the shop and arena screens in the emulator (docs/mods/options.md).

  EMU_PORT=38333 DW_SYMS=EXE tools/dev/playtest/walk_rookie_shops.py DISC.cue OUTDIR [--card CARD.mcd] [--only screens|cup]

From CARD (default the v0.0.6 save of tools/dev/saves/corpus: an Omnimon, whose Rookie is Agumon), the option poked on:
  1. (`--only screens`) every screen that loads the shop overlay (SHOP_MAPS and 216) and the two arenas: the partner is still the Rookie
     some seconds after the arrival;
  2. (`--only cup`) a cup started from the Arena Lobby (208): during the fights the partner is its real form, never the Rookie, and
     back in the lobby it is the Rookie again.
Writes a picture of each and OUTDIR/result.json; exit 1 on a failed check.
"""

from pathlib import Path as _DevPath
import sys as _dev_sys
_DEV_ROOT = str(next(p for p in _DevPath(__file__).resolve().parents if (p / "tools").is_dir()))
_dev_sys.path.insert(0, _DEV_ROOT)
_dev_sys.path.insert(0, str(_DevPath(_DEV_ROOT) / "tools"))
_dev_sys.path.insert(0, str(_DevPath(_DEV_ROOT) / "tools/dev/playtest"))
import argparse, json, os, sys, time
import species_proof as sp
import walk_rookie_line as wl

SHOPS = (0x83, 0x85, 0x86, 0x8d, 0xcf, 0xd3, 0xd7, 0xd8, 0xda)
ARENAS = (0xd0, 0xdf)
LOBBY = 0xd0
OUT = '.'


def cup(check):
    """startTournament, called as packet_tournament.py does; the matches run with GAME_STATE 4 and 5"""
    e = sp.EMU
    e.warp(LOBBY)
    e.in_control()
    e.poke('SCRIPT_STATE+348', bytes([0]))
    gl, st = e.A('gameLoop'), e.A('startTournament')
    e.run('lua', f"""
      CALLT={{phase=0,saved=0}}
      CALLT.bp=PCSX.addBreakpoint({gl},'Exec',4,'calltourn',function()
        local r=PCSX.getRegisters()
        if CALLT.phase==1 then r.GPR.n.ra=CALLT.saved; CALLT.phase=2; CALLT.bp:remove(); return end
        if CALLT.phase==0 then CALLT.saved=r.GPR.n.ra; r.GPR.n.ra={gl}; r.pc={st}; CALLT.phase=1 end
      end)""")
    fights = wrong = 0
    seen, t0 = None, time.time()
    while time.time() - t0 < 1500:
        state, shown = e.peek('GAME_STATE', 'B'), wl.shown()
        if (state, shown) != seen:
            print('  %4ds state %s shown %s' % (time.time() - t0, state, shown), flush=True)
            if state in (4, 5) and (seen is None or seen[0] not in (4, 5)):
                fights += 1
                e.wait(6)
                e.run('shot', os.path.join(OUT, f'fight-{fights}.png'), check=False)
            seen = (state, shown)
        wrong += state in (4, 5) and shown > 0
        if fights and state == 0:
            break
        e.press('CIRCLE' if state in (4, 5) else 'CROSS', 8)
        e.wait(.4)
    check('cup-fights-real', fights and not wrong, fights=fights, wrong=wrong)
    e.warp(LOBBY)   # the arena's script does it after the cup (story/base/zones/libraries/s213)
    e.in_control()
    check('cup-back-in-lobby', wl.settle(wl.AGUMON) == wl.AGUMON, shown=wl.shown(), at=e.peek('CURRENT_SCREEN', 'h'))


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument('disc')
    ap.add_argument('out')
    ap.add_argument('--card', default=wl.CARD)
    ap.add_argument('--only', choices=('screens', 'cup'))
    a = ap.parse_args()
    OUT = a.out
    os.makedirs(a.out, exist_ok=True)
    results = []

    def check(name, ok, **extra):
        results.append(dict(check=name, ok=bool(ok), **extra))
        print('PASS' if ok else 'FAIL', name, extra, flush=True)
        sp.run(sp.E + ['shot', os.path.join(a.out, name + '.png')])

    make = sp.emulator
    if a.only != 'screens':
        def debugger(cue):   # the cup starts from a breakpoint: the (slow) interpreter
            emu = make(cue)
            emu.env['EMU_ARGS'] = '-interpreter -debugger'
            return emu
        sp.emulator = debugger
    if not sp.boot(a.disc, a.card):
        sys.exit('the card never reached the world')
    wl.walk_on()
    check('start', wl.settle(wl.AGUMON) == wl.AGUMON, shown=wl.shown(), partner=sp.partner_type())
    if a.only != 'cup':
        for screen in SHOPS + ARENAS:
            sp.EMU.warp(screen)
            sp.EMU.in_control()
            sp.EMU.wait(4)
            at = sp.EMU.peek('CURRENT_SCREEN', 'h')
            check(f'screen-{screen}', at == screen and wl.shown() == wl.AGUMON, at=at, shown=wl.shown())
    if a.only != 'screens':
        cup(check)
    sp.EMU.stop()
    json.dump(results, open(os.path.join(a.out, 'result.json'), 'w'), indent=2)
    failed = sum(not r['ok'] for r in results)
    print('%d checks, %d failed' % (len(results), failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
