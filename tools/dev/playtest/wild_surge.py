#!/usr/bin/env python3
"""Play real wild fights on an original-2-MB disc (or in the 8 MB mode, --ram8) and check the wild surge (battle_main.c
wsTick).

A controlled MetalEtemon partner (a Mega, so every wild Digimon is below it) fights the Factory's wild Digimon
(screen 153; screen 41's three for the three-enemy cases). Every fight is a wild fight as the field starts it: the
touched Digimon, the others joining as handleBattleStart decides, and the surge on by itself (BTL_WS.on). The harness:
  - sets the field as a touch leaves it (arrange()): the tamer beside the enemy, or several enemies in front of the
    tamer, with the joining chances (FLEE_CHANCES) at 100; the partner with Spinning Shot alone, at Offense 400
    (ranged());
  - sets the surge chance in the loaded battle overlay (BTL_WILD_SURGE: 100, or 0 for the control fight) so the roll
    is certain, instead of building a disc with other tables;
  - once, a calm tick after the start, lowers each enemy's HP to 45 % so the first roll comes now;
  - for a flee, selects the Run command after the surge; for a defeat, sets the partner's HP to 0 after it;
  - evolve: evolution chance 100 and surge chance 0; wild evolution is not in yet, so the roll must fall back to a surge
    with BTL_WS.evolved still 0;
  - ceiling: the enemy's Speed at 999 and Brains at 1300 before the fight: Speed must surge to the ceiling, not 1498,
    and Brains stay 1300;
  - full-3: every enemy drops its item, the partner comes out hurt and tired at 1 HP (an injury, 99 in 100) and its
    Brains cross 500 (a command learned), so the rewards fill the result box before the surge's lines.
It checks: every enemy rolled, the surge happened (WS_SURGED) for the enemy (for at least one of several: a surge
waits for a calm moment, and with three fighting one may not come before the partner's shot takes that enemy),
Offense/Defense/Speed/Brains are x1.5 of the battle's own (difficulty-scaled) values under the enemy buff ceiling
(1200 with NEW DIGIMON on, 999 off; a stat already above it kept), HP rose to 60 %, the freeze
released (NO_AI_FLAG 0, FINISHING_ENTITY NULL), the enemies' stats are their field stats again after the battle,
(win) the bits against a control fight; and the result box: at most 13 rows, every row it counts typed, the surge's
lines last and only while two more rows fit. The result box is photographed line by line (<case>-result-N.png).
With --cases heap it only reports the free heap at the ready point. --repeat N plays each case N times.
Stalls (2026-12-06): with the fixture alone (Megaton Punch only, the tamer where the warp left it) the one-enemy fight
without quick battle start stalled in about 3 fights in 10 on a disc without the wild surge as on the new disc, and
with the surge forced off: the partner walking for good after a wild Digimon that keeps away (moveRange 1, never in
reach). The harness, not the surge: arrange() and ranged() leave none (see the PR's counts).
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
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


def install(e, case, chance, evolve=0):
    a = e.A
    has = e.has('BTL_WS')   # a disc without the wild surge: the same fight, nothing of the surge read or set
    A = lambda n: a(n) if has else 0
    data = Path(e.exe).with_name('BTL_REL.BIN').read_bytes()
    words = struct.unpack_from('<8I', data, a('BTL_isBattleFinished') - a('btl_START'))
    loaded = ' and '.join(f'u32({a("BTL_isBattleFinished") + 4 * i})=={w}' for i, w in enumerate(words))
    e.run('lua', f"""
