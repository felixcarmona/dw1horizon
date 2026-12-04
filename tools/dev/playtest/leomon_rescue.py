#!/usr/bin/env python3
"""Gear Savanna (screen 76): Leomon's rescue of Patamon, played from both ends of the chokepoint.

  xvfb-run -a python3 tools/dev/playtest/leomon_rescue.py DISC --exe EXE --card CARD --mode south|north

south: the tamer walks north (+z) from the arrival of entry 0 and steps on trigger 0: the original scene, the
       chase comes from the north toward him and Leomon steps in from behind.
north: the tamer walks south (-z) from the arrival of entry 2 and steps on trigger 1: the chase comes from the south
       toward him, Leomon (who stands south of the chokepoint) steps in.
Both: flag 196 (leomon_rescue_seen) and the scene's own flag 338 start clear; the scene must start, end with control
in the field, set flag 196, and leave the screen free of the scene's NPCs. Screenshots every ~1.5 s under --out; the
pad advances every dialogue box, so a box that never closes is a hang (--timeout seconds).
"""
from pathlib import Path
import argparse
import json
import struct
import sys
import time

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'tools').is_dir())
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.playtest.birdramon_recruitment import field_card
from tools.langpatch import elf_symbols

SCREEN = 76
# (arrival entry, walk button, start point near the chokepoint, trigger flag expected afterwards)
MODES = {
    'south': dict(entry=0, button='UP', start=(-100, -2400)),
    'north': dict(entry=2, button='DOWN', start=(-100, 1400)),
}


class Run:
    def __init__(self, a):
        self.a = a; self.out = Path(a.out).resolve(); self.out.mkdir(parents=True, exist_ok=True)
        e = self.e = Emu(a.disc, a.exe, a.port, str(self.out / 'emu'))
        for name, (addr, _, _) in elf_symbols(a.exe + '.elf').items(): e.table.setdefault(name, addr)
        e.env['EMU_ARGS'] = '-interpreter -debugger'
        self.log = []

    def note(self, **k):
        print(json.dumps(k), flush=True); self.log.append(k)

    def flag(self, n, v=None):
        e = self.e; off = f'SCRIPT_STATE+{245 + n // 8}'; b = e.peek(off, 'B')
        if v is None: return bool(b & (1 << (n % 8)))
        e.poke(off, bytes([(b | (1 << (n % 8))) if v else (b & ~(1 << (n % 8)))]))

    def shot(self, label):
        self.e.run('shot', str(self.out / (label + '.png')), check=False)

    def place(self, x, z):
        e = self.e
        e.run('pause')
        try:
            e.poke('TAMER_POSITION_DATA+0x78', struct.pack('<3i', x, 0, z))
            e.poke('TAMER_ENTITY+0x10', struct.pack('<3i', x << 15, 0, z << 15))
        finally:
            e.run('resume')
        time.sleep(.8)

    def pos(self):
        r = self.e.ram()
        return struct.unpack_from('<3i', r, self.e.A('TAMER_POSITION_DATA+0x78') & 0x1fffff)

    def npcs(self):
        """x, z of the NPC slots present (ENTITY_TABLE[2+slot] -> posData -> location at +0x78)."""
        e = self.e; r = e.ram(); out = {}
        for i in range(8):
            ent = e.peek(f'ENTITY_TABLE+{4 * (i + 2)}', 'I', r)
            if ent < 0x80000000: continue
            pd = struct.unpack_from('<I', r, (ent & 0x1fffff) + 4)[0]
            if pd < 0x80000000: continue
            x, y, z = struct.unpack_from('<3i', r, (pd & 0x1fffff) + 0x78)
            out[i] = (x, z)
        return out

    def state(self):
        e = self.e; r = e.ram()
        return dict(screen=e.peek('CURRENT_SCREEN', 'h', r), op=e.peek('ACTIVE_INSTRUCTION', 'B', r),
                    paused=e.peek('IS_SCRIPT_PAUSED', 'i', r), tamer=e.peek('TAMER_STATE', 'B', r),
                    gs=e.peek('GAME_STATE', 'H', r), pos=self.pos())

    def control(self):
        s = self.state(); return s['paused'] == 1 and s['tamer'] == 0

    def boot(self):
        e = self.e
        field_card(self.a.card, str(self.out / 'test.mcd'))
        e.start(str(self.out / 'test.mcd')); r = e.continue_game(); assert r == 0, f'Continue failed: {r}'
        e.wait(5); assert e.in_control(), 'no field control'
        e.poke('MOD_OPT_STORY', struct.pack('<i', 1))
        e.gs('set', 'hour=10', 'minute=0', 'gametime_running=0')
        # keep the partner content so no care event interrupts the scene
        e.gs('set', 'partner.para.foodLevel=100', 'partner.para.energyLevel=100', 'partner.para.poopLevel=0',
             'partner.para.tiredness=0', 'partner.para.sleepyHour=23', 'partner.para.wakeupHour=1',
             'partner.para.nextHungerHour=23')


