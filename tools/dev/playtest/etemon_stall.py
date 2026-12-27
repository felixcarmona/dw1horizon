#!/usr/bin/env python3
"""Etemon's banana stall on the Digimon Bridge (screen 9) against the resident challenge's day.

  xvfb-run -a python3 tools/dev/playtest/etemon_stall.py DISC --exe EXE --card CARD [--port N] [--out DIR]

Game beaten, Etemon and Ninjamon recruited, a day-time clock. For the challenger var (pstat 15) at 0, at Etemon's row (40)
and at 40 + 128 (beaten): is Etemon placed on the Bridge (screen 9) and in Native Forest 3 (screen 3)? On his day it
fights, and the moves its record holds are read; screenshots and result.json under --out."""
from pathlib import Path
import argparse, json, struct, sys

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'tools').is_dir())
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.langpatch import elf_symbols
from tools.dev.playtest.resident_challenges import Run
from tools.dev.playtest.birdramon_recruitment import field_card

ETEMON, NINJAMON, ROW = 42, 58, 40
STALL = 162          # the Bridge's stall NPC is the Etemon162 model; the challenger is species 42


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('disc'); ap.add_argument('--exe', required=True); ap.add_argument('--card', required=True)
    ap.add_argument('--out', default='build/etemon-stall'); ap.add_argument('--port', type=int, default=44311)
    a = ap.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    doc = json.loads((ROOT / 'content/tables/resident-challenges.json').read_text())
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (addr, _, _) in elf_symbols(a.exe + '.elf').items(): e.table.setdefault(name, addr)
    e.env['EMU_ARGS'] = '-interpreter -debugger'
    r = Run(e, doc, out); res = {}
    try:
        field_card(a.card, str(out / 'test.mcd'), partner_type=3)
        e.start(str(out / 'test.mcd')); assert e.continue_game() == 0; e.wait(5); assert e.in_control()
        e.poke('MOD_OPT_STORY', struct.pack('<i', 1))
        e.gs('trigger', '50', '1')
        e.gs('set', 'hour=10')
        r.recruit(ETEMON); r.recruit(NINJAMON)
        r.fixture = out / 'fixture.state'; e.run('save', str(r.fixture))
        var = doc['save']['challengerVar']
        for day in (0, ROW, ROW + 128):
            r.set_day({var: day}); res[day] = {}
            for screen in (9, 3):
                r.go(screen, f'p15-{day}-screen{screen}')
                ram = e.ram(); base = e.A('NPC_ENTITIES')
                types = {s: struct.unpack_from('<i', ram, base + s * 0x68 - 0x80000000)[0] for s in r.present(ram)}
                res[day][screen] = types
                print(f'p15={day} screen {screen}: NPC slot -> model type {types}; Etemon (42 or 162) placed = '
                      f'{any(t in (42, 162) for t in types.values())}', flush=True)
        # the fight on his day: which moves does the record hold
        r.set_day({var: ROW}); r.go(3, 'fight-site')
        slot, rec = r.npc_slot(ETEMON); assert slot is not None
        ram = e.ram(); base = rec - 0x80000000
        res['record'] = ram[base:base + 0x68].hex()
        assert r.talk_into_battle(slot, 'fight')
        e.wait(3)
        info = []
        for t in range(6):
            ram = e.ram()
            info.append({'record': ram[base:base + 0x68].hex(), 'state': e.peek('GAME_STATE', 'H', ram)}); e.wait(1)
        res['inBattle'] = info; r.shot('fight-battle')
    finally:
        (out / 'result.json').write_text(json.dumps(res, indent=1))
        try: e.stop()
        except Exception as x: print('stop:', x)
    print(json.dumps({k: v for k, v in res.items() if k not in ('record', 'inBattle')}))


if __name__ == '__main__':
    main()
