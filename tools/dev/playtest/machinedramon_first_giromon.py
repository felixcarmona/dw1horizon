#!/usr/bin/env python3
"""A game beaten before Giromon: the room 160's first Giromon fight must not go on into the rebuilt Machinedramon scene
(arcs/factory/machinedramon.py). That scene needs the room entered with the NPC in it; played right after the fight it
had no model, an instant second fight, and Giromon gone.

  machinedramon_first_giromon.py DISC.cue --exe EXE --out DIR [--port N]
Counts battles on screen 160 (at most the rampage fight; with the second root broken Giromon is a talk) and checks Machinedramon's clock (pstat 29) was not reset.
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
from tools.dev.playtest.analogman_cycle import Run, MACHINE
from tools.langpatch import elf_symbols

GIROMON_BEATEN = 344


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39281)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    r = Run(e, out)
    try:
        e.start(test_card(out))
        assert e.continue_game() == 0, 'Continue failed'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        e.poke('MOD_OPT_NEW_DIGIMON', struct.pack('<i', 1))
        r.partner(True)
        r.trigger(50, 1)
        r.trigger(GIROMON_BEATEN, 0)
        r.pstat(MACHINE, 25)
        r.warp(161)
        r.warp(160)
        e.gs('set', 'partner.para.poopLevel=0')
        r.step_on(2500, 600, ('LEFT', 'UP', 'DOWN'))
        battles, was = 0, False
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        tick = 0
        def step(ram):
            nonlocal battles, was, tick
            fighting = e.peek('GAME_STATE', 'H', ram) in (1, 3)     # 3 is the battle's own state with a model that never loaded
            if fighting:
                r.partner(True)
                for k in range(8):
                    if e.peek(f'NPC_ENTITIES+{k * 104 + 0x4c}', 'h', ram) > 1:
                        e.poke(f'NPC_ENTITIES+{k * 104 + 0x4c}', struct.pack('<h', 1))
            if fighting and not was:
                battles += 1
            was = fighting
            tick += 1
            if tick % 10 == 0:
                print('state', tick, 'script_paused', e.peek('IS_SCRIPT_PAUSED', 'i', ram), 'game', e.peek('GAME_STATE', 'H', ram), 'screen', r.screen(), 'beaten', r.trigger(GIROMON_BEATEN), flush=True)
            return r.trigger(GIROMON_BEATEN) == 1 and not fighting and r.free(ram)
        r.drive('giromon', step, seconds=300)
        r.drive('after', lambda ram: False, seconds=40)
        r.shot('after-scene')
        r.check('Giromon beaten', r.trigger(GIROMON_BEATEN) == 1)
        r.check('no second battle (the rampage fight, if any, is the only one)', battles <= 1, battles)
        r.check("Machinedramon's clock untouched", r.pstat(MACHINE) == 25, r.pstat(MACHINE))
    finally:
        (out / 'results.json').write_text(json.dumps(r.results, indent=1, default=repr) + '\n')
        e.stop()
    bad = [x for x in r.results if not x['ok']]
    print(f'{len(r.results) - len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
