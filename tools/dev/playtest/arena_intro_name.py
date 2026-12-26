#!/usr/bin/env python3
"""Screenshots of the tournament intro's stats page (the name above the six labels) on a 2 MB or 8 MB boot.

  xvfb-run -a python3 tools/dev/playtest/arena_intro_name.py DISC --exe EXE --out DIR --lang 0 [--name HerculesKabuterimon] [--eight]

Boots a corpus card with the language (MOD_LANG order: 0 en, 1 es, 6 ja, 8 zh-hans ...), warps to the Arena Lobby,
starts the tournament as call_tournament.py does and pauses the emulator on page 1 (the partner) and page 2 (the
opponent) once their numbers have counted up. --name overwrites the name drawn into the text row (the longest
species names). A third shot is taken after CONFIRM, when the page has gone.
"""
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.playtest.qol import ProofEmu, test_card
from tools.langpatch import elf_symbols


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc')
    p.add_argument('--exe', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--port', type=int, default=39820)
    p.add_argument('--lang', type=int, default=0)
    p.add_argument('--name')
    p.add_argument('--eight', action='store_true')
    p.add_argument('--cup', type=int, default=0)
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    e = ProofEmu(a.disc, a.exe, a.port, str(out / 'emu'))
    e.env['EMU_ARGS'] = '-interpreter -debugger' + (' -8mb' if a.eight else '')
    for name, (addr, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, addr)
    tag = f'lang{a.lang}' + (f'-{a.name}' if a.name else '')
    try:
        e.start(test_card(out, a.lang))
        assert e.continue_game() == 0, 'Continue failed'
        e.wait(1)
        assert e.warp(208, 0), 'Arena Lobby did not load'
        e.wait(2)
        ovr = f'"{a.name}"' if a.name else 'nil'
        e.run('lua', f"""
          OVR={ovr}; PAGE=0; CNT=0; PAUSED=0
          if NB then for _,b in ipairs(NB) do b:remove() end end
          NB={{}}
          NB[1]=PCSX.addBreakpoint({e.A('STD_addIntroStats')},'Exec',4,'nb1',function()
            local m=PCSX.getMemPtr()
            if m[{e.A('STD_INTRO_STATS_ACTIVE') % 0x200000}]~=1 then PAGE=PAGE+1; CNT=0 end end)
          NB[2]=PCSX.addBreakpoint({e.A('STD_renderIntroStats')},'Exec',4,'nb2',function()
            CNT=CNT+1; if CNT==110 then PAUSED=PAGE; PCSX.pauseEmulator() end end)
          NB[3]=PCSX.addBreakpoint({e.A('drawString')},'Exec',4,'nb3',function()
            local r=PCSX.getRegisters()
            if OVR and r.GPR.n.a1==0 and r.GPR.n.a2==72 then
              local m=PCSX.getMemPtr(); local p=r.GPR.n.a0 % 0x200000
              for i=1,#OVR do m[p+i-1]=string.byte(OVR,i) end; m[p+#OVR]=0
            end end)
          return 'ok'""")
        e.poke('SCRIPT_STATE+348', bytes([a.cup]))
        gl, st = e.A('gameLoop'), e.A('startTournament')
        e.run('lua', f"""
          CALLT={{phase=0,saved=0}}
          CALLT.bp=PCSX.addBreakpoint({gl},'Exec',4,'calltourn',function()
            local r=PCSX.getRegisters()
            if CALLT.phase==1 then r.GPR.n.ra=CALLT.saved; CALLT.phase=2; CALLT.bp:remove(); return end
            if CALLT.phase==0 then CALLT.saved=r.GPR.n.ra; r.GPR.n.ra={gl}; r.pc={st}; CALLT.phase=1 end
          end)""")
        for page in (1, 2):
            end = time.monotonic() + 600
            while time.monotonic() < end:
                if e.run('lua', 'return PAUSED').strip() == str(page):
                    break
                e.wait(1)
            else:
                raise AssertionError(f'page {page} never reached')
            e.run('shot', str(out / f'{tag}-page{page}.png'))
            print('shot', page, flush=True)
            e.run('resume')
            if page == 1:
                e.run('lua', 'PCSX.resumeEmulator()', check=False)
                e.press('CONFIRM', 8)
                e.wait(2)
                e.run('shot', str(out / f'{tag}-between.png'))
        e.press('CONFIRM', 8)
        e.wait(3)
        e.run('shot', str(out / f'{tag}-after.png'))
        print('PASS', flush=True)
    except BaseException:
        e.run('shot', str(out / f'{tag}-failure.png'), check=False)
        raise
    finally:
        e.stop()


if __name__ == '__main__':
    main()
