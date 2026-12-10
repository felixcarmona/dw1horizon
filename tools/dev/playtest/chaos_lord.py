#!/usr/bin/env python3
"""Play the post-game Chaos Lord scene on the summit (arcs/postgame/chaos-lord.py) from the three Board Fragments to
the warp home, on 2 MB, with a screenshot every step.

The partner gets high stats so both fights end quickly; --maxed gives it a maxed Mega's instead (1200 / 12000),
to see how hard the two fights are. Nothing else is forced.

  chaos_lord.py DISC.cue --exe EXE --out DIR [--without-fragments] [--new-digimon-off] [--maxed] [--film]
"""
import argparse
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.playtest.qol import test_card
from tools.dev.playtest.analogman_cycle import Run
from tools.langpatch import elf_symbols


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--without-fragments', action='store_true')
    p.add_argument('--new-digimon-off', action='store_true')
    p.add_argument('--maxed', action='store_true')
    p.add_argument('--film', action='store_true', help='five more pictures between button presses, for the fades')
    p.add_argument('--debug', action='store_true')
    p.add_argument('--seconds', type=int, default=900)
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39271)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    log = []
    try:
        e.start(test_card(out))
        error = e.continue_game()
        assert error == 0, f'Continue failed: {error}'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        e.poke('MOD_OPT_NEW_DIGIMON', struct.pack('<i', 0 if a.new_digimon_off else 1))
        e.gs('trigger', '50', '1')       # the game beaten
        Run(e, out).settle('medal')      # its Ending medal box first: a warp with it open leaves a window on the screen
        e.gs('trigger', '256', '1')      # Digitamamon recruited: his summit scene is over
        e.gs('trigger', '202', '0')      # the Analogman cycle's rest: no Koromon, the portal closed (fragment-portal.py)
        e.gs('pstat', '16', '0')
        if not a.without_fragments:
            e.poke('INVENTORY', struct.pack('<30h', 128, 129, 130, *([-1] * 27)) + bytes([1, 1, 1]) + bytes(27)
                   + bytes([128, 129, 130]) + bytes([255] * 27) + bytes([30]))
        stats, health = ((1200,) * 4, 12000) if a.maxed else ((9999, 9999, 999, 999), 30000)
        e.poke('PARTNER_ENTITY+0x38', struct.pack('<4h', *stats))
        e.poke('PARTNER_ENTITY+0x48', struct.pack('<4h', *[health] * 4))
        if not e.warp(225):
            e.run('shot', str(out / 'warp-failed.png'))
            ram = e.ram()
            raise AssertionError({n: e.peek(n, f, ram) for n, f in (('CURRENT_SCREEN', 'h'), ('TAMER_STATE', 'b'), ('TAMER_SUB_STATE', 'b'), ('IS_SCRIPT_PAUSED', 'i'), ('GAME_STATE', 'H'), ('CURRENT_MENU', 'i'))})
        e.wait(3)
        e.run('shot', str(out / '000-arrived.png'))
        assert e.in_control(), 'no control on the summit'      # (arrival boxes first: the trigger needs a free tamer)
        # The step trigger of the summit is the outline of a diamond round the machine: from the arrival side it is met
        # in the middle at z -1450. Put the tamer short of it and walk on.
        e.gs('move', '0', '-1900')
        for _ in range(4):
            e.press('UP', 12)
            e.wait(1)
            if e.peek('IS_SCRIPT_PAUSED', 'i') == 0:
                break
        print('script running', e.peek('IS_SCRIPT_PAUSED', 'i') == 0, e.peek('TAMER_POSITION_DATA+0x78', '3i'), flush=True)
        last, quiet, stuck = None, 0, 0
        for step in range(1, a.seconds):
            ram = e.ram()
            now = (e.peek('CURRENT_SCREEN', 'h', ram), e.peek('GAME_STATE', 'H', ram))
            if now != last:
                log.append(dict(step=step, screen=now[0], game_state=now[1]))
                print(log[-1], flush=True)
                last = now
            if step % 2 == 0:
                e.run('shot', str(out / f'{step:03d}.png'), check=False)
            if now[0] != 225:
                break
            stuck = stuck + 1 if now[1] == 2 else 0
            if a.debug and stuck == 25:
                import collections, urllib.parse
                e.run('save', str(out / 'stuck.state'))
                functions = sorted((v, k) for k, v in e.table.items())
                import bisect
                hits = collections.Counter()
                for _ in range(80):
                    code = urllib.parse.quote('return tostring(PCSX.getRegisters().pc) .. " " .. tostring(PCSX.getRegisters().GPR.n.ra)')
                    pc, ra = (int(float(x)) & 0xffffffff for x in e.api('/api/v1/lua/eval?code=' + code).decode().split())
                    name = lambda v: functions[bisect.bisect_right(functions, (v, '~')) - 1][1] if v >= 0x80000000 else hex(v)
                    hits[(name(pc), name(ra))] += 1
                    e.wait(0.05)
                for k, n in hits.most_common(15):
                    print(n, k, flush=True)
                break
            if now[1] == 1:
                e.press('SQUARE', 12)
            else:
                e.press('CONFIRM', 8)
            if a.film and now[1] == 0:
                for k in range(5):
                    e.wait(0.2)
                    e.run('shot', str(out / f'{step:03d}-{k}.png'), check=False)
            else:
                e.wait(1)
            quiet = quiet + 1
            if (a.without_fragments or a.new_digimon_off) and quiet >= 30:
                break
        e.wait(4)
        e.run('shot', str(out / '999-end.png'))
    finally:
        (out / 'log.json').write_text(json.dumps(log, indent=1) + '\n')
        e.stop()


if __name__ == '__main__':
    main()