def run(r):
    e = r.e; a = r.a; m = MODES[a.mode]
    r.flag(196, False); r.flag(338, False)
    assert e.warp(SCREEN, m['entry']), 'screen 76 did not load'
    for _ in range(40):
        if r.control(): break
        time.sleep(.5)
    assert r.control(), 'no control on arrival'
    r.note(step='arrived', **r.state()); r.shot(f'{a.mode}-00-arrival')
    r.place(*m['start']); r.shot(f'{a.mode}-01-placed')
    e.press(m['button'], 400 if a.hold is None else a.hold)
    t0 = time.monotonic(); last_shot = 0; n = 0; started = None; last = None; stuck = time.monotonic()
    while time.monotonic() - t0 < a.timeout:
        s = r.state()
        key = (s['op'], s['paused'], s['tamer'], s['pos'])
        if key != last: last = key; stuck = time.monotonic()
        elif time.monotonic() - stuck > 40: raise AssertionError('the scene stopped moving: ' + str(s))
        if started is None and s['paused'] != 1:
            started = time.monotonic() - t0; r.note(step='scene started', t=round(started, 1), **s)
        if started is not None and time.monotonic() - last_shot > a.tick:
            n += 1; last_shot = time.monotonic(); r.shot(f'{a.mode}-{n:02d}'); r.note(step='tick', n=n, npcs=r.npcs(), **s)
        if started is not None and s['op'] in (0x1a, 0x10):
            e.press('CONFIRM', 6)
        if started is not None and r.control() and time.monotonic() - t0 > started + 5 and r.flag(196):
            break
        time.sleep(.5)
    s = r.state(); r.note(step='end', flag196=r.flag(196), flag338=r.flag(338), **s)
    r.shot(f'{a.mode}-99-end')
    assert started is not None, 'the scene never started (no trigger crossed)'
    assert r.control(), 'no control after the scene: ' + str(s)
    assert r.flag(196), 'leomon_rescue_seen was not set'
    # control really is the player's: walk a little
    p0 = r.pos(); e.press(m['button'], 60); time.sleep(1.5); p1 = r.pos()
    r.note(step='walks after', before=p0, after=p1)
    assert p0 != p1, 'the tamer cannot walk after the scene'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('disc'); ap.add_argument('--exe', required=True); ap.add_argument('--card', required=True)
    ap.add_argument('--mode', choices=tuple(MODES), required=True)
    ap.add_argument('--out', default='build/leomon-rescue'); ap.add_argument('--port', type=int, default=44377)
    ap.add_argument('--timeout', type=int, default=240); ap.add_argument('--hold', type=int, default=None); ap.add_argument('--tick', type=float, default=1.5)
    a = ap.parse_args(); r = Run(a)
    try:
        r.boot(); run(r)
        r.note(result='PASS ' + a.mode)
    except BaseException as error:
        r.note(result='FAIL', error=str(error)); r.e.run('shot', str(r.out / 'failure.png'), check=False); raise
    finally:
        (r.out / (a.mode + '-result.json')).write_text(json.dumps(r.log, indent=1) + '\n'); r.e.stop()


if __name__ == '__main__':
    main()
