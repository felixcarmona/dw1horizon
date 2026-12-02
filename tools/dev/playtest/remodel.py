#!/usr/bin/env python3
"""Prove DIGIMON routine 16 (`remodel`): a change of form and nothing more, once per egg.

Per case the partner becomes the starting species with known stats and lifetime, the target goes in wide register w61
and the game's own callDigimonRoutine(16) is called from the entry of gameLoop (as forced_evolution_wide.py does):

  1. asked (pstat 254 = 0): it answers 1 and nothing starts
  2. started (254 = 1): it answers 1, the partner becomes the target with the same six stats and the same lifetime
  3. asked again: it answers 2 (this egg had its remodel); started again: 2, and the species stays

A last case checks that the stat gains come back afterwards: routine 15 into an Ultimate raises the stats.

  remodel.py DISC.cue --exe EXE --out DIR [--cases 8:260,115:289,...]
"""
import argparse
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.game_state import PARTNER_PARA_FIELDS
from tools.dev.playtest.eggs import EggEmu, evolve, to_control
from tools.dev.playtest.forced_evolution_wide import P254, W61, call_routine
from tools.dev.playtest.life_loss_evolution import set_stats
from tools.dev.playtest.qol import test_card
from tools.langpatch import elf_symbols

DEFAULT = '8:260,13:41,115:289,5:224,58:90'      # Champion to Ultimate, sideways, Mega to Mega, past 255 and below
LIFETIME = 'PARTNER_PARA+%d' % (4 + 2 * [n for n, _ in PARTNER_PARA_FIELDS].index('remainingLifetime') - 2)
STATS = 0x38                     # off, def, speed, brain, 8 technique bytes, hp, mp
LINE_REWOUND = 'MOD_PARTNER_LINE+2'


def stats(e):
    return [e.peek('PARTNER_ENTITY+%d' % (STATS + o), 'h') for o in (0, 2, 4, 6, 16, 18)]


def settle(e):
    """the evolution scene plays to its end: the evolving state clears its target, then the tamer has control again.
    An ordinary evolution can stop on "Your Tamer Level went up!!!", which waits for CONFIRM"""
    for second in range(240):
        e.wait(1)
        if e.peek('EVOLUTION_TARGET', 'h') == -1:
            break
        if second >= 45:
            e.press('CONFIRM', 8)
    else:
        raise AssertionError('the evolution did not end: target %d, species %d, partner state %d' % (
            e.peek('EVOLUTION_TARGET', 'h'), e.peek('PARTNER_ENTITY', 'i'), e.peek('PARTNER_ENTITY+0x7C', 'b')))
    to_control(e, 90)


def ask(e, routine, target, start):
    e.poke(W61, struct.pack('<H', target))
    e.poke(P254, bytes([start]))
    call_routine(e, routine)
    return e.peek(P254, 'B')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--cases', default=DEFAULT)
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39258)))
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
        e.poke('MOD_OPT_NEW_DIGIMON', struct.pack('<i', 1))
        e.run('save', str(out / 'start.state'))
        for case in filter(None, a.cases.split(',')):
            start, target = map(int, case.split(':'))
            e.run('load', str(out / 'start.state')); e.run('lua', 'PCSX.resumeEmulator()'); e.wait(1)
            evolve(e, start)
            set_stats(e, 300)
            e.poke(LIFETIME, struct.pack('<h', 100))
            e.poke(LINE_REWOUND, bytes([e.peek(LINE_REWOUND, 'B') & 0x7F]))
            e.wait(1)
            before = stats(e)
            row = dict(start=start, target=target, asked=ask(e, 16, target, 0))
            e.wait(2)
            row['species_after_asking'] = e.peek('PARTNER_ENTITY', 'i')
            row['started'] = ask(e, 16, target, 1)
            settle(e)
            row.update(species=e.peek('PARTNER_ENTITY', 'i'), stats_before=before, stats=stats(e),
                       lifetime=e.peek(LIFETIME, 'h'), item_flag=e.peek('HAS_USED_EVOITEM', 'B'))
            e.run('shot', str(out / f'{start}-{target}.png'))
            row['asked_again'] = ask(e, 16, start, 0)
            row['started_again'] = ask(e, 16, start, 1)
            e.wait(3)
            row['species_end'] = e.peek('PARTNER_ENTITY', 'i')
            row['ok'] = (row['asked'], row['species_after_asking'], row['started'], row['species'], row['stats'],
                         row['item_flag'], row['asked_again'], row['started_again'], row['species_end']) == \
                        (1, start, 1, target, before, 0, 2, 2, target) and 95 <= row['lifetime'] <= 100
            ok &= row['ok']
            results.append(row)
            print(json.dumps(row), flush=True)
        # the gains are back for the next evolution: the same remodelled partner, forced into an Ultimate the usual way
        e.run('load', str(out / 'start.state')); e.run('lua', 'PCSX.resumeEmulator()'); e.wait(1)
        e.gs('set', 'hour=10', 'minute=0')
        evolve(e, 58); set_stats(e, 300); e.poke(LINE_REWOUND, b'\0'); e.wait(1)
        assert ask(e, 16, 243, 1) == 1
        settle(e)
        e.gs('set', 'hour=10', 'minute=0'); e.wait(2)      # (awake: a partner that falls asleep leaves the scene)
        before = stats(e)
        assert ask(e, 15, 90, 1) == 1
        settle(e)
        row = dict(case='gains after a remodel', species=e.peek('PARTNER_ENTITY', 'i'), stats_before=before, stats=stats(e))
        row['ok'] = row['species'] == 90 and all(b >= a for a, b in zip(before, row['stats'])) and row['stats'] != before
        ok &= row['ok']
        results.append(row)
        print(json.dumps(row), flush=True)
    finally:
        (out / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
        e.stop()
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
