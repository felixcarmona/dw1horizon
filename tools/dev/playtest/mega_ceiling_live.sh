#!/usr/bin/env bash
# mega_ceiling_live.sh: patch "Mega ceiling" in the emulator (disc build/megacap.cue). A raised partner's own base stats stop at 999 (off/def/speed/brain) and
# 9999 (max HP/MP) below Mega and at 1200 / 12000 at Mega level (DIGI_PARA(type).level == 6). Real evolutions (EVOLUTION_TARGET + partner state 13, as evo_apply.sh)
# with known stats on both sides of the ceilings, then modCapGain and modAddPartnerStat called in the running game. Needs no memory card: it makes a new game
# (tools/dev/sequences/new-game.seq, 8-10 minutes) and keeps the state in build/savedrop/mc.state; SKIP_BOOT=1 reuses an emulator already running with that state.
set -u
cd "$(dirname "$0")/../../.."
export EMU_PORT=${EMU_PORT:-38177} EMU_ARGS="-interpreter -debugger" DW_SYMS=${DW_SYMS:-disc-megacap} DW_BUILD=${DW_BUILD:-disc-megacap}
DISC=${DISC:-build/megacap.cue}
mkdir -p build/savedrop
if [ -z "${SKIP_BOOT:-}" ]; then
  tools/dev/emulator.py start $DISC >/dev/null
  # the sequence in two parts: the first start of a disc asks for the language, which takes one more START before the menu
  grep -v '^#' tools/dev/sequences/new-game.seq | grep -v '^save ' > build/savedrop/mc-all.seq
  head -1 build/savedrop/mc-all.seq > build/savedrop/mc-head.seq; tail -n +2 build/savedrop/mc-all.seq > build/savedrop/mc-tail.seq
  tools/dev/emulator.py seq build/savedrop/mc-head.seq >/dev/null
  tools/dev/emulator.py press START 8 >/dev/null; tools/dev/emulator.py wait 3 >/dev/null
  tools/dev/emulator.py seq build/savedrop/mc-tail.seq >/dev/null
  tools/dev/emulator.py wait 5 >/dev/null
  tools/dev/emulator.py save build/savedrop/mc.state >/dev/null
fi
python3 - <<'PY'
import subprocess, struct, sys, os, time
sys.path.insert(0, 'tools'); from tools.dev import symbols as dwsyms
T = dwsyms.table(os.environ.get('DW_SYMS', 'disc-megacap'))
def emu(*a): return subprocess.run([sys.executable, 'tools/dev/emulator.py', *a], capture_output=True, text=True).stdout
def poke(addr, fmt, *v): emu('poke', hex(addr), struct.pack(fmt, *v).hex())
def peek(addr, n): return bytes.fromhex(emu('peek', hex(addr), str(n)).strip().split('\n')[-1].split('  ', 1)[1].replace(' ', ''))
def gs(**kw): subprocess.run([sys.executable, 'tools/dev/game_state.py', 'set', *[f'{k}={v}' for k, v in kw.items()]], capture_output=True)
def get(f): return int(subprocess.run([sys.executable, 'tools/dev/game_state.py', 'show', f], capture_output=True, text=True).stdout.strip().split()[-1], 0)
def ok(name, got, want): print(f'{"ok " if got == want else "BAD"} {name:70s} got {got} expected {want}', flush=True)
def callfn(*exprs, pause=True):
    p = subprocess.Popen([sys.executable, 'tools/dev/playtest/call_function.py', *exprs], env=dict(os.environ, **({'CALLFN_PAUSE': '1'} if pause else {})), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2.0)
    if pause: emu('lua', 'PCSX.resumeEmulator() return 1')
    out = p.communicate(timeout=200)[0]
    return [int(l.rsplit('= ', 1)[1]) for l in out.strip().split('\n') if '= ' in l]
def s32(v): return v - (1 << 32) if v & 0x80000000 else v
def load():
    emu('load', 'build/savedrop/mc.state'); emu('lua', 'PCSX.resumeEmulator() return 1'); time.sleep(3)
KEYS = ('hp', 'mp', 'off', 'de', 'speed', 'brain'); FIELD = dict(hp='hp', mp='mp', off='off', de='def', speed='speed', brain='brain')
def setstats(**v): gs(**{f'partner.stats.{FIELD[k]}': x for k, x in v.items()})
def stats(): return [get(f'partner.stats.{FIELD[k]}') for k in KEYS]
def level(t):                         # DIGI_PARA(t).level, asked of the game (species past the disc's 180 live elsewhere)
    ptr = callfn(f'digimonPara({t})', pause=False)[0]
    return peek(ptr + 29, 1)[0]
def evolve(t, pre):
    load(); ptr = callfn(f'evoGainsRow({t})', pause=False)[0]       # the row of a species past the disc's 180 is not in EVOLUTION_STATS_GAINS
    emu('lua', 'PCSX.pauseEmulator() return 1'); setstats(**pre)
    row = struct.unpack('<7h', peek(ptr, 14))
    poke(T['HAS_USED_EVOITEM'], 'B', 0); poke(T['EVOLUTION_TARGET'], '<h', t); poke(T['PARTNER_STATE'], 'b', 13)
    emu('lua', 'PCSX.resumeEmulator() return 1')
    t0 = time.time(); seen = False
    while time.time() - t0 < 420:
        time.sleep(3); emu('press', 'CROSS', '10')     # the Medal box a 999 stat earns waits for a button
        st = struct.unpack('b', peek(T['PARTNER_STATE'], 1))[0]
        if st == 13: seen = True
        if seen and st != 13: break
    time.sleep(2)
    return row, get('partner.type'), stats()
