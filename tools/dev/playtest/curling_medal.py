#!/usr/bin/env python3
"""The Perfect Curling medal after the rink's own matches, in the emulator (docs/mods/medals.md, medal 8).

  EMU_PORT=38333 DW_SYMS=EXE tools/dev/playtest/curling_medal.py DISC.cue OUTDIR [--card CARD.mcd]

A match is started as the rink's menu starts it (the format, the cup and its round in their variables, a warp to the rink),
the player's score is written once it runs and the match is ended through the game's own KAR_finishMatch:
  1. a quick match won with 9 points: no medal;
  2. a quick match won with 10 (five stones on two points): the medal;
  3. the first round of the Rookie Cup won with 10: the medal, and the cup goes on to its second round;
  4. the same with the medal already held: the cup goes on.
Writes a picture of every message and OUTDIR/result.json; exit 1 on a failed check.
"""

from pathlib import Path as _DevPath
import sys as _dev_sys
_DEV_ROOT = str(next(p for p in _DevPath(__file__).resolve().parents if (p / "tools").is_dir()))
_dev_sys.path.insert(0, _DEV_ROOT)
_dev_sys.path.insert(0, str(_DevPath(_DEV_ROOT) / "tools"))
_dev_sys.path.insert(0, str(_DevPath(_DEV_ROOT) / "tools/dev/playtest"))
import argparse, json, os, re, struct, sys, time
import species_proof as sp

ROOT = _DEV_ROOT
CARD = os.path.join(ROOT, 'tools/dev/saves/corpus/20261105-v0.0.6.mcd')
PENGUINMON = 57
RINK, HALL = 136, 235
PENDING, RESULT, OPPONENT, FORMAT, RIVALS, CUP, ROUND, SEED = 113, 121, 122, 128, (129, 130, 131), 132, 133, 134
MEDAL, PENGUINMON_HOME = 372, 200 + PENGUINMON      # medal.perfect_curling, recruited(Penguinmon)
AIMING, FINISH = 5, 0x15                  # kar.c's match states: a throw being aimed, the match over (0x14: already finished)


def num(text):
    return int(re.search(r'= (-?\d+)', text).group(1))


def pstat(n, value=None):
    return num(sp.EMU.gs('pstat', str(n), *([] if value is None else [str(value)])))


def trigger(n, value=None):
    return num(sp.EMU.gs('trigger', str(n), *([] if value is None else [str(value)])))


def match(name, out, cup, score, held):
    e = sp.EMU
    trigger(MEDAL, held)
    for n, v in ((PENDING, 1), (OPPONENT, 0), (FORMAT, 1), (CUP, cup), (ROUND, 1), (SEED, 7), (RESULT, 9)) + tuple((r, 0) for r in RIVALS):
        pstat(n, v)
    if not cup:
        pstat(RIVALS[0], 1)
    e.poke('MAIN_D_80135244', bytes(4))   # no state left by the match before
    e.warp(RINK, 1)
    t0 = time.time()
    while e.peek('MAIN_D_80135244', 'i') != AIMING:
        if time.time() - t0 > 240:
            raise RuntimeError(f'{name}: the match never reached a throw (state {e.peek("MAIN_D_80135244", "i")})')
        e.press('CONFIRM', 6)
        e.wait(1)
    e.run('shot', os.path.join(out, f'{name}-match.png'))
    sp.mset(f'KAR_D_8005B5A0[0].row.score={score}')
    e.poke('MAIN_D_80135244', struct.pack('<i', FINISH))
    e.wait(2)
    result, shots, t0 = pstat(RESULT), 0, time.time()
    while time.time() - t0 < 150:
        e.wait(2.5)
        screen = e.peek('CURRENT_SCREEN', 'h')
        e.run('shot', os.path.join(out, f'{name}-{shots:02d}.png'))
        shots += 1
        if cup and pstat(ROUND) == 2 and screen == RINK and e.peek('MAIN_D_80135244', 'i') == AIMING:
            break
        if not cup and screen == HALL and e.in_control(1):
            break
        e.press('CONFIRM', 6)
    return dict(result=result, medal=trigger(MEDAL), round=pstat(ROUND), screen=e.peek('CURRENT_SCREEN', 'h'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('disc')
    ap.add_argument('out')
    ap.add_argument('--card', default=CARD)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    results = []
    for name, cup, score, held, medal in (('quick-9', 0, 9, 0, 0), ('quick-10', 0, 10, 0, 1), ('cup-10', 1, 10, 0, 1),
                                          ('cup-10-held', 1, 10, 1, 1)):
        if not results or cup:   # a cup case ends inside its next match, which nothing may leave by a warp: a fresh boot
            if not sp.boot(a.disc, a.card):
                sys.exit('the card never reached the world')
            trigger(PENGUINMON_HOME, 1)
        got = match(name, a.out, cup, score, held)
        ok = got['result'] in ((2, 4) if score == 10 else (1, 4)) and got['medal'] == medal
        ok = ok and ((got['round'], got['screen']) == (2, RINK) if cup else got['screen'] == HALL)
        results.append(dict(check=name, ok=ok, **got))
        print('PASS' if ok else 'FAIL', name, got, flush=True)
    sp.EMU.stop()
    json.dump(results, open(os.path.join(a.out, 'result.json'), 'w'), indent=2)
    failed = sum(not r['ok'] for r in results)
    print('%d checks, %d failed' % (len(results), failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
