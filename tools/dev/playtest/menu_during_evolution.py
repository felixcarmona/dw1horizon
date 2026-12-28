#!/usr/bin/env python3
"""The triangle menu pressed during a story evolution, on 2 MB: it must not open, EVL must stay whole, the evolution
must finish and the menu must open afterwards.

  menu_during_evolution.py DISC.cue --exe EXE --out DIR [--port PORT] [--lang 1] [--target 3]

A story evolution (digimon routine 10, CALL_DIGIMON_ROUTINE) leaves the Tamer walking while EVL loads and its scene
waits to start. The menu's MENU read covers EVL's first sector when MENU is longer than its slot (the overlays of a
full-language build are), so a menu opened in those frames overwrote the scene's code and the game froze at its start.
The test boots a corpus card with the language (MOD_LANG order: 0 en, 1 es, ...), starts the evolution, presses
TRIANGLE (and PLAYER, the page that reads MENU) until EVL_initEvoSequence runs, and compares EVL's first sector at the
start of the scene with what the load put there. Exit 1 on failure. Needs a full-language build for the case that broke.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu  # noqa: E402
from tools.dev.playtest.qol import test_card  # noqa: E402
from tools.langpatch import elf_symbols  # noqa: E402

SECTOR = 'local m=PCSX.getMemPtr(); local t=0; for i=0x60000,0x607FF do t=t+m[i] end; return t'


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39640)))
    p.add_argument('--lang', type=int, default=1, help='MOD_LANG index of the language (1 = Spanish)')
    p.add_argument('--target', type=int, default=3, help='species the partner evolves into')
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    e.env['EMU_ARGS'] = '-interpreter -debugger'
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    state = lambda: dict(screen=e.peek('CURRENT_SCREEN', 'h'), tamer=e.peek('TAMER_STATE', 'b'),
                         partner=e.peek('PARTNER_STATE', 'b'), evo=e.peek('EVOLUTION_TARGET', 'h'),
                         menu=e.peek('IS_IN_MENU', 'b'))
    lua = lambda code: e.run('lua', code).strip()
    r = {}
    try:
        e.start(test_card(out, a.lang))
        assert e.continue_game() == 0, 'Continue failed'
        e.wait(2)
        r['language'] = e.peek('MOD_LANG', 'i') if e.has('MOD_LANG') else None
        gl = e.A('gameLoop')
        lua(f"""
          ME={{n=0,load=-1,init=-1,menu=-1,loaded=-1,start=-1,done=false,phase=0}}
          function ME.sum() {SECTOR} end
          ME.c=PCSX.addBreakpoint({gl},'Exec',4,'me-loops',function() ME.n=ME.n+1 end)
          ME.b1=PCSX.addBreakpoint({e.A('tickEvoSequenceLoading')},'Exec',4,'me-load',function()
            if ME.load<0 then ME.load=ME.n; ME.loaded=ME.sum() end end)
          ME.b2=PCSX.addBreakpoint({e.A('EVL_initEvoSequence')},'Exec',4,'me-init',function()
            if ME.init<0 then ME.init=ME.n; ME.start=ME.sum() end end)
          ME.b3=PCSX.addBreakpoint({e.A('loadDynamicLibrary')},'Exec',4,'me-ldl',function()
            local r=PCSX.getRegisters(); if r.GPR.n.a0==17 and ME.menu<0 and ME.init<0 and ME.load>=0 then ME.menu=ME.n end end)
          return true""")
        e.gs('pstat', '254', str(a.target))
        # digimon routine 10 from gameLoop's entry, as a script would call it; the game keeps running
        lua(f"""
          ME.call=PCSX.addBreakpoint({gl},'Exec',4,'me-call',function()
            local r=PCSX.getRegisters()
            if ME.phase==0 then ME.ra=r.GPR.n.ra; r.GPR.n.a0=10; r.GPR.n.ra={gl}; r.pc={e.A('callDigimonRoutine')}; ME.phase=1
            else r.GPR.n.ra=ME.ra; ME.done=true; ME.call:remove() end
          end)
          PCSX.resumeEmulator(); return true""")
        end = time.time() + 60
        while lua('return ME.load') == '-1' and time.time() < end:
            time.sleep(0.05)
        assert lua('return ME.load') != '-1', 'the evolution never started loading EVL'
        opened = False
        while lua('return ME.init') == '-1' and time.time() < end:   # TRIANGLE until it opens or the scene starts
            e.press('TRIANGLE', 3)
            if state()['menu']:
                opened = True
                e.press('RIGHT', 3); e.press('RIGHT', 3); e.press('CONFIRM', 3)   # PLAYER
                break
        e.run('shot', str(out / 'during.png'), check=False)
        done = False
        for i in range(40):
            e.wait(2)
            s = state()
            if s['menu']:
                e.press('CANCEL', 6)
            if s['evo'] == -1 and s['partner'] in (1, 2) and s['tamer'] == 0:
                done = True
                break
        r.update({k: int(lua(f'return ME.{k}')) for k in ('load', 'init', 'menu', 'loaded', 'start')})
        r.update(opened_during=opened, evolution_done=done)
        before = int(lua('return ME.n')); e.wait(3); r['alive'] = int(lua('return ME.n')) > before
        after = False
        if done:
            for _ in range(12):                                         # the normal path: the menu opens now
                e.press('TRIANGLE', 3)
                if state()['menu']:
                    after = True
                    break
            if after:
                e.wait(1.5)                                             # past the box's opening
                e.run('shot', str(out / 'after-menu.png'), check=False)
                for _ in range(8):
                    if not state()['menu']:
                        break
                    e.press('CANCEL', 6); e.wait(0.5)
        r.update(opened_after=after, final=state())
        r['evl_whole'] = r['init'] >= 0 and r['start'] == r['loaded']
        r['ok'] = bool(r['evl_whole'] and done and after and r['alive'] and r['menu'] < 0)
    finally:
        e.run('shot', str(out / 'end.png'), check=False)
        e.stop()
    print(json.dumps(r), flush=True)
    (out / 'result.json').write_text(json.dumps(r, indent=1) + '\n')
    return 0 if r.get('ok') else 1


if __name__ == '__main__':
    sys.exit(main())
