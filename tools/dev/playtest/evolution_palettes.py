#!/usr/bin/env python3
"""The palettes an evolution fades and gives back, read from VRAM in the emulator: after the scene the tamer's palette
rows, the items' (224, 488), the poop's (96, 501) and the row at (272, 480) must be byte for byte what they were before
it, for every look of the tamer, after a cancel, and when the scene's VRAM copies of them read back as zeros (what an
emulator that returns nothing on a VRAM readback leaves: the tamer and the item icons black until a reset).

  evolution_palettes.py DISC.cue --exe EXE --out DIR [--target 26] [--looks all|none|NAME,...]
                        [--cases item,cancel,zeroed] [--case-looks NAME,...] [--language en]

Two parts:
  looks    for each look: the look is put on (modTamerRelook), then the copy of the tamer's palette its texture
           upload keeps (MOD_TAMER_CLUT, what the scene restores his rows from) is compared with VRAM. Quick, so every
           look that changes the palette is tried.
  cases    whole evolutions with some of the looks: item (the scene to the end), cancel (held before the new form
           shows: the partner's rows too), zeroed (the scene's copies of the tamer's rows and of the item rows are
           overwritten with zeros once it has taken them), zeroed-cancel (those and the partner's, then a cancel).
           The rows are compared with what they were before the scene.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.playtest.eggs import EggEmu
from tools.dev.playtest.qol import test_card
from tools.dev.playtest.evolution_cancel import button, pad, start, scene_tick, over
from tools.langpatch import elf_symbols

# MOD_TAMER_STATE: look, hair, face, shirt, its cloth, trousers, their cloth, shoes, their cloth, backpack, its cloth,
# skin (bits 1..) and small hands (bit 0)
LOOKS = {
    'original': [0] * 12,
    'cap': [0, 5] + [0] * 10,                        # the original tamer, his cap in a cloth colour
    'skin': [0] * 11 + [3 << 1],                     # the original tamer, another skin
    'cap-skin': [0, 9] + [0] * 9 + [5 << 1],
    'hands': [0] * 11 + [1],
    'face-girl': [0, 0, 1] + [0] * 9,                # the original model with the second face
    'bald': [1] + [0] * 11,
    'hair': [3, 7] + [0] * 10,
    'hair-girl': [4, 2, 1] + [0] * 8 + [1],
    'shirt': [2, 4, 0, 3, 5] + [0] * 7,
    'shirt-own': [2, 4, 0, 1, 0] + [0] * 7,          # garments with their own colours (colour 0)
    'dressed': [5, 11, 0, 6, 9, 2, 3, 0, 4, 0, 0, 2 << 1],
    'shoes-pack': [6, 1, 0, 0, 0, 0, 0, 5, 7, 2, 6, 0],
    'no-pack': [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0],   # the original shirt without its backpack
    'pack-colour': [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0],
    'sleeves': [7, 3, 0, 9, 2, 4, 1, 3, 2, 0, 0, 1 << 1],
    'everything': [12, 19, 1, 15, 15, 8, 15, 16, 15, 3, 15, 5 << 1 | 1],
}
CASE_LOOKS = ['original', 'cap-skin', 'dressed', 'hair-girl']

# (x, y, w, h): the tamer's rows, the rest of bank 0, downloadCLUT2's three, and for the record the partner's, the
# map's (CLUT1) and the people's (bank 1), which are still given back from the scene's VRAM copies
TAMER = (0, 488, 16, 8)
BANK0_REST = (0, 496, 16, 16)
ETC = [(272, 480, 16, 1), (96, 501, 16, 1), (224, 488, 16, 24)]
INFO = {'partner': (16, 488, 16, 24), 'map': (0, 480, 256, 7), 'people': (32, 488, 48, 24)}


def vram(e):
    raw = e.api('/api/v1/gpu/vram/raw')
    assert len(raw) == 1024 * 512 * 2, len(raw)
    return raw


def rect(raw, r):
    x, y, w, h = r
    return b''.join(raw[((y + j) * 1024 + x) * 2:((y + j) * 1024 + x + w) * 2] for j in range(h))


def rows(raw):
    out = {'tamer': rect(raw, TAMER), 'bank0-rest': rect(raw, BANK0_REST)}
    for i, r in enumerate(ETC):
        out[f'etc{i}'] = rect(raw, r)
    for k, r in INFO.items():
        out[k] = rect(raw, r)
    return out


def call(e, name, *args, limit=20):
    """calls a game function from gameLoop's entry (tools/dev/playtest/call_function.py) and returns v0"""
    gl = e.A('gameLoop'); v = [a & 0xFFFFFFFF for a in args] + [0] * (4 - len(args))
    lua = f"""
if CF and CF.bp then CF.bp:remove() end
CF = {{ done = false, phase = 0, saved = 0, out = 0 }}
CF.bp = PCSX.addBreakpoint({gl}, 'Exec', 4, 'evlpal', function()
  local r = PCSX.getRegisters()
  if CF.phase == 1 then
    CF.out = r.GPR.n.v0; r.GPR.n.ra = CF.saved; CF.phase = 2; CF.done = true
    CF.bp:remove()
    PCSX.pauseEmulator()
    return
  end
  if CF.phase == 0 then
    CF.saved = r.GPR.n.ra
    r.GPR.n.a0 = {v[0]}; r.GPR.n.a1 = {v[1]}; r.GPR.n.a2 = {v[2]}; r.GPR.n.a3 = {v[3]}
    r.GPR.n.ra = {gl}; r.pc = {e.A(name)}; CF.phase = 1
  end
end)
return 'armed'
"""
    path = Path(e.work) / 'call.lua'; path.write_text(lua)
    e.run('lua', f"dofile('{path}')"); e.run('resume')
    for _ in range(limit * 10):
        time.sleep(.1)
        if e.run('lua', 'return tostring(CF.done)').strip() == 'true':
            return int(e.run('lua', 'return CF.out').strip()) & 0xFFFFFFFF
    raise AssertionError(f'{name} never returned')


