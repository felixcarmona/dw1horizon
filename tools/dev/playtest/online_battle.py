#!/usr/bin/env python3
"""Online battles, game side: drive a real wild fight from the mailbox, as the server would.

Boots a native-Agumon card in PCSX-Redux with 8 MB (the mailbox lives in the extra RAM), warps to the forest
encounter (screen 0), loads online_host.lua (the server's part: the mailbox header, TMatchStart, then one TTick per tick with both
fighters' pads) and walks into the wild Digimon. Once the game has sent the hash of tick 0 (online, seeded, waiting
for tick 1) the state is saved, and every variant runs the fight from that same state to its end in lockstep on the
host's ticks: the tamer's commands and the wild Digimon's techniques come from the TTick pads, not from the pad or
the AI. Each variant's THash frames (tick, hash of the combat state) go to OUT/hashes-NAME.txt; 'diff' compares two.

  online_battle.py run DISC --exe EXE --out OUT [--variants base,stall,fast,jitter,lang,camera] [--state online.state]
  online_battle.py diff OUT/hashes-base.txt OUT/hashes-fast.txt
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.playtest.load_camera import card_fixture
from tools.dev.playtest.qol import ProofEmu
from tools.langpatch import elf_symbols

HOST_LUA = ROOT / 'tools/dev/playtest/online_host.lua'


class Emu8(ProofEmu):
    def ram(self):
        ram = subprocess.run([sys.executable, str(ROOT / 'tools/dev/emulator.py'), 'ramdump'], env=self.env,
                             capture_output=True, check=True).stdout
        if len(ram) < 0x200000: raise RuntimeError('short RAM dump')
        return ram

    def lua(self, code):
        return self.run('lua', code).strip()


def free(e):
    ram = e.ram()
    return (e.peek('GAME_STATE', 'B', ram) == 0 and e.peek('TAMER_STATE', 'B', ram) == 0
            and e.peek('IS_SCRIPT_PAUSED', 'i', ram) == 1 and e.peek('IS_IN_MENU', 'i', ram) == 0)


def stop_host(e):
    e.run('lua', 'if OH ~= nil and OH.listener ~= nil then OH.listener:remove(); OH.listener=nil end', check=False)


def host(e, **cfg):
    """(Re)loads online_host.lua with OH_CFG; returns its answer."""
    lua_cfg = 'OH_CFG={' + ','.join(f'{k}={str(v).lower() if isinstance(v, bool) else v}' for k, v in cfg.items()) + '}'
    stop_host(e)
    return e.lua(f'{lua_cfg}; return dofile("{HOST_LUA}")')


def status(e):
    return json.loads(e.lua('return string.format(\'{"started":%s,"online":%s,"ended":%s,"hashes":%d,"next":%d,"zero":%s}\','
                            'tostring(OH.started),tostring(OH.wasOnline),tostring(OH.ended),OH.hashes,OH.next,'
                            'tostring(OH.sawZero == true))'))


def lua_bytes(hexstr):
    return '{' + ','.join(str(b) for b in bytes.fromhex(hexstr)) + '}'


def host_log(e):
    return e.lua('return table.concat(OH.log, "\\n")')


def to_online_start(e, a, out, result):
    """Boot, warp to the forest, arm the host and walk into the wild Digimon; save the state once the game has sent
    the hash of tick 0."""
    e.start(str(card_fixture(out, 168, [0, 0, 0], 3, False, 1, a.language)))
    assert e.continue_game() == 0, 'Continue failed'
    assert e.in_control()
    ram = e.ram()
    assert len(ram) == 0x800000, f'{len(ram):#x} bytes of RAM: start the emulator with 8 MB'
    e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0',
         'partner.para.condition=0', 'partner.para.age=1', 'partner.para.evoTimer=0',
         'partner.para.remainingLifetime=1000', 'partner.stats.hp=1500', 'partner.stats.mp=1500',
         'partner.stats.currentHP=1500', 'partner.stats.currentMP=1500', 'partner.stats.off=150',
         'partner.stats.def=150', 'partner.stats.speed=150', 'partner.stats.brain=150')
    assert e.warp(0), 'screen 0 did not load'
    result['match'] = match_frame(e, e.ram(), a).hex()
    print(host(e, me=0, seed=a.seed, maxTicks=a.ticks, match=lua_bytes(result['match'])), flush=True)
    result['mailbox'] = e.ram()[0x700000:0x70000c].hex()
    assert result['mailbox'].startswith('485a4f4e01000000'), 'the host did not write the mailbox header'
    e.lua('OH.armed=true; OH.hold=true')  # no TTick yet: the state is saved with the game waiting for tick 1
    e.run('pause')
    try:
        result['approach'] = e.gs('approach', '0', '150').strip()
    finally:
        e.run('resume')
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        st = status(e)
        if st['zero']:
            break
        if not st['online']:
            e.press('CONFIRM', 8)  # the encounter's dialogue before the fight
        e.wait(.5)
    else:
        raise AssertionError(f'the game never went online: {st}')
    e.run('pause')
    e.run('save', str(out / 'online.state'))
    result['start_log'] = host_log(e).splitlines()
    e.run('resume')


VARIANTS = {
    'base': {},
    'stall': dict(stall=True),
    'fast': dict(poke=('MOD_BATTLE_FAST', (1).to_bytes(1, 'little'))),
    'jitter': dict(jitter=True),
    'lang': dict(poke=('MOD_LANG', None)),
    # the scroll frames the tamer and partner from any height, all the way (MOD_CAM_CFG liftFrom 0, liftPct 100,
    # liftMax 1): a different camera in the fight
    'camera': dict(poke=('MOD_CAM_CFG', struct.pack('<3h', 0, 100, 1))),
    # the remote fighter's pad words are all 0: with the AI replaced it never uses a technique, so the partner's HP
    # stays full; after 600 ticks a TResult ends the fight (the field, no win, no loss)
    'idle': dict(idleRemote=True, resultAt=600),
    # the real pad pressed through the fight (commands, item menu, pause, battle speed): it must only go out as TOrder
    'press': dict(press=['CROSS', 'TRIANGLE', 'START', 'R2', 'CIRCLE', 'SQUARE', 'R1', 'LEFT']),
    # the host link drops after 100 ticks: 600 refreshes later the game ends the fight (TEnd reason 2, disconnect)
    'unlink': dict(unlink=True),
}


def variant(e, a, out, name, result):
    v = VARIANTS[name]
    e.run('pause')
    stop_host(e)  # no Lua listener while a state loads
    e.run('load', str(out / 'online.state'))
    host(e, me=0, seed=a.seed, maxTicks=a.ticks, jitter=v.get('jitter', False), sawZero=True, keep=True,
         match=lua_bytes(result.get("match", "")),
         idleRemote=v.get('idleRemote', False), **({'resultAt': v['resultAt']} if 'resultAt' in v else {}))
    row = dict(name=name)
    if 'poke' in v:
        sym, data = v['poke']
        if sym == 'MOD_LANG':
            data = ((a.language + 1) % 8).to_bytes(4, 'little')
        e.poke(sym, data)
        row['poke'] = f'{sym}={data.hex()}'
    e.run('resume')
    stalled = False
    deadline = time.monotonic() + a.timeout
    while time.monotonic() < deadline:
        st = status(e)
        if v.get('stall') and not stalled and st['hashes'] > 100:
            # lockstep: with no tick from the host the fight does not move
            e.lua('OH.hold=true')
            e.wait(1)
            before = e.peek('BATTLE_FRAME_COUNT', 'i')
            e.wait(4)
            after = e.peek('BATTLE_FRAME_COUNT', 'i')
            e.lua('OH.hold=false')
            row['stall'] = dict(frame_before=before, frame_after=after)
            assert before == after, f'the fight ran without ticks: {before} -> {after}'
            stalled = True
        if v.get('unlink') and 'unlinked_at' not in row and st['hashes'] > 100:
            e.lua('OH.link=false')
            row['unlinked_at'] = time.monotonic()
        if 'offset' not in row and st['hashes'] > 300:
            row['offset'] = [e.peek('DRAWING_OFFSET_X', 'i'), e.peek('DRAWING_OFFSET_Y', 'i')]  # the camera
        if v.get('press') and 20 < st['hashes'] < 900:
            e.press(v['press'][row.setdefault('presses', 0) % len(v['press'])], 6)
            row['presses'] += 1
        if st['ended']:
            row['partner_hp_at_end_of_online'] = e.peek('PARTNER_ENTITY+0x4c', 'h')
            if 'unlinked_at' in row:
                row['unlinked_at'] = round(time.monotonic() - row['unlinked_at'], 1)  # seconds until offline
            break
        e.wait(.5)
    else:
        raise AssertionError(f'{name}: the online fight did not end ({st})')
    log = host_log(e)
    (out / f'host-{name}.log').write_text(log + '\n')
    hashes = [l for l in log.splitlines() if l.startswith('hash ')]
    (out / f'hashes-{name}.txt').write_text('\n'.join(hashes) + '\n')
    row.update(status=st, ticks=len(hashes), last=hashes[-1] if hashes else None,
               orders=sum(1 for l in log.splitlines() if l.startswith('order ')))
    # the result screens, then who won (the partner's battle count) and control back
    row['partner_hp'] = e.peek('PARTNER_ENTITY+0x4c', 'h')
    wins = e.peek('PARTNER_PARA+0x54', 'h')
    for _ in range(400):  # after a TResult the AI still has a fight to finish
        if free(e): break
        e.press('CONFIRM', 8)
        e.wait(.25)
    row['free_after'] = free(e)
    row['partner_wins_delta'] = e.peek('PARTNER_PARA+0x54', 'h') - wins
    e.run('shot', str(out / f'after-{name}.png'))
    result['variants'].append(row)
    print(json.dumps(row), flush=True)


def run(a):
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    e = Emu8(str(a.disc.resolve()), str(a.exe.resolve()), a.port, str(out / 'emu'))
    e.env['EMU_ARGS'] = '-8mb'
    for name, (address, _, _) in elf_symbols(e.exe + '.elf').items():
        e.table.setdefault(name, address)
    result = dict(language=a.language, seed=a.seed, variants=[],
                  exe_sha256=hashlib.sha256(a.exe.read_bytes()).hexdigest())
    try:
        if a.state:
            e.start(str(card_fixture(out, 168, [0, 0, 0], 3, False, 1, a.language)))
            e.wait(20)
            if a.state.resolve() != out / 'online.state':
                shutil.copy(a.state, out / 'online.state')
        else:
            to_online_start(e, a, out, result)
        for name in a.variants.split(','):
            variant(e, a, out, name, result)
    except BaseException as error:
        result['error'] = str(error)
        try:
            e.run('shot', str(out / 'failure.png'))
            (out / 'host-failure.log').write_text(host_log(e) + '\n')
        except Exception:
            pass
        raise
    finally:
        (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
        stop_host(e)
        e.stop()


def offline(a):
    """The same walk-in with no host, on 2 MB unless --8mb: the AI must fight and the fight must end as before."""
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    e = Emu8(str(a.disc.resolve()), str(a.exe.resolve()), a.port, str(out / 'emu'))
    if a.mb8:
        e.env['EMU_ARGS'] = '-8mb'
    for name, (address, _, _) in elf_symbols(e.exe + '.elf').items():
        e.table.setdefault(name, address)
    row = dict(mb8=a.mb8)
    try:
        e.start(str(card_fixture(out, 168, [0, 0, 0], 3, False, 1, a.language)))
        assert e.continue_game() == 0, 'Continue failed'
        assert e.in_control()
        row['ram'] = len(e.ram())
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0', 'partner.para.condition=0', 'partner.para.age=1',
             'partner.para.evoTimer=0', 'partner.para.remainingLifetime=1000', 'partner.stats.hp=1500',
             'partner.stats.mp=1500', 'partner.stats.currentHP=1500', 'partner.stats.currentMP=1500',
             'partner.stats.off=150', 'partner.stats.def=150', 'partner.stats.speed=150', 'partner.stats.brain=150')
        assert e.warp(0), 'screen 0 did not load'
        wins = e.peek('PARTNER_PARA+0x54', 'h')
        e.run('pause')
        try:
            row['approach'] = e.gs('approach', '0', '150').strip()
        finally:
            e.run('resume')
        seen_battle = False
        deadline = time.monotonic() + a.timeout
        while time.monotonic() < deadline:
            if e.peek('GAME_STATE', 'B') == 1:
                seen_battle = True
            elif seen_battle and free(e):
                break
            e.press('CONFIRM', 8)
            e.wait(.5)
        row.update(battle=seen_battle, free_after=free(e), partner_wins_delta=e.peek('PARTNER_PARA+0x54', 'h') - wins,
                   partner_hp=e.peek('PARTNER_ENTITY+0x4c', 'h'), mailbox=e.ram()[0x700000:0x700008].hex()
                   if a.mb8 else None)
        e.run('shot', str(out / 'offline.png'))
    finally:
        (out / 'offline.json').write_text(json.dumps(row, indent=2) + '\n')
        e.stop()
    print(json.dumps(row), flush=True)
    assert row['battle'] and row['free_after'] and row['partner_wins_delta'] == 1, row


# ---- two clients, one match: the same TMatchStart and TTick stream, everything else per client different

def fighter_rec(ram, entity, place, discipline, team):
    """One fighter of TMatchStart v2 (40 bytes, big-endian): species, place, stats and techniques from a
    DigimonEntity in RAM (Stats at +0x38), discipline, team"""
    base = entity - 0x80000000
    species = struct.unpack_from('<i', ram, base)[0]
    off, de, sp, br = struct.unpack_from('<4h', ram, base + 0x38)
    prio = ram[base + 0x40:base + 0x44]
    moves = ram[base + 0x44:base + 0x48]
    hp, mp, chp, cmp_ = struct.unpack_from('<4h', ram, base + 0x48)
    return (struct.pack('>H3i8h', species, *place, off, de, sp, br, hp, mp, chp, cmp_)
            + bytes(moves) + bytes(prio) + bytes([discipline, team]))


def location(e, ram, entity):
    pd = struct.unpack_from('<I', ram, entity + 4 - 0x80000000)[0]
    return struct.unpack_from('<3i', ram, pd + 0x78 - 0x80000000)


OL_DRESS_ADDR = 0x80760000
OL_DRESS_MAGIC = 0x52445A48  # "HZDR"


def dress_blob(elf):
    """online_dress.c as the lobby's olDressInstall (dget.c) copies it to OL_DRESS_ADDR: taken from the executable's
    ELF (the DGET overlay's section), its own J/JAL moved, word 1 the entry, the magic word 0 (poked last). The pair
    runs start the fight without the lobby, so they put it there themselves."""
    d = Path(elf).read_bytes()
    syms = elf_symbols(elf)
    base, end, entry = syms['ol_dress_START'][0], syms['ol_dress_END'][0], syms['olDress'][0]
    shoff, = struct.unpack_from('<I', d, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2E)
    secs = [struct.unpack_from('<IIIIIIIIII', d, shoff + i * shentsize) for i in range(shnum)]
    names = secs[shstrndx][4]
    code = None
    for s in secs:
        name = d[names + s[0]:d.index(b'\0', names + s[0])].decode()
        if s[1] == 1 and 'dget' in name.lower() and s[3] <= base and end <= s[3] + s[5]:
            code = d[s[4] + base - s[3]:s[4] + end - s[3]]
    if code is None:
        raise RuntimeError('online_dress.c not found in the DGET section')
    delta = OL_DRESS_ADDR + 16 - base
    words = []
    for i in range(len(code) // 4):
        w, = struct.unpack_from('<I', code, 4 * i)
        t = ((base + 4 * i + 4) & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
        if w >> 27 == 1 and base <= t < end:
            w = (w & 0xFC000000) | (((t + delta) >> 2) & 0x03FFFFFF)
        words.append(w)
    return struct.pack('<4I', 0, entry + delta, 0, 0) + struct.pack(f'<{len(words)}I', *words)


def put_dress(e):
    blob = dress_blob(e.exe + '.elf')
    e.table['OL_DRESS_BLOB'] = OL_DRESS_ADDR
    e.poke('OL_DRESS_BLOB', blob)
    e.poke('OL_DRESS_BLOB', struct.pack('<I', OL_DRESS_MAGIC))
    return len(blob)


def fighter_spec(text):
    """SPECIES[/M,M,M,M][/OFF,DEF,SPEED,BRAIN,HP,MP]: a fighter as the match names it (techniques as animations
    0x2e.., - for none)"""
    parts = text.split('/')
    spec = dict(species=int(parts[0], 0))
    if len(parts) > 1 and parts[1]:
        spec['moves'] = [0xff if m == '-' else int(m, 0) for m in parts[1].split(',')]
        spec['moves'] += [0xff] * (4 - len(spec['moves']))
    if len(parts) > 2 and parts[2]:
        spec['stats'] = [int(v, 0) for v in parts[2].split(',')]
        assert len(spec['stats']) == 6, text
    return spec


def dress_record(rec, spec):
    """a fighter record (40 bytes, big-endian) with fighter_spec's species, techniques and stats"""
    r = bytearray(rec)
    struct.pack_into('>H', r, 0, spec['species'])
    if 'stats' in spec:
        o, d, s, b, hp, mp = spec['stats']
        struct.pack_into('>8h', r, 14, o, d, s, b, hp, mp, hp, mp)
    if 'moves' in spec:
        r[30:34] = bytes(spec['moves'])
        r[34:38] = bytes(1 if m != 0xff else 0 for m in spec['moves'])
    return bytes(r)


def match_frame(e, ram, a):
    """TMatchStart v2 from client A's field: the partner is fighter 0, the wild Digimon (placed-Digimon slot 0) is
    fighter 1 where it stands; fighter 0 starts 350 units from it toward the tamer"""
    npc = e.table['NPC_ENTITIES']
    partner = struct.unpack_from('<I', ram, e.table['ENTITY_TABLE'] + 4 - 0x80000000)[0]
    tamer = struct.unpack_from('<I', ram, e.table['ENTITY_TABLE'] - 0x80000000)[0]
    nx, ny, nz = location(e, ram, npc)
    tx, _, tz = location(e, ram, tamer)
    d = math.hypot(tx - nx, tz - nz) or 1.0
    p0 = (round(nx + (tx - nx) * 350 / d), ny, round(nz + (tz - nz) * 350 / d))
    head = struct.pack('>BBHBBBIIHHH', 1, 70, 0, 0, 2, 20, a.seed, a.limit, e.peek('CURRENT_SCREEN', 'h', ram),
                       a.half[0], a.half[1])
    recs = [fighter_rec(ram, partner, p0, 50, 0), fighter_rec(ram, npc, (nx, ny, nz), 50, 1)]
    for i, text in enumerate(getattr(a, 'fighters', None) or []):
        recs[i] = dress_record(recs[i], fighter_spec(text))
    frame = head + recs[0] + recs[1]
    assert len(frame) == 101, len(frame)
    return frame


# client A: fighter 0 with the defaults. Client B: fighter 1 with every per-client input changed: another language,
# the original intro (no quick start), a farther walk-in (another tamer place and scroll), another camera framing,
# HARD, Japanese controls, a sick partner with another discipline, another BIOS rand seed, and the real pad pressed
# through the fight. Wide view is not varied here: PCSX-Redux has no wide picture (Horizon Play's core: 1024 lines of
# VRAM, the whole map's tiles kept), and poking MOD_SCREEN_W/HALF alone left a state no game is ever in (the screen
# tests 52 px off, the camera clamped against a 4x3 tile window); tools/online/live_pair.sh runs client B in Horizon
# Play's real wide picture instead (WIDE_B)
CLIENTS = {
    'A': dict(me=0, language=0, quick=1, approach=150, gs=[], pokes=[], press=None, condition=0),
    'B': dict(me=1, language=1, quick=0, approach=260, condition=0x40,
              gs=[],
              pokes=[('PARTNER_PARA', struct.pack('<I', 0x40)), ('PARTNER_PARA+0x24', struct.pack('<h', 5)),('MOD_OPT_DIFFICULTY', (2).to_bytes(4, 'little')), ('MOD_OPT_BUTTONS', (1).to_bytes(4, 'little')),
                     ('MOD_CAM_CFG', struct.pack('<3h', 0, 100, 1)),
                     ('BIOS_RAND_SEED', struct.pack('<I', 0x5EED1234))],
              press=['CROSS', 'TRIANGLE', 'START', 'R2', 'CIRCLE', 'SQUARE', 'R1', 'LEFT', 'SELECT']),
}


# Arenas whose fight does not come from walking into slot 0: the script section that starts it (SCRIPT, SECTION, run
# as if slot 0 had been talked to; its dialogue is pressed through with CONFIRM, a question answered with the first
# choice) and the triggers it needs before the warp (the map head spawns slot 0 by them)
ENCOUNTERS = {
    # Piximon stands there on 3 loads in 100 (MAPHEAD section 12; WILD: the screen is loaded again on other rand seeds
    # until that species is placed) and asks first (touch talk, yes)
    12: dict(wild=173, reload=80),
    # the guard Tyrannomon: a step tile's scene while trigger 144 is unset
    79: dict(triggers={144: 0}, section=(76, 51)),
}


def present(e):
    """the species of the entities on the screen (ENTITY_TABLE 2-9)"""
    ram = e.ram()
    at = lambda addr: struct.unpack_from('<I', ram, addr & 0x1fffff)[0]
    table = e.table['ENTITY_TABLE']
    return {at(p) for p in (at(table + 4 * i) for i in range(2, 10)) if p}


def start_section(e, script, number):
    """runs a script section from gameLoop as the talk with slot 0 would (quest_regressions.section)"""
    from tools.dev.playtest.training_evolution import call
    e.poke('TALKED_TO_ENTITY', bytes([2]))
    call(e, 'callScriptSection', script, number, 1)
    e.run('resume')


def hold_clock(e, condition=0):
    """the hour back to 10:00 with the clock stopped, the partner awake (condition: its bits, sleepy cleared)"""
    e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0', f'partner.para.condition={condition & ~1}')


def kept(e):
    return dict(hp=e.peek('PARTNER_ENTITY+0x4c', 'h'), condition=e.peek('PARTNER_PARA', 'I'),
                discipline=e.peek('PARTNER_PARA+0x24', 'h'), difficulty=e.peek('MOD_OPT_DIFFICULTY', 'i'))


def heap_log(e, out, name):
    if os.environ.get('ONLINE_HEAPLOG'):
        (out / f'heap-{name}.txt').write_text(e.lua('return table.concat(MLOG, "\\n")') + '\n')


def client(a, out, name, match):
    c = CLIENTS[name]
    out = out / name
    out.mkdir(parents=True, exist_ok=True)
    e = Emu8(str(a.disc.resolve()), str(a.exe.resolve()), a.port, str(out / 'emu'))
    e.env['EMU_ARGS'] = '-8mb -interpreter -debugger'
    for sym, (address, _, _) in elf_symbols(e.exe + '.elf').items():
        e.table.setdefault(sym, address)
    e.table['BIOS_RAND_SEED'] = 0x80008464  # the Sony BIOS's rand seed
    row = {k: c[k] for k in ('me', 'language', 'quick', 'approach')}
    row.update(client=name, pokes=[p[0] for p in c['pokes']], gs=c['gs'])
    try:
        e.start(str(card_fixture(out, 168, [0, 0, 0], a.species, False, c['quick'], c['language'])))
        assert e.continue_game() == 0, 'Continue failed'
        if os.environ.get('ONLINE_HEAPLOG'):  # opt-in: every malloc3 and, for big ones, the free list (tools/dev/playtest/heaplog.lua)
            hs = elf_symbols(e.exe + '.elf')
            e.lua(f'HL_MALLOC3, HL_FREEP = {hs["malloc3"][0]}, {hs["_freep"][0]}')
            print('HEAPLOG', e.lua(f'return dofile("{ROOT / "tools/dev/playtest/heaplog.lua"}")'), flush=True)
        assert e.in_control()
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0',
             'partner.para.condition=0', 'partner.para.age=1', 'partner.para.evoTimer=0',
             'partner.para.remainingLifetime=1000', 'partner.stats.hp=1500', 'partner.stats.mp=1500',
             'partner.stats.currentHP=1500', 'partner.stats.currentMP=1500', 'partner.stats.off=150',
             'partner.stats.def=150', 'partner.stats.speed=150', 'partner.stats.brain=150')
        enc = ENCOUNTERS.get(a.screen, {})
        for n, v in enc.get('triggers', {}).items():
            e.gs('trigger', str(n), str(v))
        assert e.warp(a.screen), f'screen {a.screen} did not load'
        for tries in range(enc.get('reload', 0)):
            if enc['wild'] in present(e):
                row['reloads'] = tries
                break
            e.poke('BIOS_RAND_SEED', struct.pack('<I', 0x9e3779b1 * (tries + 1) & 0xffffffff))
            assert e.warp(a.screen), f'screen {a.screen} did not load'
        else:
            if 'reload' in enc: raise RuntimeError(f"species {enc['wild']} not placed after {enc['reload']} loads")
        hold_clock(e)
        if getattr(a, 'fighters', None):
            row['dress_bytes'] = put_dress(e)
        row['wild'] = e.peek('NPC_ENTITIES', 'i')
        if match is None:
            match = match_frame(e, e.ram(), a)
        row['match'] = match.hex()
        print(host(e, me=c['me'], seed=a.seed, maxTicks=getattr(a, 'stop_at', None) or (a.limit or 5000) + 200, countRand=not getattr(a, 'no_rand_count', False), randStub=e.table['rand'] - 0x80000000,
                   **({'traceRand': '{%d,%d}' % tuple(a.trace_rand)} if a.trace_rand else {}),
                   match=lua_bytes(match.hex())), flush=True)
        if c['gs']:
            e.gs('set', *c['gs'])
        for sym, data in c['pokes']:
            e.poke(sym, data)
        row['before'] = kept(e)
        e.lua('OH.armed=true; OH.hold=true')  # held at tick 0 until its image is kept
        e.run('pause')
        try:
            row['walk'] = e.gs('approach', '0', str(c['approach'])).strip()
        finally:
            e.run('resume')
        if 'section' in enc:
            start_section(e, *enc['section'])
            row['section'] = list(enc['section'])
        deadline = time.monotonic() + a.timeout
        presses = 0
        walked = time.monotonic()
        while time.monotonic() < deadline:
            st = status(e)
            if st['ended']:
                break
            if not st['online'] and time.monotonic() - walked > 45:
                # no encounter yet: the wild Digimon wandered off, or the partner fell asleep (2.6: screens 11 B and
                # 14 ran into the night): the clock is held again, the partner woken (B keeps its sick bit) and the
                # tamer put back in front of slot 0, nearer each time (B's 260 can leave it behind a wall: screens 11 and 24)
                if len(row.get('rewalks', [])) >= 6:  # no fight comes on this screen (24: the tamer stands next to it)
                    heap_log(e, out, name)
                    raise RuntimeError(f"no encounter after {len(row['rewalks'])} re-walks: {row['rewalks'][-1]}")
                hold_clock(e, condition=c['condition'])
                e.run('pause')
                try:
                    near = max(100, c['approach'] - 60 * (len(row.get('rewalks', [])) + 1))
                    row.setdefault('rewalks', []).append(e.gs('approach', '0', str(near)).strip())
                finally:
                    e.run('resume')
                if 'section' in enc:
                    start_section(e, *enc['section'])
                walked = time.monotonic()
            if st['zero'] and 'image0' not in row:
                image = e.ram()[0x710000:0x710800]
                (out / 'image0.bin').write_bytes(image)
                row['image0'] = True
                if getattr(a, 'ram0', False):  # the referee's start state for this arena (wasm_triage/online_image.mjs)
                    (out / 'ram0.bin').write_bytes(e.ram())
                e.lua('OH.hold=false')
                heap_log(e, out, name)
            if getattr(a, 'stop_at', None) and st['hashes'] >= a.stop_at + 1 and 'ram_at' not in row:
                # the host sent no tick past stop_at: the whole RAM after that tick (the referee's diff, memdiff)
                e.wait(.5)
                (out / f'ram{a.stop_at}.bin').write_bytes(e.ram())
                row['ram_at'] = a.stop_at
                e.lua(f'OH.maxTicks={(a.limit or 5000) + 200}')
            if st['hashes'] >= getattr(a, 'early', 24) and 'early' not in row:
                # the images of the first ticks, before the ring wraps (slot = tick & 63)
                e.lua('OH.hold=true')
                e.wait(.5)
                (out / 'images-early.bin').write_bytes(e.ram()[0x710000:0x710000 + 64 * 0x800])
                row['early'] = status(e)['hashes']
                e.lua('OH.hold=false')
            if not st['online']:
                try:
                    e.press('CONFIRM', 8)  # the encounter's dialogue before the fight
                except AssertionError as x:  # the emulator stopped (its debugger breaks on a CPU exception)
                    regs = e.lua('local r=PCSX.getRegisters(); return string.format("pc %08x ra %08x", r.pc, r.GPR.n.ra)')
                    heap_log(e, out, name)
                    raise RuntimeError(f'the game stopped before the fight ({regs}): {x}') from x
            elif c['press'] and 5 < st['hashes'] < a.limit - 20:
                e.press(c['press'][presses % len(c['press'])], 6)
                presses += 1
            if 'offset' not in row and st['hashes'] > 200:
                row['offset'] = [e.peek('DRAWING_OFFSET_X', 'i'), e.peek('DRAWING_OFFSET_Y', 'i')]
            if 'fight_shot' not in row and st['hashes'] > 60:  # this client's view of the fight
                e.run('shot', str(out / 'fight.png'))
                row['fight_shot'] = st['hashes']
            e.wait(.5)
        else:
            raise AssertionError(f'{name}: the online fight did not end ({st})')
        row['presses'] = presses
        # the state images of the last 64 ticks (OL_IMAGE: slot tick & 63, 0x800 bytes each)
        (out / 'images.bin').write_bytes(e.ram()[0x710000:0x710000 + 64 * 0x800])
        row['bios_rand_from'] = e.lua('local s = "" for k, v in pairs(OH.randFrom or {}) do s = s .. k .. "=" .. v .. " " end '
                                      'return s')
        log = host_log(e)
        (out / 'host.log').write_text(log + '\n')
        hashes = [l for l in log.splitlines() if l.startswith('hash ')]
        (out / 'hashes.txt').write_text('\n'.join(hashes) + '\n')
        row.update(ticks=len(hashes), last=hashes[-1] if hashes else None,
                   end=[l for l in log.splitlines() if l.startswith('end ')],
                   orders=sum(1 for l in log.splitlines() if l.startswith('order ')),
                   # the BIOS's rand while the game's rand jumped to the session's (tick 0 to the end): must be 0;
                   # elsewhere (the field, the intro) it is called as always, which shows the count works
                   bios_rand=json.loads(e.lua('return string.format(\'{"in_fight":%d,"elsewhere":%d}\', OH.randHooked or 0, '
                                              '(OH.randOn or 0) + (OH.randOff or 0) - (OH.randHooked or 0))')),
                   rand_stub_after=f"{e.peek('rand', 'I'):08x}")
        for _ in range(200):
            if free(e): break
            e.press('CONFIRM', 8)
            e.wait(.25)
        row['free_after'] = free(e)
        row['after'] = kept(e)
        e.run('shot', str(out / 'after.png'))
    except BaseException as error:
        row['error'] = str(error)
        try:
            e.run('shot', str(out / 'failure.png'))
            (out / 'host-failure.log').write_text(host_log(e) + '\n')
        except Exception:
            pass
        raise
    finally:
        (out / 'client.json').write_text(json.dumps(row, indent=2) + '\n')
        stop_host(e)
        e.stop()
    print(json.dumps({k: v for k, v in row.items() if k != 'match'}), flush=True)
    return match, row


