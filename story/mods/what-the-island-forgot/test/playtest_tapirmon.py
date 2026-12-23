"""Run: xvfb-run -a python3 story/mods/what-the-island-forgot/test/playtest_tapirmon.py BUILD_NAME [OUT]
Tapirmon on Dragon Eye Lake 6 (screen 7) with a forced clock: night/day, before/after the stirred flag (779)."""
import sys, json, struct, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.langpatch import elf_symbols
from tools.dev.playtest.resident_challenges import Run
from tools.dev.playtest.birdramon_recruitment import field_card, call_section
NAME = sys.argv[1] if len(sys.argv) > 1 else 'tapirmon-night'
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / 'build/tapirmon-proof'); OUT.mkdir(parents=True, exist_ok=True)
exe = str(ROOT / f'build/{NAME}/exe/SLUS_010.32')
e = Emu(str(ROOT / f'build/{NAME}.cue'), exe, 44733, str(OUT / 'emu'))
for name, (addr, _, _) in elf_symbols(exe + '.elf').items(): e.table.setdefault(name, addr)
e.env['EMU_ARGS'] = '-interpreter -debugger'
doc = json.loads((ROOT / 'content/tables/resident-challenges.json').read_text())
r = Run(e, doc, OUT)
FLAG, SPECIES, SCREEN = 779, 287, 6
results = []

def set_clock(hour):
    e.run('pause')
    for k, t, v in (('HOUR', 'h', hour), ('MINUTE', 'h', 0), ('CURRENT_FRAME', 'H', hour * 1200), ('LAST_HANDLED_FRAME', 'H', hour * 1200)):
        e.poke(k, struct.pack('<' + t, v))
    e.poke('IS_GAMETIME_RUNNING', bytes([0]))
    e.run('resume')

def case(label, hour, stirred, expect_present):
    r.recruit(SPECIES, False); e.gs('trigger', str(FLAG), '1' if stirred else '0')
    set_clock(hour)
    assert e.warp(SCREEN, 0), 'warp'
    e.wait(3); e.in_control(8)
    s = r.npc_slot(SPECIES)[0]
    present = s is not None
    r.shot(label)
    out = dict(case=label, hour=hour, stirred_before=stirred, present=present, expect_present=expect_present)
    if present:
        e.gs('approach', str(s))
        e.poke('TALKED_TO_ENTITY', bytes([5 + s])); call_section(e, e.peek('CURRENT_SCRIPT_ID', 'H'), 5 + s)
        e.wait(2); r.shot(label + '-talk1'); e.press('CONFIRM', 6); e.wait(1.5); r.shot(label + '-talk2')
        for _ in range(6): e.press('CONFIRM', 6); e.wait(0.5)
        out['stirred_after'] = r.flag(FLAG)
    results.append(out); print(out, flush=True)
    assert present == expect_present, out

try:
    field_card(str(ROOT / 'tools/dev/saves/corpus/20261027-d2796814.mcd'), str(OUT / 'test.mcd'))
    e.start(str(OUT / 'test.mcd')); assert e.continue_game() == 0; e.wait(5); assert e.in_control()
    e.gs('trigger', str(200 + 0), '0')
    case('1-night-before', 22, False, True)       # sleeping line, flag set
    case('2-day-before', 10, False, False)        # absent
    case('3-day-after', 10, True, True)           # recruitment line, joins the city
    case('4-night-after', 22, True, True)         # sleeping line again
    case('5-early-morning-before', 4, False, True)
    case('6-morning-5h-before', 5, False, False)
    print('ALL OK', flush=True)
finally:
    e.stop()
