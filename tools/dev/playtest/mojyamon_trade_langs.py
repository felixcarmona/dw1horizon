#!/usr/bin/env python3
"""Open Mojyamon's trade list (Freezeland, script 129) once per language and keep a screenshot of each.

  xvfb-run -a python3 tools/dev/playtest/mojyamon_trade_langs.py DISC --exe EXE --out OUT [--langs en,ja,zh-hans]
The game starts on a field card, switches the language the way the options menu does (modSetLanguage), warps to
screen 134 and runs the Mojyamon section; the list must open, and the screenshot shows the header and the item rows.
"""
import argparse
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.playtest.birdramon_recruitment import field_card
from tools.dev.playtest.training_evolution import call
from tools.dev.playtest.ogre_tunnel import call as call_at_loop
from tools.dev.playtest.mojyamon_daily import counts, talk
from tools.langpatch import elf_symbols
import struct

CODES = ('en', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id', 'zh-hant')  # MOD_LANG order


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True)
    p.add_argument('--port', type=int, default=42177)
    p.add_argument('--out', type=Path, default=Path('build/mojyamon-trade-langs'))
    p.add_argument('--keeper', action='store_true', help='open the Item Keeper (screen 211), whose headings are cut the same way, instead of the trade list')
    p.add_argument('--langs', default='en,ja,zh-hans')
    p.add_argument('--card', type=Path, default=ROOT / 'tools/dev/saves/corpus/20261027-d2796814.mcd')
    a = p.parse_args()
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', a.port))
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    for code in a.langs.split(','):
        lang = CODES.index(code)
        e = Emu(a.disc, a.exe, a.port, str(out / f'emu-{code}'))
        for name, (addr, _, _) in elf_symbols(a.exe + '.elf').items(): e.table.setdefault(name, addr)
        e.env['EMU_ARGS'] = '-interpreter -debugger' + (' -8mb' if code.startswith('zh') else '')
        try:
            card = out / f'{code}.mcd'
            e.start(field_card(str(a.card), str(card), partner_type=4))
            e.run('lua', f"MT_MOV=PCSX.addBreakpoint({e.A('playMovie')},'Exec',4,'skip-intro',function() PCSX.getRegisters().GPR.n.a1=0 end)")
            assert e.continue_game() == 0, 'Continue failed'
            call(e, 'modSetLanguage', lang); e.run('resume'); e.wait(2)
            assert e.in_control()
            assert e.peek('MOD_LANG', 'i') == lang, 'the save did not start in ' + code
            e.gs('set', 'hour=10', 'minute=0', 'gametime_running=0')
            e.poke('INVENTORY', struct.pack('<30h', 69, 46, *([-1]*28)) + bytes([5, 3] + [0]*28) + bytes(30) + bytes([10]))
            if a.keeper:
                e.gs('trigger', '51', '1')
                assert e.warp(211) and e.in_control()
                call_at_loop(e, 'callScriptSection', [171, 81, 1])
                for _ in range(3):
                    e.wait(1.5); e.press('CONFIRM', 6)
                e.wait(3)
                e.run('shot', str(out / f'keeper-{code}.png'))
            else:
                assert e.warp(134), 'Freezeland screen did not load'
                assert e.in_control()
                e.run('lua', f"MT={{lists=0}}; PCSX.addBreakpoint({e.A('createMojyaTradeMenu')},'Exec',4,'mojya',function() MT.lists=MT.lists+1 end)")
                talk(e)
                e.wait(1)
                e.run('shot', str(out / f'trade-{code}.png'))
                ram = e.ram(); lines = e.peek('TEXTBOX_LINES_PTR', 'I', ram) - 0x80000000
                with open(out / f'lines-{code}.txt', 'w') as f:  # rows 9 to 0xe of the text box, 64 bytes each
                    for row in range(9, 0xf):
                        f.write(f'{row:#x} {bytes(ram[lines + row * 64:lines + row * 64 + 64]).hex(" ")}\n')
            print(code, 'ok', flush=True)
        finally:
            e.stop()


if __name__ == '__main__':
    main()
