#!/usr/bin/env python3
"""Arrive on screen 86 (Ancient Speedy Region, Meteormon's crater) the way the Bone Field's north exit brings the tamer
(arrival 1), with Nanimon present or absent, and report whether the tamer stands inside his body box and can walk away.

Nanimon stands on 86 once Meteormon is checked (trigger 313), Tyrannomon is recruited (208) and the speedy-region key chain
(335) is unfound. The run walks away with the pad for --walk seconds and passes when the tamer left the arrival point.
The warp is the game's own (TARGET_MAP + CURRENT_EXIT = 1), so the arrival is the map's warp 1.

  nanimon_arrival.py DISC.cue --exe EXE [--absent] [--shot OUT.png] [--port N]
"""
from pathlib import Path
import argparse
import math
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.playtest.airdramon_timeout import native_card

NANIMON, RADIUS = 171, 120


def positions(e):
    ram = e.ram()
    out = {}
    for name in ('TAMER_ENTITY', 'PARTNER_ENTITY'):
        pd = e.peek(name + '+4', 'I', ram) - 0x80000000
        out[name] = struct.unpack_from('<3i', ram, pd + 0x78)
    for i in range(2, 12):
        ent = e.peek(f'ENTITY_TABLE+{i * 4}', 'I', ram)
        if 0x80000000 <= ent < 0x801ffff0 and struct.unpack_from('<i', ram, ent - 0x80000000)[0] == NANIMON:
            pd = struct.unpack_from('<I', ram, ent - 0x80000000 + 4)[0] - 0x80000000
            out['NANIMON'] = struct.unpack_from('<3i', ram, pd + 0x78)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc')
    p.add_argument('--exe', required=True)
    p.add_argument('--card', default='tools/dev/saves/corpus/20261027-d2796814.mcd')
    p.add_argument('--absent', action='store_true', help='Nanimon is not on the screen (key chain found)')
    p.add_argument('--entry', type=int, default=1, help='arrival index on screen 86 (1: the Bone Field, 0: Saberdramon Valley)')
    p.add_argument('--port', type=int, default=40151)
    p.add_argument('--walk', type=float, default=4.0)
    p.add_argument('--order', default='LEFT,DOWN,RIGHT,UP,LEFT,DOWN', help='pad directions pressed in turn, each for walk/len seconds')
    p.add_argument('--shot', type=Path)
    p.add_argument('--out', type=Path, default=Path('build/nanimon-arrival'))
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    card = native_card(a.card, a.out / 'test.mcd')
    e = Emu(a.disc, a.exe, a.port, str(a.out / 'emu'))
    try:
        e.start(card)
        r = e.continue_game()
        if r != 0:
            print('continue:', r, flush=True)
            e.run('shot', str(a.out.resolve() / 'continue.png'))
            assert r == 'no control after Continue', r
        e.wait(8)
        if not e.in_control():
            ram = e.ram()
            print('no control:', {n: e.peek(n, f, ram) for n, f in (('CURRENT_SCREEN', 'h'), ('TAMER_STATE', 'b'), ('IS_SCRIPT_PAUSED', 'i'), ('GAME_STATE', 'H'))}, flush=True)
            e.run('shot', str(a.out.resolve() / 'nocontrol.png'))
            print('continuing anyway: the warp takes the tamer out of the arrival script', flush=True)
        e.gs('set', 'gametime_running=0')
        for n, v in ((313, 1), (208, 1), (335, 1 if a.absent else 0)):
            e.gs('trigger', str(n), str(v))
        assert e.warp(86, ex=a.entry), 'warp to 86 failed'
        assert e.in_control(), 'no control after the warp'
        e.wait(2)
        start = positions(e)
        t, n = start['TAMER_ENTITY'], start.get('NANIMON')
        print('arrival', dict(tamer=t, partner=start['PARTNER_ENTITY'], nanimon=n), flush=True)
        if n:
            print('distance tamer-Nanimon', round(math.hypot(t[0] - n[0], t[2] - n[2])), 'body radius', RADIUS, flush=True)
        elif not a.absent:
            print('Nanimon was expected but is not on the screen', flush=True)
        if a.shot:
            e.run('shot', str(a.shot))
        # walk away: every direction in turn, a second each
        best = 0
        order = a.order.split(',')
        for button in order:
            e.api(f'/api/v1/lua/press?button={button}')
            e.wait(a.walk / len(order))
            e.api(f'/api/v1/lua/release?button={button}')
            now = positions(e)['TAMER_ENTITY']
            best = max(best, math.hypot(now[0] - t[0], now[2] - t[2]))
            print(' ', button, 'tamer', now, flush=True)
        end = positions(e)
        print('after walking', end['TAMER_ENTITY'], 'farthest from the arrival', round(best), flush=True)
        if a.shot:
            e.run('shot', str(a.shot.with_name(a.shot.stem + '-after.png')))
        stuck = best < 150
        print('RESULT', 'STUCK' if stuck else 'free', flush=True)
        sys.exit(1 if stuck else 0)
    finally:
        for b in ('LEFT', 'RIGHT', 'UP', 'DOWN'):
            try: e.api(f'/api/v1/lua/release?button={b}')
            except Exception: pass
        e.stop()


if __name__ == '__main__':
    main()
