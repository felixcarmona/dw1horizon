#!/usr/bin/env python3
"""Audit laboratory storage and every allocated object relocation into it.

Usage: python3 tools/lab_storage_check.py build/decomp-int
Run for each language's native tree after building (the tree is the prepared decompilation with the series applied). Object relocations
cover anonymous literals that have no symbol in xref.py's linked address graph.
"""
import struct
import sys
from pathlib import Path

from xref import Elf


def check(tree):
    native = tree / 'build/us/psx/gcc'
    obj = Elf(native / 'src/main/mod_lab.c.o')
    linked = Elf(native / 'SLUS_010.32.elf')
    locations = {}
    for name, _, _, _, index in linked.syms:
        if 0 < index < len(linked.sh):
            locations.setdefault(name, set()).add(linked.sh[index]['name'])
    cache = {'.bss.labTextHash': 40, '.bss.labTextWidth': 20}  # each row's hash and width, not a copy
    moved = {'.rodata.LAB_FIELDS', '.rodata.LAB_HOME_TEXT', '.rodata.LAB_NUMBER_LINES', *cache}
    if '.rodata' in obj.byname:
        moved.add('.rodata')  # Some language banks need no anonymous literal pool.
    for name in sorted(moved):
        section = obj.sh[obj.byname[name]]
        if name not in cache:
            assert not section['flags'] & 1, (name, 'must be compiler read-only data')
        else:
            assert section['type'] == 8 and section['size'] == cache[name], (name, section['size'])
        print(f'{name}: {section["size"]} bytes')
    for name in ('LAB_FIELDS', 'LAB_HOME_TEXT', 'LAB_NUMBER_LINES', 'labTextHash', 'labTextWidth'):
        assert locations[name] == {'.MENU'}, (name, locations[name])
    for name in ('modRosterTick', 'modRosterRenderCaption', 'modRosterTickCaption',
                 'MOD_LAB_EVO_TARGETS'):
        assert locations[name] == {'.main'}, (name, locations[name])
    assert locations['modRosterText'] == {'.bss'}
    captions = [name for name in locations if name.startswith('ROSTER_') or name == 'LEVEL_TEXT' or name.startswith('LEVEL_TEXT.')]
    assert len(captions) == 7, captions
    for name in captions:
        assert locations[name] == {'.main'}, (name, locations[name])
    references = 0
    for rel in obj.sh:
        if rel['type'] != 9:
            continue
        source = obj.sh[rel['info']]
        if not source['flags'] & 2:
            continue  # Debug records do not execute or survive in the game.
        for offset in range(rel['off'], rel['off'] + rel['size'], rel['entsize']):
            site, info = struct.unpack_from('<II', obj.d, offset)
            symbol = obj.syms[info >> 8]
            if not 0 < symbol[4] < len(obj.sh):
                continue
            target = obj.sh[symbol[4]]['name']
            if target not in moved:
                continue
            origin = source['name']
            if origin.startswith('.text.'):
                function = origin[len('.text.'):]
                # modLabFieldPtr is resident on purpose (the Cheats-row patch freed MENU's last sector with it); only
                # MENU code calls it (xref.py refs ELF modLabFieldPtr), so LAB_FIELDS is loaded whenever it runs
                allowed = {'.main'} if function == 'modLabFieldPtr' else {'.MENU'}
                assert locations[function] == allowed, (origin, target, locations[function])
            else:
                assert origin in moved, (origin, target, 'resident data retains a pointer')
            print(f'  {origin}+0x{site:x} -> {target} (reloc {info & 255})')
            references += 1
    assert references
    print(f'PASS: {references} allocated relocations; only MENU code/data reaches moved storage')


def check_chart(tree):
    native = tree / 'build/us/psx/gcc'
    obj = Elf(native / 'src/main/game_menu.c.o')
    linked = Elf(native / 'SLUS_010.32.elf')
    locations = {name: linked.sh[index]['name']
                 for name, _, _, _, index in linked.syms if 0 < index < len(linked.sh)}
    moved = {section['name'] for section in obj.sh
             if section['name'].startswith('.rodata.CHART_POPUP_')}
    moved.add('.rodata.CHART_STAT_NAMES')
    # The target-time/lifetime chart adds four immutable captions to the original 31.
    assert {'.rodata.CHART_POPUP_TIME', '.rodata.CHART_POPUP_WAIT',
            '.rodata.CHART_POPUP_LIFE', '.rodata.CHART_POPUP_SPECIAL'} <= moved
    assert len(moved) >= 35, moved  # the original 31 captions + 4; later popups add more, never fewer
    assert locations['chartCardLine'] == '.main'
    # Patch 0299 reserves MENU space for scrolling by keeping these helpers resident.
    for helper in ('chartMark', 'chartButton', 'chartRange', 'chartNumber'):
        sections = {section for name, section in locations.items()
                    if name == helper or name.startswith(helper + '.')}
        assert sections == {'.main'}, (helper, sections)
    for name in moved:
        section = obj.sh[obj.byname[name]]
        assert not section['flags'] & 1, (name, 'must be read-only')
        assert locations[name.removeprefix('.rodata.')] == '.MENU', name
    for name in ('chartCardBuild', 'chartCardRender', 'chartCardPrompt'):
        assert locations[name] == '.MENU', name
    for name, section in locations.items():
        if name == 'chartAppend' or name.startswith('chartAppend.'):
            assert section == '.MENU', (name, section)
    references = 0
    for rel in obj.sh:
        if rel['type'] != 9:
            continue
        source = obj.sh[rel['info']]
        if not source['flags'] & 2:
            continue
        for offset in range(rel['off'], rel['off'] + rel['size'], rel['entsize']):
            site, info = struct.unpack_from('<II', obj.d, offset)
            symbol = obj.syms[info >> 8]
            if not 0 < symbol[4] < len(obj.sh):
                continue
            target = obj.sh[symbol[4]]['name']
            if target not in moved:
                continue
            origin = source['name']
            if origin.startswith('.text.'):
                assert locations[origin.removeprefix('.text.')] == '.MENU', (origin, target)
            else:
                assert origin in moved, (origin, target, 'resident pointer')
            references += 1
    assert references
    print(f'PASS: chart modal: {len(moved)} read-only sections, {references} allocated relocations; only MENU reaches storage')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
    check_chart(Path(sys.argv[1]))
