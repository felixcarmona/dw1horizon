#!/usr/bin/env python3
"""A recruit, then gym training: the chain behind the 0.0.15 Brains freeze.

  recruit_then_gym.py DISC.cue --exe EXE --out DIR [--port N] [--plant-fault]

Recruiting Kotemon (found in the Ogre Fortress) moves Koromon out of the Green Gym (screen 112): its first NPC slot
is empty there from then on, and a Brains session that ended by animating that slot froze the game. The test gives the
recruit as the game leaves it (the species-recruited bit; see recruit()), goes to the Green Gym and checks that
Koromon's slot is empty, then trains one Brains and one HP session there to the end (tools/dev/saves/tour.py
gym_training, which also needs the game loop to run on afterwards). Every wait has a time limit: a freeze is a FAIL row
and exit 1, with screenshots in OUT.

--plant-fault shows the test can fail: once the Brains session's code is in memory it removes the fix's guard (the
branch that skips the animation of an empty NPC slot), so the session's last step animates the empty slot as it did
before; the run must fail.
"""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.saves import tour as T
from tools.dev.playtest.qol import test_card
from tools.dev.playtest.analogman_cycle import Run
from tools.langpatch import elf_symbols

GREEN_GYM = 112
KOTEMON = 351                           # SPECIES_RECRUITED_BITS: byte 43, bit 7


def recruited(e):
    return bool(e.peek('SPECIES_RECRUITED_BITS+%d' % (KOTEMON // 8), 'B') & (1 << (KOTEMON % 8)))


def recruit(r):
    """The recruit as the game leaves it: Kotemon's bit in the species-recruited table. (Kotemon's own fight in
    screen 130 cannot be played through the pad from a warp: the NPC is in the entity table but never drawn or
    talkable there, so the join scene is not driven; what the Green Gym reads is this bit.)"""
    e = r.e
    r.check('Kotemon is not recruited yet', not recruited(e))
    byte = e.peek('SPECIES_RECRUITED_BITS+%d' % (KOTEMON // 8), 'B')
    e.poke('SPECIES_RECRUITED_BITS+%d' % (KOTEMON // 8), bytes([byte | 1 << (KOTEMON % 8)]))
    r.check('Kotemon is recruited', recruited(e))


def plant_fault(e):
    """The guard of TRN_tickBrainsTraining's last step (`if (ENTITY_TABLE[2] != NULL)`: lw v0, 0xa2c(v0); nop; beqz)
    becomes a nop, after every fixture's load of the training code."""
    import struct
    from tools.dev.playtest import training_care_hud as H
    real = H.fixture

    def fixture(*args, **kw):
        real(*args, **kw)
        start = e.A('TRN_tickBrainsTraining')
        words = struct.unpack('<350I', bytes(e.raw('TRN_tickBrainsTraining', 1400, e.ram())))
        at = [i for i, w in enumerate(words) if w == 0x8c420a2c and words[i + 2] >> 16 == 0x1040]
        assert len(at) == 1, 'the guard of the Brains session was not found in the training code'
        e.run('poke', hex(start + 4 * (at[0] + 2)), '00000000')
    H.fixture = fixture


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--plant-fault', action='store_true')
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39571)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    r = Run(e, out)
    xvfb = T.debugger_session(e, str(out))       # the training library is called through breakpoints
    try:
        e.start(test_card(out))
        error = e.continue_game()
        assert error == 0, f'Continue failed: {error}'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        recruit(r)
        assert e.warp(GREEN_GYM), 'the warp to the Green Gym failed'
        e.wait(3)
        r.check("the Green Gym's first NPC slot is empty (Koromon moved to the Stone Yard)",
                e.peek('ENTITY_TABLE+8', 'I') == 0, hex(e.peek('ENTITY_TABLE+8', 'I')))
        r.shot('green-gym')
        if a.plant_fault:
            plant_fault(e)
        rows = []
        T.gym_training(e, rows, str(out), GREEN_GYM)
        for ok, name, why in rows:
            r.check(name, ok, why or None)
    except BaseException as error:
        r.check('the test ran to its end', False, f'{type(error).__name__}: {error}')
        r.shot('failure')
    finally:
        (out / 'results.json').write_text(json.dumps(r.results, indent=1, default=repr) + '\n')
        e.stop(); xvfb.terminate(); xvfb.wait()
    bad = [x for x in r.results if not x['ok']]
    print(f'{len(r.results) - len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
