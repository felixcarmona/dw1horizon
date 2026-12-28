#!/usr/bin/env python3
"""A real wild fight, then New Game Plus and its quiz: the chain behind the 0.0.12 hang.

  ngplus_after_fight.py DISC.cue --exe EXE --out DIR [--port N] [--plant-fault]

lookPageQuiz (Jijimon's questions) lives in EVL's tail, which only the title reads; a fight loads the battle's code over
it, and New Game Plus started after any fight stopped on the questions' result box. The test plays a wild fight in the
Native Forest to its end on the original 2 MB console (the partner's stats are raised so it is won; nothing else is
forced), gives the game beaten (trigger 50) so the save machine offers New Game+, takes the machine's rows in Jijimon's
house and answers the questions and the name with the first answer each until the Start Village, then the talk that
ends with the player in control in File City (analogman_cycle.new_game_plus). Every wait has a time limit: a stop on
the result box is a FAIL line and exit 1, with the last screenshot in OUT.

--plant-fault shows the test can fail: it makes loadTitleMenuOverlays (the read of MENU and EVL's tail before the
questions, the fix of the hang) return at once, so that the fight's code stays over lookPageQuiz; the run must fail.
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
from tools.dev.playtest.analogman_cycle import Run, new_game_plus
from tools.langpatch import elf_symbols

NATIVE_FOREST = 0


def battles(e):
    import re
    return int(re.search(r'battles\s+(\d+)', e.gs('show', 'partner.para.battles')).group(1))


def wild_fight(r, seconds=300, warp=True):
    """Approach the first wild Digimon of the screen, talk to it and let the game's battle run (SQUARE is the finisher)
    until the field is back with control (warp=False: on the screen the tamer is on). Returns the number of battles the partner counts after it."""
    e = r.e
    if warp:
        r.warp(NATIVE_FOREST)
    e.gs('set', *[f'partner.stats.{k}=300' for k in ('off', 'def', 'speed', 'brain')], 'partner.stats.hp=3000',
         'partner.stats.currentHP=3000', 'gametime_running=0')
    before = battles(e)
    e.gs('approach', '0')
    for _ in range(12):
        e.press('CONFIRM', 6)
        e.wait(1.5)
        if e.peek('GAME_STATE', 'H') == 1:
            break
    else:
        r.shot('fight-not-started')
        raise AssertionError('the fight never started (GAME_STATE never became 1)')
    r.shot('fight-started')
    for step in range(seconds // 2):
        state = e.peek('GAME_STATE', 'H')
        if state == 0:
            break
        e.press('SQUARE' if state == 1 else 'CONFIRM', 8)
        e.wait(1.5)
    else:
        r.shot('fight-never-ended')
        raise AssertionError(f'the fight did not end in {seconds} s')
    if not e.in_control():
        r.shot('no-control-after-fight')
        raise AssertionError('no control in the field after the fight')
    after = battles(e)
    r.shot('after-fight')
    return before, after


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--plant-fault', action='store_true')
    p.add_argument('--interpreter', action='store_true', help='the CPU interpreter, as --plant-fault runs (a control run)')
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39551)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    r = Run(e, out)
    if a.plant_fault or a.interpreter:
        e.env['EMU_ARGS'] = '-interpreter'        # code written to RAM is seen at once
    try:
        e.start(test_card(out))
        error = e.continue_game()
        assert error == 0, f'Continue failed: {error}'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        before, after = wild_fight(r)
        r.check('a wild fight was played to its end and counted', after > before, (before, after))
        e.gs('trigger', '50', '1')       # the game beaten: the save machine offers New Game+
        r.settle('medal')                # its Ending medal box first
        if a.plant_fault:
            e.poke('loadTitleMenuOverlays', bytes.fromhex('0800e003') + bytes(4))      # jr ra; nop
        new_game_plus(r)
    except BaseException as error:
        r.check('the test ran to its end', False, f'{type(error).__name__}: {error}')
        r.shot('failure')
    finally:
        (out / 'results.json').write_text(json.dumps(r.results, indent=1, default=repr) + '\n')
        e.stop()
    bad = [x for x in r.results if not x['ok']]
    print(f'{len(r.results) - len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
