#!/usr/bin/env python3
"""Play real wild fights on an original-2-MB disc and check the wild surge (battle_main.c wsTick).

A controlled MetalEtemon partner (a Mega, so every wild Digimon is below it) fights the Factory's wild Digimon
(screen 153; screen 41's three for the three-enemy case). The fight runs normally; the harness only:
  - sets the surge chance in the loaded battle overlay (BTL_WILD_SURGE: 100, or 0 for the control fight) so the roll
    is certain, instead of building a disc with other tables;
  - once, a calm tick after the start, lowers each enemy's HP to 45 % so the first roll comes now (not in the control
    fight: a wild Digimon that low keeps away and the fight can outlast the timeout);
  - for a flee, selects the Run command after the surge; for a defeat, sets the partner's HP to 0 after it;
  - evolve: evolution chance 100 and surge chance 0; wild evolution is not in yet, so the roll must fall back to a surge
    with BTL_WS.evolved still 0.
The result box is photographed line by line (<case>-result-N.png).
It checks: the surge happened (WS_SURGED) for every enemy, Offense/Defense/Speed/Brains are x1.5 of the battle's own
(difficulty-scaled) values, HP rose to 60 %, the freeze released (NO_AI_FLAG 0, FINISHING_ENTITY NULL), the enemies'
stats are their field stats again after the battle, and (win) the bits against a control fight without the surge.
With --cases heap it only reports the free heap at the ready point (run it on the old and the new disc).
win-3/control-3 (screen 41, three named enemies) are not in the default list: on 2026-12-05 all three surged one
after the other with the right stats, but that predefined three-enemy start stalls afterwards with or without the
surge (control-3: nobody attacks), so the case cannot end there.
The one-enemy Factory fight without quick battle start often stalls in this harness: nobody attacks, and the timeout
fails the case. On 2026-12-05/06 the new disc stalled 5 control fights in 6 (nothing rolled, both near full HP) and
2 win fights in 3 (after the surge, with BTL_WS idle: active 0, NO_AI_FLAG 0, FINISHING_ENTITY NULL). A disc without
the wild surge stalled 1 control fight in 3. The cause is not found; the quick-battle cases (win-quick, win-2) have
not stalled. Rerun a timed-out case.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.playtest.birdramon_recruitment import field_card, free_heap
from tools.dev.playtest.damage_curve_battles import arm_call, fixture
from tools.langpatch import elf_symbols

FIGHTER = 360           # sizeof(FighterData)
ENTITY_IDS = 1644       # CombatData.player.entityIds
COMMAND = 1614          # CombatData.player.currentCommand[0] (1: Run); bufferedCommand[0] is 2 bytes on
SURGED = 4
SCREEN = 153


def install(e, case, chance, force_on, evolve=0):
    a = e.A
    data = Path(e.exe).with_name('BTL_REL.BIN').read_bytes()
    words = struct.unpack_from('<8I', data, a('BTL_isBattleFinished') - a('btl_START'))
    loaded = ' and '.join(f'u32({a("BTL_isBattleFinished") + 4 * i})=={w}' for i, w in enumerate(words))
    e.run('lua', f"""
