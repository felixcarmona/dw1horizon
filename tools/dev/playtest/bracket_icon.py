#!/usr/bin/env python3
"""Screenshots of the tournament bracket with the partner poked to a given type (the bracket icon of type 64).

  xvfb-run -a python3 tools/dev/playtest/bracket_icon.py DISC --exe EXE --out DIR --type 64 [--cup 0] [--shots 12]

Boots the release corpus card, warps to the Arena Lobby, pokes the partner's type, starts the tournament as
call_tournament.py does and takes a screenshot every few seconds while the intro and the bracket run, tagging
each with how many times STD_renderBracketDigimon has been called. Read the shots to find the bracket; at the end it
prints PARTICIPANT_TYPES and STD_PLAYER_SLOT (the slot is random: the partner's icon is the one in that position, left
to right).
"""
import argparse
import os
import subprocess
import sys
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
    p.add_argument('--port', type=int, default=39830)
    p.add_argument('--type', type=int, required=True)
    p.add_argument('--cup', type=int, default=0)
    p.add_argument('--shots', type=int, default=12)
    p.add_argument('--syms', default='disc-bracket-icon', help='the build whose symbols the poke uses (build/NAME/exe)')
    p.add_argument('--every', type=float, default=5)
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    e = ProofEmu(a.disc, a.exe, a.port, str(out / 'emu'))
    e.env['EMU_ARGS'] = '-interpreter -debugger'
    for name, (addr, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, addr)
    try:
        e.start(test_card(out, 0))
        assert e.continue_game() == 0, 'Continue failed'
        e.wait(1)
        assert e.warp(208, 0), 'Arena Lobby did not load'
        e.wait(2)
        e.run('lua', f"""
          RB=0
          if NB then for _,b in ipairs(NB) do b:remove() end end
          NB={{}}
          NB[1]=PCSX.addBreakpoint({e.A('STD_renderBracketDigimon')},'Exec',4,'nb1',function() RB=RB+1 end)
          return 'ok'""")
        e.poke('SCRIPT_STATE+348', bytes([a.cup]))
        # the partner's type: PARTNER_ENTITY.digimonEntity.entity.type (u16); the bracket reads it through ENTITY_TABLE[1]
        env = dict(os.environ, EMU_PORT=str(a.port), DW_SYMS=a.syms)
        r = subprocess.run([sys.executable, str(ROOT / 'tools/dev/memory_inspector.py'), 'set',
                            f'PARTNER_ENTITY.digimonEntity.entity.type={a.type}'],
                           cwd=ROOT, env=env, capture_output=True, text=True)
        print('poke type:', r.stdout.strip(), r.stderr.strip()[:300], flush=True)
        gl, st = e.A('gameLoop'), e.A('startTournament')
        e.run('lua', f"""
          CALLT={{phase=0,saved=0}}
          CALLT.bp=PCSX.addBreakpoint({gl},'Exec',4,'calltourn',function()
            local r=PCSX.getRegisters()
            if CALLT.phase==1 then r.GPR.n.ra=CALLT.saved; CALLT.phase=2; CALLT.bp:remove(); return end
            if CALLT.phase==0 then CALLT.saved=r.GPR.n.ra; r.GPR.n.ra={gl}; r.pc={st}; CALLT.phase=1 end
          end)""")
        for n in range(a.shots):
            e.wait(a.every)
            rb = e.run('lua', 'return RB').strip()
            e.run('shot', str(out / f't{a.type}-{n:02d}-rb{rb}.png'))
            print('shot', n, 'renderBracketDigimon calls', rb, flush=True)
            if n % 3 == 2:
                e.press('CONFIRM', 8)
        ram = e.ram()
        for sym, fmt in (('PARTICIPANT_TYPES', '8H'), ('STD_PLAYER_SLOT', 'B'), ('STD_PORTRAIT_TILE', '8i'),
                         ('STD_PORTRAIT_ROW', '8i')):
            if e.has(sym):
                print(sym, e.peek(sym, fmt, ram), flush=True)
        print('DONE', flush=True)
    except BaseException:
        e.run('shot', str(out / f't{a.type}-failure.png'), check=False)
        raise
    finally:
        e.stop()


if __name__ == '__main__':
    main()
