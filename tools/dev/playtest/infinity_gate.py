#!/usr/bin/env python3
"""Mt. Infinity's entrance counts only the original residents' points, not prosperity the new residents add.

  python3 tools/dev/playtest/infinity_gate.py build/gate.cue --exe build/gate/exe-en/SLUS_010.32 --card CARD.mcd

Jijimon's talk runs File City's library step 0 with Greymon recruited. With prosperity 60 but only a few original
residents (or 49 points of them) the entrance flag stays clear; with 50 points and the six story recruits it is set; a save that already holds it
keeps it. The game must stay in control after every talk.
"""
from pathlib import Path
import argparse
import json
import shutil
import struct
import sys

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'tools').is_dir())
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.langpatch import elf_symbols

ENTRANCE, GREYMON_ID, AIRDRAMON = 354, 5, 7
CLEARED = (88,)
POINTS = {}
for ids, p in (((3, 4, 11, 17, 18, 31, 32, 39, 45, 46, 53, 57), 1), ((12, 13, 14, 24, 26, 27, 28, 40, 41, 42, 54, 55, 56), 3)):
    for i in ids: POINTS[i] = p
import json
ROSTER = {r['id'] for r in json.loads((ROOT / 'content/tables/city-residents.json').read_text()) if r['id'] < 59}
for i in ROSTER: POINTS.setdefault(i, 2)      # only the 50 original residents count: ids such as 15 or 29 are not residents
for i in [i for i in POINTS if i not in ROSTER]: del POINTS[i]


def bit(e, n):
    ram = e.ram()
    return bool(ram[e.A('SCRIPT_STATE+245') - 0x80000000 + n // 8] & (1 << (n % 8)))


def setup(e, recruited, prosperity, entrance=False):
    e.run('load', 'BOOT'); e.run('lua', 'PCSX.resumeEmulator()'); e.wait(1)
    for i in range(3, 112): e.gs('trigger', str(200 + i), str(int(i in recruited)))
    e.gs('trigger', str(ENTRANCE), str(int(entrance)))
    for n in CLEARED: e.gs('trigger', str(n), '0')
    e.gs('pstat', '1', str(prosperity))
    e.gs('set', f'partner.type={AIRDRAMON}')


def talk_to_jijimon(e):
    assert e.warp(218, 0), 'screen 218 did not load'
    e.wait(2)
    e.gs('approach', '0', '150')
    e.wait(1)
    for _ in range(12):
        e.press('CONFIRM', 6); e.wait(.5)
    return e.in_control(60)


def check(name, got, want):
    print(('ok  ' if got == want else 'BAD ') + name, 'got', got, flush=True)
    return got == want


def case(e, name, recruited, prosperity, want, entrance=False):
    setup(e, recruited, prosperity, entrance); print('   before the talk: flag', bit(e, ENTRANCE), flush=True); free = talk_to_jijimon(e)
    pts = sum(POINTS.get(i, 0) for i in recruited)
    return check(f'{name} (original points {pts}, prosperity {prosperity}): entrance flag', bit(e, ENTRANCE), want) & check(f'{name}: back in control', free, True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('disc'); ap.add_argument('--exe', required=True); ap.add_argument('--card', required=True)
    ap.add_argument('--out', default='build/infinity-gate'); ap.add_argument('--port', type=int, default=39071)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    card = out / 'test.mcd'; shutil.copyfile(a.card, card)       # the corpus card stays untouched
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items(): e.table.setdefault(name, address)
    good = True
    boot = str((out / 'boot.state').resolve())
    plain = e.run
    e.run = lambda *args, **kw: plain(*[boot if x == 'BOOT' else x for x in args], **kw)
    try:
        e.start(str(card)); assert e.continue_game() == 0
        e.wait(10); assert e.in_control()
        e.poke('MOD_OPT_STORY', struct.pack('<i', 1))
        e.gs('set', 'hour=10', 'minute=0', 'gametime_running=0')
        e.run('save', boot)

        few = {3, 4, GREYMON_ID}
        good &= case(e, 'a: few originals, prosperity from new residents', few | set(range(59, 112)), 60, False)
        order = sorted(POINTS)
        FOUR = {66, 20, 14, 40, 21, 24}       # Myotismon, Angemon, Monzaemon, Andromon, Birdramon, Whamon: the story recruits the entrance also waits for

        def with_points(target):              # Greymon and the four story recruits, then 1- and 2-point residents up to exactly `target`
            got = {GREYMON_ID} | FOUR
            total = sum(POINTS.get(i, 0) for i in got)
            for i in sorted((i for i in order if i not in got), key=lambda i: -POINTS[i]):
                if total + POINTS[i] <= target: got.add(i); total += POINTS[i]
            assert total == target, total
            return got
        good &= case(e, 'a2: 49 original points with the six recruits', with_points(49), 100, False)
        good &= case(e, 'b: 50 original points with the six recruits', with_points(50), 100, True)
        good &= case(e, 'b2: every original and Myotismon', set(order) | {66}, 100, True)
        for missing in sorted(FOUR):
            good &= case(e, f'd: every original, species {missing} missing', (set(order) | {66}) - {missing}, 100, False)
        good &= case(e, 'c: old save keeps the flag', few, 60, True, entrance=True)
    finally:
        e.run('shot', str(out / 'last.png'), check=False)
        e.stop()
    sys.exit(0 if good else 1)


if __name__ == '__main__': main()