def put_look(e, state):
    e.poke('MOD_TAMER_STATE', bytes(state))
    call(e, 'modTamerRelook')          # leaves the emulator paused when it returns
    e.run('resume'); e.wait(1.5)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--target', type=int, default=26)
    p.add_argument('--looks', default='all')
    p.add_argument('--cases', default='item,cancel,zeroed,zeroed-cancel')
    p.add_argument('--case-looks', default=','.join(CASE_LOOKS))
    p.add_argument('--language', default='en', help='the save\'s language (ETCTIM.BIN has a copy in each): en es pt-br fr de it ja ca zh-hans id zh-hant')
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39264)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = EggEmu(a.disc, a.exe, a.port, str(out / 'emu'))
    os.makedirs(e.work, exist_ok=True)
    chinese = a.language.startswith('zh')               # Chinese runs only with 8 MB
    e.ram_mb = 8 if chinese else 2
    e.env['EMU_ARGS'] = '-interpreter -debugger' + (' -8mb' if chinese else '')  # breakpoints (the calls)
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    looks = list(LOOKS) if a.looks == 'all' else a.looks.split(',')
    results, ok = [], True
    try:
        language = ('en', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id', 'zh-hant').index(a.language)
        e.start(test_card(out, language=language))
        assert e.continue_game() == 0
        e.wait(5); assert e.in_control()
        assert e.peek('MOD_LANG', 'i') == language
        e.run('save', str(out / 'start.state'))
        # part 1: the copy the tamer's texture upload keeps (what the scene restores his rows from) against VRAM
        for look in (looks if a.looks != 'none' else []):
            e.run('load', str(out / 'start.state')); e.run('lua', 'PCSX.resumeEmulator()'); e.wait(1)
            put_look(e, LOOKS[look])
            raw = vram(e); ram = e.ram()
            n = e.peek('MOD_TAMER_CLUT+256', 'H', ram)
            copy = e.raw('MOD_TAMER_CLUT', 32 * n, ram)
            row = dict(part='looks', look=look, rows=n, same=copy == rect(raw, TAMER)[:32 * n])
            row['ok'] = n == 8 and row['same']
            ok &= row['ok']; results.append(row); print(json.dumps(row), flush=True)
        # part 2: whole evolutions
        name = button(e)
        for look in a.case_looks.split(','):
            for case in a.cases.split(','):
                e.run('load', str(out / 'start.state')); e.run('lua', 'PCSX.resumeEmulator()'); e.wait(1)
                put_look(e, LOOKS[look])
                e.wait(1)
                before = rows(vram(e))
                cancel = case in ('cancel', 'zeroed-cancel')
                start(e, a.target, cancel)
                if case.startswith('zeroed'):
                    scene_tick(e, 40)             # state 0 has its copies (taken at the overlay's start)
                    e.run('pause')
                    e.poke('EVL_D_80065398', b'\0' * 772)
                    e.poke('EVL_D_80064D50', b'\0' * 836)
                    if cancel:
                        e.poke('EVL_D_80065094', b'\0' * 772)   # the partner's, which a cancel gives back
                    e.run('resume')
                if cancel:
                    scene_tick(e, 60, falls=2 if case == 'zeroed-cancel' else 0)
                    pad(e, name, True)              # held until the scene takes it (a slow emulator needs longer)
                    for _ in range(40):
                        e.wait(.25)
                        if e.peek('EVL_cancelPhase', 'b') != 0:
                            break
                    pad(e, name, False)
                done = over(e)
                e.wait(2)
                after = rows(vram(e))
                row = dict(part='cases', look=look, case=case, over=done)
                for k in before:
                    row[k] = before[k] == after[k]
                    if before[k] != after[k]:
                        diff = [i // 2 for i in range(0, len(before[k]), 2) if before[k][i:i + 2] != after[k][i:i + 2]]
                        row[k + '-diff'] = f'{len(diff)} colours, first {diff[:6]}'
                row['bank0-rest-nonzero'] = any(before['bank0-rest'])
                need = ['tamer', 'etc0', 'etc1', 'etc2'] + (['partner'] if cancel else [])
                row['ok'] = done and all(row[k] for k in need) and (row['bank0-rest'] or not row['bank0-rest-nonzero'])
                e.run('shot', str(out / f'{look}-{case}.png'))
                ok &= row['ok']; results.append(row); print(json.dumps(row), flush=True)
    finally:
        (out / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
        e.stop()
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