def pair(a):
    """Client A (fighter 0) then client B (fighter 1) on the same match and tick stream: their hashes must agree tick
    by tick and both must send the same end"""
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    match = bytes.fromhex(a.match.read_text().strip()) if a.match else None
    if match is not None:  # this run's tick limit and arena in a match built before
        m = bytearray(match)
        struct.pack_into('>I', m, 11, a.limit)
        struct.pack_into('>HH', m, 17, *a.half)
        match = bytes(m)
    if 'A' in a.clients:
        match, ra = client(a, out, 'A', match)
        (out / 'match.hex').write_text(match.hex() + '\n')
    if 'B' in a.clients:
        match = match or bytes.fromhex((out / 'match.hex').read_text().strip())
        client(a, out, 'B', match)
    ha = (out / 'A/hashes.txt').read_text().splitlines()
    hb = (out / 'B/hashes.txt').read_text().splitlines()
    ra = json.loads((out / 'A/client.json').read_text())
    rb = json.loads((out / 'B/client.json').read_text())
    first = next((i for i, (x, y) in enumerate(zip(ha, hb)) if x != y), None)
    result = dict(ticks=[len(ha), len(hb)], first_difference=None if first is None else [ha[first], hb[first]],
                  identical=first is None and len(ha) == len(hb), end=[ra.get('end'), rb.get('end')],
                  bios_rand=[ra.get('bios_rand'), rb.get('bios_rand')])
    result['ok'] = (result['identical'] and ra.get('end') == rb.get('end') and len(ra.get('end') or []) == 1
                    and all(r.get('bios_rand', {}).get('in_fight') == 0 and r.get('bios_rand', {}).get('elsewhere', 0) > 0
                            and r.get('rand_stub_after') == '240a00a0' and r.get('free_after') for r in (ra, rb)))
    (out / 'pair.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)
    return 0 if result['ok'] else 1


BRIDGE_LUA = ROOT / 'tools/dev/playtest/online_bridge.lua'
# what each client's real pad presses during a live fight: TRIANGLE/CIRCLE/CROSS are techniques 1-3, SQUARE the
# finisher, the d-pad moves (the server strips START and SELECT)
LIVE_PRESS = {'A': ['TRIANGLE', 'CIRCLE', 'CROSS', 'SQUARE', 'UP', 'CROSS'],
              'B': ['CIRCLE', 'CROSS', 'LEFT', 'TRIANGLE', 'START', 'SQUARE', 'SELECT']}


def relay_lines(path):
    try:
        return [l.split(' ', 1)[1] for l in path.read_text().splitlines() if ' ' in l]
    except FileNotFoundError:
        return []


def live(a):
    """Two emulators at once, each joined to the real online server by its own relay (server/online/cmd/online-relay
    and online_bridge.lua standing in for Horizon Play's link): client A makes the room and starts the match with the
    arena of --match, B joins; both walk into the fight and their real pads are pressed. The server's referee (the
    combat module, -referee-dir) runs the same fight. Both clients' hashes must be identical, no TDesync, and the
    clients' TEnd, the server's TResult and the referee's decision must agree."""
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    m = bytearray(bytes.fromhex(a.match.read_text().strip()))
    struct.pack_into('>HH', m, 17, *a.half)
    match = bytes(m)
    (out / 'match.hex').write_text(match.hex() + '\n')
    (out / 'room.txt').unlink(missing_ok=True)
    # --fighters: each player walks in with its own partner (the card's) and sends it as TFighter, as the lobby does;
    # the server puts it in the arena's fighter record (hub.composeFighter)
    specs = [fighter_spec(t) for t in a.fighters] if getattr(a, 'fighters', None) else None
    own = {n: dress_record(match[21 + 40 * i:61 + 40 * i], specs[i]) for i, n in enumerate('AB')} if specs else {}
    procs = []
    srv_port = a.port + 50
    url = f'ws://127.0.0.1:{srv_port}/ws'
    srv_log = open(out / 'server.log', 'w')
    procs.append(subprocess.Popen([str(a.server_bin), '-addr', f'127.0.0.1:{srv_port}', '-allow-dev', '-referee-dir',
                                   str(a.referee_dir), '-time-limit', f'{a.limit / a.tps:.2f}s', '-tps', str(a.tps)],
                                  stdout=srv_log, stderr=subprocess.STDOUT))
    emus, rows = {}, {}
    try:
        import threading

        def boot(name, port):
            c = CLIENTS[name]
            cdir = out / name
            cdir.mkdir(parents=True, exist_ok=True)
            e = Emu8(str(a.disc.resolve()), str(a.exe.resolve()), port, str(cdir / 'emu'))
            e.env['EMU_ARGS'] = '-8mb'
            for sym, (address, _, _) in elf_symbols(e.exe + '.elf').items():
                e.table.setdefault(sym, address)
            e.table['BIOS_RAND_SEED'] = 0x80008464
            emus[name] = e
            species = specs['AB'.index(name)]['species'] if specs else a.species
            e.start(str(card_fixture(cdir, 168, [0, 0, 0], species, False, c['quick'], c['language'])))
            assert e.continue_game() == 0, 'Continue failed'
            assert e.in_control()
            e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0',
                 'partner.para.condition=0', 'partner.para.age=1', 'partner.para.evoTimer=0',
                 'partner.para.remainingLifetime=1000', 'partner.stats.hp=1500', 'partner.stats.mp=1500',
                 'partner.stats.currentHP=1500', 'partner.stats.currentMP=1500', 'partner.stats.off=150',
                 'partner.stats.def=150', 'partner.stats.speed=150', 'partner.stats.brain=150')
            assert e.warp(a.screen), f'screen {a.screen} did not load'
            # again after the warp: a partner that fell asleep on the way (condition 64) does not start the fight
            e.gs('set', 'partner.para.condition=0', 'hour=10', 'minute=0')
            dress = put_dress(e) if specs else None
            for sym, data in c['pokes']:
                e.poke(sym, data)
            rows[name] = dict(client=name, port=port, before=kept(e), bridge=e.lua(f'return dofile("{BRIDGE_LUA}")'),
                              partner=e.peek('PARTNER_ENTITY', 'i'), dress_bytes=dress,
                              fighter=own[name].hex() if specs else None)

        errors = {}

        def guarded(fn, name, *args):
            try:
                fn(name, *args)
            except BaseException as error:  # noqa: BLE001 - reported below
                errors[name] = repr(error)

        threads = [threading.Thread(target=guarded, args=(boot, n, a.port + i)) for i, n in enumerate('AB')]
        for t in threads: t.start()
        for t in threads: t.join()
        if errors: raise AssertionError(f'boot: {errors}')
        for i, n in enumerate('AB'):
            role = ['-create', str(out / 'room.txt'), '-arena', str(out / 'match.hex')] if n == 'A' else ['-join', str(out / 'room.txt')]
            if specs:
                role += ['-fighter', own[n].hex()]
            procs.append(subprocess.Popen([str(a.relay_bin), '-server', url, '-emu', str(a.port + i), *role,
                                           '-log', str(out / f'relay-{n}.log')]))
        relays = procs[-2:]
        deadline = time.monotonic() + 60
        while not all(any(l.startswith('server matchstart') for l in relay_lines(out / f'relay-{n}.log')) for n in 'AB'):
            if time.monotonic() > deadline or any(p.poll() is not None for p in relays):
                raise AssertionError('no TMatchStart reached both relays')
            time.sleep(.2)
        time.sleep(1)  # the bridge has put it in the in ring

        def fight(name, _):
            e, c = emus[name], CLIENTS[name]
            row = rows[name]
            e.run('pause')
            try:
                e.gs('set', 'partner.para.condition=0')
                row['walk'] = e.gs('approach', '0', str(c['approach'])).strip()
            finally:
                e.run('resume')
            log = out / f'relay-{name}.log'
            presses = 0
            end = time.monotonic() + a.timeout
            while time.monotonic() < end:
                lines = relay_lines(log)
                if any(l.startswith('server result') for l in lines):
                    break
                online = any(l == 'game online true' or l.startswith('game online true') for l in lines)
                if not online:
                    e.press('CONFIRM', 8)
                else:
                    keys = LIVE_PRESS[name]
                    e.press(keys[presses % len(keys)], 6)
                    presses += 1
                e.wait(.4)
            else:
                raise AssertionError(f'{name}: no TResult')
            row['presses'] = presses
            for p in relays:
                try:
                    p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
            for _ in range(200):
                if free(e): break
                e.press('CONFIRM', 8)
                e.wait(.25)
            row['free_after'] = free(e)
            row['after'] = kept(e)
            e.run('shot', str(out / name / 'after.png'))

        threads = [threading.Thread(target=guarded, args=(fight, n, None)) for n in 'AB']
        for t in threads: t.start()
        for t in threads: t.join()
        rows['errors'] = errors
    finally:
        for p in procs[1:]:
            if p.poll() is None: p.terminate()
        time.sleep(11)  # the server logs the match's stats LateFrames (10 s) after its end
        procs[0].terminate()
        procs[0].wait(timeout=10)
        srv_log.close()
        for e in emus.values():
            try:
                e.stop()
            except Exception:
                pass
    res = {}
    for n in 'AB':
        lines = relay_lines(out / f'relay-{n}.log')
        hashes = [l[5:] for l in lines if l.startswith('game hash ')]
        (out / n / 'hashes.txt').write_text('\n'.join(hashes) + '\n')
        res[n] = dict(hashes=len(hashes), last=hashes[-1] if hashes else None,
                      end=[l[5:] for l in lines if l.startswith('game end ')],
                      result=[l[7:] for l in lines if l.startswith('server result')],
                      desync=[l[7:] for l in lines if l.startswith('server desync')],
                      start=[l[7:] for l in lines if l.startswith('server matchstart')],
                      ready=[l[11:] for l in lines if l.startswith('game ready')])
    ha, hb = (out / 'A/hashes.txt').read_text().splitlines(), (out / 'B/hashes.txt').read_text().splitlines()
    first = next((i for i, (x, y) in enumerate(zip(ha, hb)) if x != y), None)
    stats = [l for l in (out / 'server.log').read_text().splitlines() if ' match ' in l]
    result = dict(clients=res, rows=rows, identical=first is None and len(ha) == len(hb) and len(ha) > 0,
                  first_difference=None if first is None else [ha[first], hb[first]], server=stats)
    ends = res['A']['end']
    result['ok'] = bool(result['identical'] and ends and ends == res['B']['end'] and not res['A']['desync']
                        and not res['B']['desync'] and res['A']['result'] and res['A']['result'] == res['B']['result']
                        and stats and 'desyncs 0, client ends disagreeing 0' in stats[-1])
    (out / 'live.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}), flush=True)
    return 0 if result['ok'] else 1


def diff(a):
    x = a.a.read_text().splitlines()
    y = a.b.read_text().splitlines()
    for i, (p, q) in enumerate(zip(x, y)):
        if p != q:
            print(f'first difference at line {i + 1}: {p} | {q}')
            return 1
    if len(x) != len(y):
        print(f'same first {min(len(x), len(y))} ticks; lengths {len(x)} and {len(y)}')
        return 1
    print(f'identical: {len(x)} ticks, last {x[-1] if x else None}')
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('disc', type=Path)
    r.add_argument('--exe', required=True, type=Path)
    r.add_argument('--out', required=True, type=Path)
    r.add_argument('--language', type=int, choices=range(8), default=0)
    r.add_argument('--variants', default='base,stall,fast,jitter,lang,camera',
                   help='runs from the same online start: base, stall (ticks held 5 s once: the fight must wait), '
                        'fast (battle speed x2), jitter (ticks in bursts), lang (MOD_LANG poked to the next language), '
                        'camera (the scroll frames the pair)')
    r.add_argument('--state', type=Path, help='an online.state from an earlier run of the same disc: skip the walk-in')
    r.add_argument('--seed', type=int, default=0x1234567)
    r.add_argument('--ticks', type=int, default=6000)
    r.add_argument('--limit', type=int, default=0, help="the match's tick limit (0: none)")
    r.add_argument('--half', type=int, nargs=2, default=[900, 600], help="the arena's half sizes (world x, z)")
    r.add_argument('--port', type=int, default=39611)
    r.add_argument('--timeout', type=float, default=900)
    o = sub.add_parser('offline', help='the same fight with no host (2 MB unless --8mb): the AI fights as before')
    o.add_argument('disc', type=Path)
    o.add_argument('--exe', required=True, type=Path)
    o.add_argument('--out', required=True, type=Path)
    o.add_argument('--language', type=int, choices=range(8), default=0)
    o.add_argument('--8mb', dest='mb8', action='store_true')
    o.add_argument('--port', type=int, default=39611)
    o.add_argument('--timeout', type=float, default=600)
    q = sub.add_parser('pair', help='two clients (fighter 0 and fighter 1, every per-client setting different) on '
                       'one match and tick stream: their hashes must agree tick by tick')
    q.add_argument('disc', type=Path)
    q.add_argument('--exe', required=True, type=Path)
    q.add_argument('--out', required=True, type=Path)
    q.add_argument('--clients', default='AB', help='A, B or AB (B reuses OUT/match.hex)')
    q.add_argument('--match', type=Path, help='a match.hex to use instead of building it from client A')
    q.add_argument('--seed', type=int, default=0x1234567)
    q.add_argument('--limit', type=int, default=900, help="the match's tick limit")
    q.add_argument('--half', type=int, nargs=2, default=[900, 600], help="the arena's half sizes (world x, z)")
    q.add_argument('--trace-rand', type=int, nargs=2, help='log every rand call (and its caller) between these hashes')
    q.add_argument('--ram0', action='store_true', help="also keep each client's whole RAM at tick 0 (OUT/A/ram0.bin)")
    q.add_argument('--stop-at', type=int, help="hold the fight after this tick and keep the whole RAM (OUT/A/ramN.bin)")
    q.add_argument('--early', type=int, default=24,
                   help='hold the fight once this many hashes are in and keep the state images of the 64 ticks before')
    q.add_argument('--screen', type=int, default=0, help="the arena: a screen whose placed Digimon 0 is a wild fight")
    q.add_argument('--species', type=int, default=3, help="the partner's species on both cards (the walk-in)")
    q.add_argument('--fighters', nargs=2, metavar='SPEC',
                   help="each side's partner in the match: SPECIES[/M,M,M,M][/OFF,DEF,SPEED,BRAIN,HP,MP] (fighter 0, "
                        "fighter 1); the fight is dressed in them (online_dress.c, put in place as the lobby does)")
    q.add_argument('--no-rand-count', action='store_true',
                   help="no breakpoint on the BIOS's rand (it counts the calls; PCSX-Redux's Lua died in it on screens 3 and 15)")
    q.add_argument('--port', type=int, default=39611)
    q.add_argument('--timeout', type=float, default=1200)
    v = sub.add_parser('live', help='two emulators at once through the real server (relays) and its referee')
    v.add_argument('disc', type=Path)
    v.add_argument('--exe', required=True, type=Path)
    v.add_argument('--out', required=True, type=Path)
    v.add_argument('--match', required=True, type=Path, help="a match.hex whose arena has a start state in --referee-dir")
    v.add_argument('--referee-dir', required=True, type=Path, help='b2p.wasm and arena-HASH.img (online-server -referee-dir)')
    v.add_argument('--server-bin', required=True, type=Path, help='a built online-server')
    v.add_argument('--relay-bin', required=True, type=Path, help='a built online-relay')
    v.add_argument('--limit', type=int, default=3600, help="the match's tick limit (the server's -time-limit at --tps)")
    v.add_argument('--tps', type=int, default=20, help="the server's ticks per second")
    v.add_argument('--half', type=int, nargs=2, default=[900, 600], help="the arena's half sizes (world x, z)")
    v.add_argument('--screen', type=int, default=0, help="the match's screen (must be the match.hex's)")
    v.add_argument('--species', type=int, default=3, help="the partner's species (must be the match.hex's fighter 0)")
    v.add_argument('--fighters', nargs=2, metavar='SPEC',
                   help="each player's own partner (pair's --fighters): A's card holds the first, B's the second, and "
                        "each relay sends its own as TFighter")
    v.add_argument('--port', type=int, default=39611, help='emulator A; B is the next port, the server this + 50')
    v.add_argument('--timeout', type=float, default=1200)
    d = sub.add_parser('diff')
    d.add_argument('a', type=Path, help='hashes-*.txt')
    d.add_argument('b', type=Path)
    a = p.parse_args()
    if a.cmd == 'run':
        run(a)
    elif a.cmd == 'offline':
        offline(a)
    elif a.cmd == 'pair':
        sys.exit(pair(a))
    elif a.cmd == 'live':
        sys.exit(live(a))
    else:
        sys.exit(diff(a))


if __name__ == '__main__':
    main()