if WS then for _, b in ipairs(WS.bp) do b:remove() end end
WS={{bp={{}},events={{}},ticks=0,poked=false,lowered=false,surged={{}},before={{}},after={{}},freeze=0,act=false,ended=false,box={{}},rows=0,flags={{}}}}
local HAS={1 if has else 0}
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
 local ws={A('BTL_WS')}
 local n=u16({a('ENEMY_COUNT')})
 WS.ticks=WS.ticks+1;WS.count=n
 if not WS.poked then
  WS.poked=true
  if HAS==1 then
   WS.on=u8(ws)
   w16({A('BTL_WILD_SURGE')}+0,{evolve});w16({A('BTL_WILD_SURGE')}+2,{evolve})
   w16({A('BTL_WILD_SURGE')}+6,{chance})
  end
  for i=1,n do WS.before[i]=stats(enemy(c,i));WS.types=(WS.types or '')..u32(enemy(c,i))..' ' end
  event('start on='..WS.on..' enemies='..n)
 end
 if HAS==0 then return end
 if u8(ws+3)~=0 then WS.freeze=WS.freeze+1 end
 if '{case}'~='control' and not WS.lowered and WS.ticks>30 and u32({a('NO_AI_FLAG')})==0 and u8({a('MOD_BATTLE_LOADING')})==0 then
  WS.lowered=true
  for i=1,n do local ent=enemy(c,i);if ent>=0x80000000 and ent<0x80200000 then local hp=s16(ent+0x48);w16(ent+0x4c,math.floor(hp*45/100)) end end
  event('enemies at 45 % at tick '..WS.ticks)
 end
 for i=1,n do
  if WS.flags[i]~=u8(ws+8+i) then WS.flags[i]=u8(ws+8+i);event('enemy '..i..' flags '..WS.flags[i]..' at tick '..WS.ticks..' hp '..s16(enemy(c,i)+0x4c)) end
 end
 for i=1,n do
  if WS.surged[i]==nil and u8(ws+8+i)%8>=4 then
   WS.surged[i]=WS.ticks;WS.after[i]=stats(enemy(c,i));WS.evolved=u8(ws+2)
   event('enemy '..i..' surged at tick '..WS.ticks)
  end
 end
 if next(WS.surged)~=nil and u8(ws+3)==0 and WS.released==nil then WS.released=u32({a('NO_AI_FLAG')})..','..u32({a('FINISHING_ENTITY')}) end
 local all=n>0
 for i=1,n do if WS.surged[i]==nil then all=false end end
 if all and u8(ws+3)==0 and not WS.act then
  WS.act=true
  if '{case}'=='flee' then w8(c+{COMMAND},1);w8(c+{COMMAND}+2,1);event('run selected') end
  if '{case}'=='lose' then w16({a('PARTNER_ENTITY')}+0x4c,0);event('partner at 0 HP') end
 end
 if WS.act and '{case}'=='flee' then w8(c+{COMMAND},1);w8(c+{COMMAND}+2,1) end