if WS then for _, b in ipairs(WS.bp) do b:remove() end end
WS={{bp={{}},events={{}},ticks=0,poked=false,lowered=false,surged={{}},before={{}},after={{}},freeze=0,act=false,ended=false}}
local m=PCSX.getMemPtr()
local function u8(x) return tonumber(m[x-0x80000000]) end
local function u16(x) return u8(x)+256*u8(x+1) end
local function s16(x) local v=u16(x) if v>=32768 then v=v-65536 end return v end
local function u32(x) return u16(x)+65536*u16(x+2) end
local function w8(x,v) m[x-0x80000000]=v%256 end
local function w16(x,v) if v<0 then v=v+65536 end w8(x,v);w8(x+1,math.floor(v/256)) end
local function event(s) WS.events[#WS.events+1]=s end
local function stats(ent) if ent<0x80000000 or ent>=0x80200000 then return {{0,0,0,0,0,0}} end return {{s16(ent+0x38),s16(ent+0x3a),s16(ent+0x3c),s16(ent+0x3e),s16(ent+0x48),s16(ent+0x4c)}} end
local function enemy(c,i) return u32({a('ENTITY_TABLE')}+4*u8(c+{ENTITY_IDS}+i)) end
WS.bp[#WS.bp+1]=PCSX.addBreakpoint({a('BTL_isBattleFinished')},'Exec',4,'wild-surge',function()
 if not ({loaded}) then return end
 local c=u32({a('COMBAT_DATA_PTR')})
 if c<0x80000000 then return end
 local ws={a('BTL_WS')}
 local n=u16({a('ENEMY_COUNT')})
 WS.ticks=WS.ticks+1;WS.count=n
 if not WS.poked then
  WS.poked=true;WS.on=u8(ws)
  if {1 if force_on else 0}==1 then w8(ws,1) end
  w16({a('BTL_WILD_SURGE')}+0,{evolve});w16({a('BTL_WILD_SURGE')}+2,{evolve})
  w16({a('BTL_WILD_SURGE')}+6,{chance})
  for i=1,n do WS.before[i]=stats(enemy(c,i));WS.types=(WS.types or '')..u32(enemy(c,i))..' ' end
  event('start on='..WS.on..' enemies='..n)
 end
 if u8(ws+3)~=0 then WS.freeze=WS.freeze+1 end
 if '{case}'~='control' and not WS.lowered and WS.ticks>30 and u32({a('NO_AI_FLAG')})==0 and u8({a('MOD_BATTLE_LOADING')})==0 then
  WS.lowered=true
  for i=1,n do local ent=enemy(c,i);if ent>=0x80000000 and ent<0x80200000 then local hp=s16(ent+0x48);w16(ent+0x4c,math.floor(hp*45/100)) end end
  event('enemies at 45 % at tick '..WS.ticks)
 end
 for i=1,n do
  if WS.surged[i]==nil and u8(ws+8+i)%8>=4 then
   WS.surged[i]=WS.ticks;WS.after[i]=stats(enemy(c,i));WS.evolved=u8(ws+2)
   event('enemy '..i..' surged at tick '..WS.ticks)
  end
 end
 local all=n>0
 for i=1,n do if WS.surged[i]==nil then all=false end end
 if all and u8(ws+3)==0 and not WS.act then
  WS.act=true;WS.released=u32({a('NO_AI_FLAG')})..','..u32({a('FINISHING_ENTITY')})
  if '{case}'=='flee' then w8(c+{COMMAND},1);w8(c+{COMMAND}+2,1);event('run selected') end
  if '{case}'=='lose' then w16({a('PARTNER_ENTITY')}+0x4c,0);event('partner at 0 HP') end
 end
 if WS.act and '{case}'=='flee' then w8(c+{COMMAND},1);w8(c+{COMMAND}+2,1) end
end)
WS.bp[#WS.bp+1]=PCSX.addBreakpoint({a('BTL_deinitializeCombat')},'Exec',4,'wild-surge-end',function()
 WS.ended=true;event('teardown')
end)
return 'installed'
""")


def lua_table(e, expr):
    text = e.run('lua', f"local t={expr} local o={{}} for i=1,4 do if t[i] then o[#o+1]=i..':'..table.concat(t[i],',') end end return table.concat(o,';')").strip()
    return {int(k): list(map(int, v.split(','))) for k, v in (part.split(':') for part in text.split(';') if part)}


def report(e):
    def value(code):
        return e.run('lua', f'return tostring({code})').strip()
    return dict(on=value('WS.on'), evolved=value('WS.evolved'), count=value('WS.count'), types=value('WS.types'), freeze_ticks=int(value('WS.freeze')),
                released=value('WS.released'), ended=value('WS.ended') == 'true',
                surged={int(k): int(v) for k, v in (p.split('=') for p in value(
                    "(function() local o={} for i=1,4 do if WS.surged[i] then o[#o+1]=i..'='..WS.surged[i] end end return table.concat(o,' ') end)()").split() if p)},
                before=lua_table(e, 'WS.before'), after=lua_table(e, 'WS.after'),
                events=e.run('lua', "return table.concat(WS.events,'|')").strip().split('|'))


def run_case(e, a, case, base, out):
    name, quick, mode, count = case
    e.run('load', base); e.wait(1)
    screen = 41 if count > 2 else SCREEN   # the Factory loads two Digimon; screen 41 has three
    assert e.warp(screen), 'warp failed'
    e.wait(2); fixture(e, close=True, enemy_slot=0)
    e.poke('MOD_OPT_DIFFICULTY', struct.pack('<i', mode))
    e.poke('MOD_OPT_QUICK_BATTLE', struct.pack('<i', quick))
    ram = e.ram()
    row = dict(case=name, quick=quick, mode=mode, heap=free_heap(e, ram), money_before=e.peek('MONEY', 'i', ram))
    if name == 'heap':
        return row
    kind = name.split('-')[0]
    # evolve: evolution certain and no surge chance; with no evolution yet the roll falls back to a surge
    install(e, kind, 0 if kind in ('control', 'evolve') else 100, count > 1, 100 if kind == 'evolve' else 0)
    if count > 1:   # a fight with several enemies: name them (a predefined fight, so the harness forces the surge on)
        for n, v in ((250, 1), (251, 2), (252, 3 if count > 1 else 255), (253, 4 if count > 2 else 255)):
            e.gs('pstat', str(n), str(v))
    else:           # a wild fight as the field starts it: the touched Digimon (and whoever is near)
        e.gs('pstat', '250', '0')
    e.gs('trigger', '1', '0')
    entities = [e.peek(f'ENTITY_TABLE+{4 * (2 + k)}', 'I', ram) for k in range(3)]
    field = [list(struct.unpack_from('<4h', ram, p - 0x80000000 + 0x38)) + list(struct.unpack_from('<h', ram, p - 0x80000000 + 0x48))
             for p in entities if p >= 0x80000000]
    arm_call(e, 'startBattle', [2])
    start = time.monotonic(); seen = False; shot = False; boxed = False; trail = []
    while time.monotonic() - start < a.seconds:
        ram = e.ram(); gs = e.peek('GAME_STATE', 'H', ram)
        seen = seen or gs == 1
        if gs == 1:
            c = e.peek('COMBAT_DATA_PTR', 'I', ram) - 0x80000000
            foe = e.peek(f'ENTITY_TABLE+{4 * ram[c + ENTITY_IDS + 1]}', 'I', ram) - 0x80000000
            trail.append((round(time.monotonic() - start), e.peek('PARTNER_ENTITY+0x4c', 'h', ram), struct.unpack_from('<h', ram, foe + 0x4c)[0],
                          ram[c + COMMAND], struct.unpack_from('<H', ram, c + 52)[0], struct.unpack_from('<H', ram, c + FIGHTER + 52)[0]))
        if seen and not shot and e.run('lua', 'return tostring(WS.surged[1] ~= nil)').strip() == 'true':
            e.run('shot', str(out / f'{name}-surge.png')); shot = True
        if seen and gs == 0:
            break
        # the result box (GAME_STATE 2 after the fight; the battle's intro is GAME_STATE 2 too) types on its own: a picture
        # of each line
        if seen and gs == 2 and not boxed and e.run('lua', 'return tostring(WS.ticks > 60)').strip() == 'true':
            boxed = True
            for k in range(10):   # the box opens some 6 s later, then types a row a second
                e.wait(1.5); e.run('shot', str(out / f'{name}-result-{k}.png'))
        if gs != 1:
            e.press('CONFIRM', 6)
        elif kind not in ('lose', 'flee'):
            e.press('CONFIRM', 3)
        e.wait(.4)
    else:
        ram = e.ram(); c = e.peek('COMBAT_DATA_PTR', 'I', ram) - 0x80000000
        ws = e.A('BTL_WS') - 0x80000000
        raise AssertionError(f'{name}: the battle did not end: {trail[::max(1, len(trail) // 15)]} {report(e)} BTL_WS={ram[ws:ws + 12].hex()} '
                             f'NO_AI={e.peek("NO_AI_FLAG", "i", ram)} FIN={e.peek("FINISHING_ENTITY", "I", ram):#x} '
                             f'flags={[struct.unpack_from("<hH", ram, c + FIGHTER * k + 46) for k in range(4)]}')
    assert e.in_control(), f'{name}: the field did not get control back'
    ram = e.ram()
    row.update(report(e), money_after=e.peek('MONEY', 'i', ram),
               outcome=ram[e.A('SCRIPT_STATE') - 0x80000000 + 345 + 255])
    row['field_after'] = [list(struct.unpack_from('<4h', ram, p - 0x80000000 + 0x38)) + list(struct.unpack_from('<h', ram, p - 0x80000000 + 0x48))
                          for p in entities if p >= 0x80000000]
    row['field_before'] = field
    return row


def check(row, rules):
    name = row['case']
    if name in ('heap',):
        return
    stat = rules['surge']['statPercent']; hp = rules['surge']['hpPercent']
    assert row['ended'], row
    if name == 'evolve':
        assert row['evolved'] == '0', row
    if name.startswith('control'):
        assert not row['surged'], row
        return
    n = int(row['count'])
    assert sorted(row['surged']) == list(range(1, n + 1)), row
    for i in range(1, n + 1):
        b, s = row['before'][i], row['after'][i]
        for k in range(4):
            assert s[k] == min(9999, max(b[k], b[k] * stat // 100)), (i, k, b, s)
        assert s[5] >= s[4] * hp // 100 - 1, (i, b, s)
    assert row['released'] in ('0,0', '0,0.0'), row
    assert row['freeze_ticks'] >= 40 * n - 2, row
    assert row['field_after'] == row['field_before'], (row['field_before'], row['field_after'])
    if name in ('flee', 'lose'):
        assert row['money_after'] == row['money_before'], row
        assert any(x in ' '.join(row['events']) for x in ('run selected', 'partner at 0 HP')), row
    else:
        assert row['money_after'] > row['money_before'], row


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('disc'); ap.add_argument('--exe', required=True)
    ap.add_argument('--card', default='tools/dev/saves/corpus/20261027-d2796814.mcd')
    ap.add_argument('--out', type=Path, default=Path('build/wild-surge-proof'))
    ap.add_argument('--port', type=int, default=44411); ap.add_argument('--seconds', type=int, default=240)
    ap.add_argument('--cases', default='heap,control,win,win-quick,win-hard,win-easy,flee,lose,win-2,evolve')
    a = ap.parse_args(); a.out = a.out.resolve(); a.out.mkdir(parents=True, exist_ok=True)
    rules = json.loads((ROOT / 'content/tables/battle-rules.json').read_text())['wildSurge']
    table = {'heap': (0, 0, 1), 'control': (0, 0, 1), 'win': (0, 0, 1), 'win-quick': (1, 0, 1), 'win-hard': (0, 2, 1),
             'win-easy': (0, 1, 1), 'control-3': (0, 2, 3), 'flee': (0, 0, 1), 'lose': (0, 0, 1), 'win-2': (1, 0, 2), 'win-3': (0, 2, 3), 'evolve': (0, 0, 1)}
    e = Emu(a.disc, a.exe, a.port, str(a.out / 'emu'))
    for n, (address, _, _) in elf_symbols(a.exe + '.elf').items(): e.table.setdefault(n, address)
    e.env['EMU_ARGS'] = '-interpreter -debugger'
    results = []
    try:
        e.start(field_card(a.card, str(a.out / 'test.mcd'), partner_type=65))
        assert e.continue_game() == 0, 'Continue failed'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        base = str(a.out / 'base.state'); e.run('save', base)
        assert len(e.ram()) == 0x200000
        for name in a.cases.split(','):
            print('START', name, flush=True)
            row = None
            try:
                row = run_case(e, a, (name,) + table[name], base, a.out)
                check(row, rules)
                row['ok'] = True
            except AssertionError as error:
                row = row or dict(case=name)
                row.update(ok=False, error=str(error)[:2000])
                try: e.run('shot', str(a.out / f'{name}-failure.png'))
                except Exception: pass
            results.append(row)
            print(json.dumps({k: v for k, v in row.items() if k not in ('events',)}), flush=True)
            (a.out / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
    finally:
        e.stop()
    wins = {r['case']: r['money_after'] - r['money_before'] for r in results if r.get('ok') and r['case'] in ('control', 'win')}
    if len(wins) == 2:
        print('bits: control', wins['control'], 'surged', wins['win'], flush=True)
    print('PASS' if all(r.get('ok') for r in results) else 'FAIL', flush=True)


if __name__ == '__main__':
    main()