def formula(stat, v): return stat + v // 10 if stat >= v else (v + stat) // 2
def want(pre, row, lv):
    out = []
    for k, v in zip(KEYS, row[:6]):
        cap = (12000 if lv == 6 else 9999) if k in ('hp', 'mp') else (1200 if lv == 6 else 999)
        s = pre[k]; out.append(s if s > cap else min(formula(s, v), cap))
    return out
MEGA, ULT = 192, 12
lm, lu = level(MEGA), level(ULT)
ok(f'species {MEGA} is a Mega (level 6)', lm, 6); ok(f'species {ULT} is an Ultimate (level 5)', lu, 5)
# 1. Ultimate stats at the old ceiling, evolve into a Mega: one tenth of the value more, up to 1200 / 12000
pre = dict(hp=9999, mp=9999, off=999, de=999, speed=999, brain=999)
row, ty, got = evolve(MEGA, pre)
print('  row', MEGA, row, flush=True)
ok('Mega evolution: became the target', ty, row[6])
ok(f'Mega evolution from 999/9999: the six stats ({"/".join(str(x) for x in want(pre, row, 6))})', got, want(pre, row, 6))
ok('Mega evolution: every stat went past the old ceiling', all(g > 999 for g in got[2:]) and all(g > 9999 for g in got[:2]), True)
# 3. the partner is a Mega now: modCapGain
r = [s32(x) for x in callfn('modCapGain(0,1190,22)', 'modCapGain(0,1200,22)', 'modCapGain(1,11990,500)', 'modCapGain(0,5000,22)', pause=False) + callfn('modCapGain(0,1190,-50)', pause=False)]
ok('Mega: modCapGain(off 1190 +22), 10 left to 1200', r[0], 10)
ok('Mega: modCapGain(off 1200 +22), already at the ceiling', r[1], 0)
ok('Mega: modCapGain(hp 11990 +500), 10 left to 12000', r[2], 10)
ok('Mega: modCapGain(off 5000 +22), above the ceiling gains nothing', r[3], 0)
ok('Mega: modCapGain(off 1190 -50), a loss is untouched', r[4], -50)
# 4. a real gain path on the Mega: modAddPartnerStat on the partner's own fields (chips, food, script ADD_STAT)
base = T['PARTNER_ENTITY'] + 0x38
gs(**{'partner.stats.off': 1190, 'partner.stats.hp': 11990})
callfn(f'modAddPartnerStat({base},500,0)', f'modAddPartnerStat({base + 0x10},500,1)', pause=False)
ok('Mega: modAddPartnerStat(off 1190 +500) leaves 1200', get('partner.stats.off'), 1200)
ok('Mega: modAddPartnerStat(hp 11990 +500) leaves 12000', get('partner.stats.hp'), 12000)
callfn(f'modAddPartnerStat({base},-100,0)', pause=False)
ok('Mega: modAddPartnerStat(off 1200 -100) is a loss, applied', get('partner.stats.off'), 1100)
# 2. a stat already above the ceiling before a Mega evolution stays
pre = dict(hp=9999, mp=9999, off=5000, de=999, speed=999, brain=999)
row, ty, got = evolve(MEGA, pre)
ok('Mega evolution with off 5000: off stays 5000', got[2], 5000)
ok('Mega evolution with off 5000: the others follow the rule', got, want(pre, row, 6))
# Ultimate (below Mega): the old ceiling holds
pre = dict(hp=9990, mp=9990, off=990, de=990, speed=990, brain=990)
row, ty, got = evolve(ULT, pre)
print('  row', ULT, row, flush=True)
ok('Ultimate evolution: became the target', ty, row[6])
ok(f'Ultimate evolution from 990/9990: the six stats ({"/".join(str(x) for x in want(pre, row, 5))})', got, want(pre, row, 5))
ok('Ultimate evolution: nothing past 999 / 9999', all(g <= 999 for g in got[2:]) and all(g <= 9999 for g in got[:2]), True)
# 3. a partner that is not a Mega (the new game's partner)
load(); lv = level(get('partner.type'))
ok(f'fresh partner (type {get("partner.type")}) is below Mega', lv < 6, True)
r = [s32(x) for x in callfn('modCapGain(0,990,22)', 'modCapGain(1,9990,500)', 'modCapGain(0,999,22)', pause=False) + callfn('modCapGain(0,1190,-50)', pause=False)]
ok('below Mega: modCapGain(off 990 +22), 9 left to 999', r[0], 9)
ok('below Mega: modCapGain(hp 9990 +500), 9 left to 9999', r[1], 9)
ok('below Mega: modCapGain(off 999 +22), already at the ceiling', r[2], 0)
ok('below Mega: modCapGain(off 1190 -50), a loss is untouched', r[3], -50)
gs(**{'partner.stats.off': 990})
callfn(f'modAddPartnerStat({base},500,0)', pause=False)
ok('below Mega: modAddPartnerStat(off 990 +500) leaves 999', get('partner.stats.off'), 999)
PY
[ -z "${SKIP_BOOT:-}" ] && tools/dev/emulator.py stop >/dev/null
