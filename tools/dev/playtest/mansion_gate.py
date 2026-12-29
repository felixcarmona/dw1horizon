#!/usr/bin/env python3
"""Grey Lord's Mansion gate on Overdell Cemetery (screen 35, step 0), original 2 MB RAM, real pad input.

Cases: (a) a non-Virus partner, Myotismon freed and taken away again by the news board
(not recruited, `myotismon_missing` set) enters screen 52; (b) a non-Virus partner who never freed him is refused;
(c) a Virus partner enters. The step tile is reached by walking with the pad from a spot below it.
Usage: mansion_gate.py DISC --exe EXE [--x X --z Z]
"""
import argparse
import json
from pathlib import Path
import socket
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.playtest.birdramon_recruitment import field_card
from tools.langpatch import elf_symbols

CEMETERY, MANSION = 35, 52
MYOTISMON, FREED, MISSING = 66, 128, 356     # species id of the recruit bit, flags 128 and 356
PARTNERS = {'vaccine': 3, 'virus': 11}        # Agumon, Numemon


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True)
    p.add_argument('--port', type=int, default=42177)
    p.add_argument('--out', type=Path, default=Path('build/mansion-gate'))
    p.add_argument('--card', type=Path, default=ROOT / 'tools/dev/saves/corpus/20261027-d2796814.mcd')
    p.add_argument('--only', default='')
    p.add_argument('--x', type=int, default=0); p.add_argument('--z', type=int, default=4000)
    a = p.parse_args()
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(('127.0.0.1', a.port))
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    results = {}; failures = []

    def run_case(name, kind, freed, expect):
        if a.only and not name.startswith(a.only): return
        e = Emu(a.disc, a.exe, a.port, str(out / f'emu-{name}'))
        for sym, (address, _, _) in elf_symbols(a.exe + '.elf').items():
            e.table.setdefault(sym, address)
        e.env['EMU_ARGS'] = '-interpreter -debugger'
        try:
            e.start(field_card(a.card, out / f'{name}.mcd', partner_type=PARTNERS[kind]))
            e.run('lua', f"""BR_MOV=PCSX.addBreakpoint({e.A('playMovie')},'Exec',4,'skip-intro',function()
 PCSX.getRegisters().GPR.n.a1=0
end)""")
            assert e.continue_game() == 0, 'Continue failed'
            e.wait(6); assert e.in_control(), 'no control'
            assert len(e.ram()) == 0x200000, 'needs original 2 MB RAM'
            e.gs('set', 'hour=10', 'gametime_running=0', 'partner.para.condition=0', 'partner.para.foodLevel=100')
            print(e.gs('trigger', str(FREED), str(freed)).strip(), e.gs('trigger', str(MISSING), str(freed)).strip(), flush=True)
            bits = e.A('SPECIES_RECRUITED_BITS') + MYOTISMON // 8       # Myotismon not recruited
            b = e.ram()[bits - 0x80000000]
            e.run('poke', f'{bits:#x}', bytes([b & ~(1 << (MYOTISMON % 8))]).hex())
            assert e.warp(CEMETERY), 'warp failed'
            e.wait(3)
            e.gs('move', str(a.x), str(a.z)); e.wait(1)
            attribute = e.peek('PARTNER_ENTITY', 'I')
            seen = []
            for _ in range(14):                       # walk north with the pad until the step fires or the screen changes
                e.press('UP', 30); e.wait(.4)
                seen.append((e.peek('CURRENT_SCREEN', 'h'), e.peek('TAMER_POSITION_DATA+0x78', '3i')))
                if e.peek('CURRENT_SCREEN', 'h') != CEMETERY: break
            e.wait(4)
            print('read back', e.gs('trigger', str(FREED)).strip(), e.gs('trigger', str(MISSING)).strip(), flush=True)
            screen = e.peek('CURRENT_SCREEN', 'h')
            e.run('shot', str(out / f'{name}.png'))
            ok = (screen == MANSION) == expect
            results[name] = dict(ok=ok, screen=screen, partner_species=PARTNERS[kind], freed=freed, expected_enter=expect, path=seen[-3:])
            print(('PASS ' if ok else 'FAIL ') + name, json.dumps(results[name]), flush=True)
            if not ok: failures.append(name)
        finally:
            e.stop()
        (out / 'result.json').write_text(json.dumps(results, indent=2) + '\n')

    run_case('a-freed-then-taken-non-virus', 'vaccine', 1, True)
    run_case('b-never-freed-non-virus', 'vaccine', 0, False)
    run_case('c-virus', 'virus', 0, True)
    print('FAILED: ' + ', '.join(failures) if failures else 'ALL PASS', flush=True)
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