end)
WS.bp[#WS.bp+1]=PCSX.addBreakpoint({a('BTL_deinitializeCombat')},'Exec',4,'wild-surge-end',function()
 WS.ended=true;event('teardown')
end)
-- the result box (main exe): the line count as each kind of line is added, and the rows it typed
local lines={a('BATTLE_END_BOX_LINE_COUNT')}
for _,f in ipairs({{{{'drop',{a('BTL_appendItemDroppedText')}}},{{'injury',{a('BTL_appendInjuredText')}}},{{'command',{a('BTL_appendCommandLearnedText')}}},
                   {{'mp',{a('BTL_appendMPBonusText')}}},{{'surge',{A('BTL_appendWildSurgeText') if has else a('BTL_appendMPBonusText')}}},{{'shown',{a('createPostBattleStatsBox')}}}}}) do
 WS.bp[#WS.bp+1]=PCSX.addBreakpoint(f[2],'Exec',4,'ws-box-'..f[1],function()
  if WS.ticks==0 then return end
  WS.box[#WS.box+1]=f[1]..'='..s16(lines)
  if '{case}'=='full' and f[1]=='command' then   -- a command learned: Brains 499 + 1
   w16({a('INITIAL_COMBAT_STATS')}+10,499);w16({a('STATS_GAINS')}+10,1)
  end
 end)
end
WS.bp[#WS.bp+1]=PCSX.addBreakpoint({a('setFleeBubble')},'Exec',4,'ws-join',function()
 local r=PCSX.getRegisters().GPR.n;local ent=u32({a('ENTITY_TABLE')}+4*r.a0)
 WS.joins=(WS.joins or '')..r.a0..(r.a1==0 and '+' or '-')..'('..u8(ent+0x34)..u8(ent+0x35)..') '
end)
WS.bp[#WS.bp+1]=PCSX.addBreakpoint({a('handleBattleEndBox')},'Exec',4,'ws-box-open',function()
 if WS.ticks==0 or '{case}'~='full' then return end
 -- an injury: hurt, tired out and at 1 HP, so its roll (tiredness - HP %) is 99 in 100
 w16({a('PARTNER_PARA')}+34,100);w8({a('PARTNER_PARA')},u8({a('PARTNER_PARA')})%32+math.floor(u8({a('PARTNER_PARA')})/64)*64)
 w8({a('HAS_TAKEN_DAMAGE')},1);w16({a('PARTNER_ENTITY')}+0x4c,1)
end)
WS.bp[#WS.bp+1]=PCSX.addBreakpoint({a('BTL_isEndBoxTextFinished')},'Exec',4,'ws-box-rows',function()
 local r=s16({a('BATTLE_END_ROWS_DRAWN')});if r>WS.rows then WS.rows=r end
end)
return 'installed'
""")


def lua_table(e, expr):
    text = e.run('lua', f"local t={expr} local o={{}} for i=1,4 do if t[i] then o[#o+1]=i..':'..table.concat(t[i],',') end end return table.concat(o,';')").strip()
    return {int(k): list(map(int, v.split(','))) for k, v in (part.split(':') for part in text.split(';') if part)}


def report(e):
    def value(code):
        return e.run('lua', f'return tostring({code})').strip()
    return dict(joins=value('WS.joins'), box=value("table.concat(WS.box,' ')").split(), rows=int(value('WS.rows')), on=value('WS.on'), evolved=value('WS.evolved'), count=value('WS.count'), types=value('WS.types'), freeze_ticks=int(value('WS.freeze')),
                released=value('WS.released'), ended=value('WS.ended') == 'true',
                surged={int(k): int(v) for k, v in (p.split('=') for p in value(
                    "(function() local o={} for i=1,4 do if WS.surged[i] then o[#o+1]=i..'='..WS.surged[i] end end return table.concat(o,' ') end)()").split() if p)},
                before=lua_table(e, 'WS.before'), after=lua_table(e, 'WS.after'),
                events=e.run('lua', "return table.concat(WS.events,'|')").strip().split('|'))


def place(e, ram, entity, x, y, z):
    """Moves a field Digimon or the tamer (its location and its model's position, as fixture() moves the partner)."""
    pd = struct.unpack_from('<I', ram, entity - 0x80000000 + 4)[0]
    e.run('poke', hex(pd + 0x78), struct.pack('<3i', x, y, z).hex())
    e.run('poke', hex(entity + 0x10), struct.pack('<3i', x << 15, y << 15, z << 15).hex())


def arrange(e, count):
    """The field as a touch starts the fight, before fixture() brings the partner beside the touched Digimon. The
    harness used to leave the tamer where the warp left it, and the partner, which walks back to the tamer, then began
    the fight up to 1500 units from the enemy. One enemy: the tamer beside it. Several: they come to the tamer, where
    the camera looks (the camera does not follow a moved tamer at once, and a Digimon off the screen does not join),
    and the fight's joining chances (FLEE_CHANCES) are 100."""
    ram = e.ram()
    t = e.A('TAMER_ENTITY')
    x, y, z = struct.unpack_from('<3i', ram, struct.unpack_from('<I', ram, t - 0x80000000 + 4)[0] - 0x80000000 + 0x78)
    npcs = [e.peek(f'ENTITY_TABLE+{4 * (2 + k)}', 'I', ram) for k in range(count)]
    e.run('pause')
    try:
        if count == 1:
            nx, ny, nz = struct.unpack_from('<3i', ram, struct.unpack_from('<I', ram, npcs[0] - 0x80000000 + 4)[0] - 0x80000000 + 0x78)
            place(e, ram, t, nx + 450, ny, nz + 200)
        else:
            for k, npc in enumerate(npcs):
                place(e, ram, npc, x + (0, -300, 300)[k], y, z + (450, 350, 350)[k])
    finally:
        e.run('resume')
    if count > 1:
        e.poke('FLEE_CHANCES', bytes([100] * 12))
    return npcs


def ranged(e):
    """Spinning Shot instead of the fixture's Megaton Punch, and Offense 400 instead of its 4000. With a melee technique
    the partner can walk after a wild Digimon that keeps away for good (moveRange 1, never in reach) and the fight never
    ends, with or without the wild surge; and a surge waits for a calm moment, which at 4000 (or 1000) the next shot did
    not leave before it took a wild Digimon at 45 %."""
    ram = e.ram()
    para = e.A('DIGIMON_DATA') - 0x80000000 + 65 * 52
    moves = list(ram[para + 35:para + 51])
    e.poke('PARTNER_ENTITY+0x44', bytes([0x2e + moves.index(9), 255, 255, 255]))
    e.poke('PARTNER_ENTITY+0x58', struct.pack('<4I', 1 << 9, 0, 0, 0))
    e.poke('PARTNER_ENTITY+0x38', struct.pack('<h', 400))


def fighter_state(e, ram, c, k):
    b = c + FIGHTER * k
    entity = e.peek(f'ENTITY_TABLE+{4 * ram[c + ENTITY_IDS + k]}', 'I', ram) - 0x80000000
    return (struct.unpack_from('<h', ram, b + 34) + struct.unpack_from('<3h', ram, b + 40) + struct.unpack_from('<hHbBB', ram, b + 50)
            + (ram[entity + 0x2e],))


def run_case(e, a, case, base, out):
    name, quick, mode, count = case
    e.run('load', base); e.wait(1)
    screen = 41 if count > 2 else SCREEN   # the Factory loads two Digimon; screen 41 has three
    assert e.warp(screen), 'warp failed'
    e.wait(2); npcs = arrange(e, count)
    fixture(e, close=True, enemy_slot=0); ranged(e)
    kind = name.split('-')[0]
    if kind == 'ceiling':   # the touched Digimon's Speed at the original's 999 and Brains at 1300, above any ceiling
        e.run('poke', hex(npcs[0] + 0x3c), struct.pack('<2h', 999, 1300).hex())
    e.poke('MOD_OPT_DIFFICULTY', struct.pack('<i', mode))
    e.poke('MOD_OPT_QUICK_BATTLE', struct.pack('<i', quick))
    ram = e.ram()
    try:
        heap = free_heap(e, ram)
    except AssertionError:   # 8 MB: the heap is above the 2 MB the harness reads
        heap = None
    row = dict(case=name, quick=quick, mode=mode, heap=heap, money_before=e.peek('MONEY', 'i', ram), expected=count,
               ceiling=1200 if e.peek('MOD_OPT_NEW_DIGIMON', 'i', ram) else 999)
    if name == 'heap':
        return row
    if kind == 'full':   # every enemy drops its item
        for npc in npcs:
            t = struct.unpack_from('<I', ram, npc - 0x80000000)[0]
            d = e.A('DIGIMON_DATA') + t * 52
            item = ram[d - 0x80000000 + 33]
            e.run('poke', hex(d + 33), bytes([item if item != 255 else 0, 100]).hex())
    # evolve: evolution certain and no surge chance; with no evolution yet the roll falls back to a surge
    install(e, kind, 0 if kind in ('control', 'evolve') else 100, 100 if kind == 'evolve' else 0)
    e.gs('pstat', '250', '0')   # a wild fight as the field starts it: the touched Digimon and whoever joins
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
                          ram[c + COMMAND], struct.unpack_from('<H', ram, c + 52)[0], struct.unpack_from('<H', ram, c + FIGHTER + 52)[0],
                          struct.unpack_from('<h', ram, c + FIGHTER + 46)[0]))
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
        ws = e.A('BTL_WS') - 0x80000000 if e.has('BTL_WS') else 0
        raise AssertionError(f'{name}: the battle did not end: {trail[::max(1, len(trail) // 15)]} {report(e)} BTL_WS={ram[ws:ws + 12].hex() if ws else None} '
                             f'NO_AI={e.peek("NO_AI_FLAG", "i", ram)} FIN={e.peek("FINISHING_ENTITY", "I", ram):#x} '
                             f'fighters (flatTimer, cooldown, senile, hpBuffer, speedBuffer, flags, moveRange, target, anim, animId)='
                             f'{[fighter_state(e, ram, c, k) for k in range(1 + ram[e.A("ENEMY_COUNT") - 0x80000000])]}')
    assert e.in_control(), f'{name}: the field did not get control back: {report(e)}'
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
    assert int(row['count']) == row['expected'], row          # the others joined the fight as the field decides
    if row['on'] != 'nil':
        assert row['on'] == '1', row                          # a wild fight: the surge is on by itself
    box = [x.split('=') for x in row['box']]
    if box:   # the result box: never past its 13 rows, every row typed, the surge's lines last and only while they fit
        lines = {k: int(v) for k, v in box}
        assert lines['shown'] <= 13 and row['rows'] == lines['shown'], row
        if 'surge' in lines and row['on'] == '1':
            assert lines['shown'] - lines['surge'] == 2 * min(len(row['surged']), (13 - lines['surge']) // 2), row
    if name.startswith('full'):
        kinds = [k for k, _ in box]
        assert kinds.count('drop') == row['expected'] and 'injury' in kinds, row
        assert lines['mp'] - lines['command'] == 2, row                    # the command learned
        assert lines['surge'] >= 2 * row['expected'] + 4 and lines['shown'] - lines['surge'] < 2 * row['expected'], row
    if name == 'evolve':
        assert row['evolved'] == '0', row
    if name.startswith('control') or row['on'] == 'nil':
        assert not row['surged'], row
        return
    n = int(row['count'])
    # every enemy rolled at 45 %; with one, the surge waits for a calm moment and comes. With several, a surge that waits
    # can find none before the partner's shot takes that enemy (a lethal hit on its way clears it): at least one surges
    rolled = [e for e in row['events'] if ' flags ' in e and int(e.split(' flags ')[1].split()[0]) % 2 == 1]
    assert {int(e.split()[1]) for e in rolled} == set(range(1, n + 1)), row
    assert sorted(row['surged']) == list(range(1, n + 1)) if n == 1 else row['surged'], row
    for i in row['surged']:
        b, s = row['before'][i], row['after'][i]
        for k in range(4):   # x1.5, under the enemy buff ceiling; a stat already above it is kept
            assert s[k] == min(max(row['ceiling'], b[k]), 9999, max(b[k], b[k] * stat // 100)), (i, k, b, s)
    if name == 'ceiling':
        assert row['before'][1][2:4] == [999, 1300] and row['after'][1][2:4] == [row['ceiling'], 1300], row
        assert s[5] >= s[4] * hp // 100 - 1, (i, b, s)
    assert row['released'] in ('0,0', '0,0.0'), row
    assert row['freeze_ticks'] >= 40 * len(row['surged']) - 2, row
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
    ap.add_argument('--cases', default='heap,control,win,win-quick,win-hard,win-easy,flee,lose,win-2,win-3,full-3,evolve,ceiling')
    ap.add_argument('--repeat', type=int, default=1, help='play each case this many times (the stall counts)')
    ap.add_argument('--ram8', action='store_true', help='the 8 MB mode (the emulator\'s -8mb; the harness reads the low 2 MB)')
    a = ap.parse_args(); a.out = a.out.resolve(); a.out.mkdir(parents=True, exist_ok=True)
    rules = json.loads((ROOT / 'content/tables/battle-rules.json').read_text())['wildSurge']
    table = {'heap': (0, 0, 1), 'control': (0, 0, 1), 'win': (0, 0, 1), 'win-quick': (1, 0, 1), 'win-hard': (0, 2, 1),
             'win-easy': (0, 1, 1), 'control-3': (0, 2, 3), 'flee': (0, 0, 1), 'lose': (0, 0, 1), 'win-2': (1, 0, 2), 'win-3': (0, 2, 3), 'full-3': (1, 0, 3),
             'evolve': (0, 0, 1), 'ceiling': (0, 0, 1)}
    e = Emu(a.disc, a.exe, a.port, str(a.out / 'emu'))
    for n, (address, _, _) in elf_symbols(a.exe + '.elf').items(): e.table.setdefault(n, address)
    e.env['EMU_ARGS'] = '-interpreter -debugger' + (' -8mb' if a.ram8 else '')
    if a.ram8:
        e.ram = lambda: subprocess.run([sys.executable, str(ROOT / 'tools/dev/emulator.py'), 'ramdump'], env=e.env,
                                       capture_output=True, check=True).stdout[:0x200000]
    results = []
    try:
        e.start(field_card(a.card, str(a.out / 'test.mcd'), partner_type=65))
        assert e.continue_game() == 0, 'Continue failed'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        base = str(a.out / 'base.state'); e.run('save', base)
        assert len(e.ram()) == 0x200000
        for name in [n for n in a.cases.split(',') for _ in range(a.repeat)]:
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
    if a.repeat > 1:
        for name in a.cases.split(','):
            rs = [r for r in results if r['case'] == name]
            print(name, 'ended', sum(bool(r.get('ended')) for r in rs), 'of', len(rs), 'passed', sum(bool(r.get('ok')) for r in rs), flush=True)
    wins = {r['case']: r['money_after'] - r['money_before'] for r in results if r.get('ok') and r['case'] in ('control', 'win')}
    if len(wins) == 2:
        print('bits: control', wins['control'], 'surged', wins['win'], flush=True)
    print('PASS' if all(r.get('ok') for r in results) else 'FAIL', flush=True)


if __name__ == '__main__':
    main()
