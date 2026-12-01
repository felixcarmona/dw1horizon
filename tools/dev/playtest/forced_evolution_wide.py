#!/usr/bin/env python3
"""Prove DIGIMON routine 15 (`forced_evolution_wide`): a forced evolution into a species past 255.

Per case the partner becomes the starting species with low stats, the target goes in wide register w61, pstat 254 is
set to a marker and the game's own callDigimonRoutine(15) is called from the entry of gameLoop (as
call_function.py does). A case fails unless it ends as expected:

  forced   NEW DIGIMON on: the evolution starts whatever the stats (254 = 1) and the partner becomes the target
  vanilla  NEW DIGIMON off: an imported target is refused (254 = 0) and the species stays

  forced_evolution_wide.py DISC.cue --exe EXE --out DIR [--cases 5:260:forced,5:260:vanilla,...]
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
from tools.dev.playtest.life_loss_evolution import set_stats
from tools.dev.playtest.qol import test_card
from tools.langpatch import elf_symbols

DEFAULT = '5:260:forced,40:302:forced,58:90:forced,5:260:vanilla'
MARKER = 77
PSTATS = 345                                # ScriptState: smth[212], cards[33], triggers[100], then pstats[256]
WREGS = (PSTATS + 256 + 3 & ~3) + 8 * 8     # then the call stack (8 entries of 8 bytes, word aligned) and wregs[64]
P254 = 'SCRIPT_STATE+%d' % (PSTATS + 254)
W61 = 'SCRIPT_STATE+%d' % (WREGS + 2 * 61)


def call_routine(e, routine):
    """callDigimonRoutine(routine), entered from gameLoop's entry and returning to it"""
    loop = e.A('gameLoop'); function = e.A('callDigimonRoutine')
    e.run('lua', f'''
      if FE and FE.bp then FE.bp:remove() end
      FE = {{ phase = 0, saved = 0, done = false }}
      FE.bp = PCSX.addBreakpoint({loop}, 'Exec', 4, 'forced evolution', function()
        local r = PCSX.getRegisters()
        if FE.phase == 1 then
          r.GPR.n.ra = FE.saved; FE.phase = 2; FE.done = true; FE.bp:remove(); FE.bp = nil
        elseif FE.phase == 0 then
          FE.saved = r.GPR.n.ra
          r.GPR.n.a0 = {routine}; r.GPR.n.ra = {loop}; r.pc = {function}; FE.phase = 1
        end
      end)
    ''')
    for _ in range(100):
        if e.run('lua', 'return FE.done').strip() == 'true':
            return
        e.wait(.1)
    raise AssertionError('callDigimonRoutine did not return')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--cases', default=DEFAULT)
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39257)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = EggEmu(a.disc, a.exe, a.port, str(out / 'emu'))
    e.ram_mb = 2
    e.env['EMU_ARGS'] = '-interpreter -debugger'       # the call is made from a breakpoint
    e.out = out
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    results = []
    ok = True
    try:
        e.start(test_card(out))
        error = e.continue_game()
        assert error == 0, f'Continue failed: {error}'
        e.wait(5); assert e.in_control()
        e.run('save', str(out / 'start.state'))
        for case in a.cases.split(','):
            start, target, kind = case.split(':'); start = int(start); target = int(target)
            e.run('load', str(out / 'start.state')); e.run('lua', 'PCSX.resumeEmulator()'); e.wait(1)
            e.poke('MOD_OPT_NEW_DIGIMON', struct.pack('<i', 1))
            evolve(e, start)
            e.poke('MOD_OPT_NEW_DIGIMON', struct.pack('<i', 0 if kind == 'vanilla' else 1))
            set_stats(e, 100)
            e.wait(1)
            e.poke(W61, struct.pack('<H', target))
            e.poke(P254, bytes([MARKER]))
            call_routine(e, 15)
            flag = e.peek(P254, 'B')
            e.wait(40 if flag == 1 else 2)       # the evolution plays out
            to_control(e, 90)
            row = dict(start=start, target=target, kind=kind, p254=flag, species_after=e.peek('PARTNER_ENTITY', 'i'))
            row['ok'] = (flag, row['species_after']) == ((1, target) if kind == 'forced' else (0, start))
            e.run('shot', str(out / f'{start}-{target}-{kind}.png'))
            ok &= row['ok']
            results.append(row)
            print(json.dumps(row), flush=True)
    finally:
        (out / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
        e.stop()
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
