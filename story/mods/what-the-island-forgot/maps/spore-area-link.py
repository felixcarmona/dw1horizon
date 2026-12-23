#!/usr/bin/env python3
"""Mt. Panorama Spore Area (MIHA03, screen 21): put the unused variant between the Spore Area (MIHA05, 233) and the Plains (MIHA01, 19).

The original walks 233 straight to 19 (233 exit 2 <-> 19 exit 2) and nothing ever enters 21. All three Spore Area screens
have the same shape: a south door and a north door, 21 and 233 on the same side. So 233's north door (its exit 2) now
leads to 21's south door (21 exit 0, which led back to Path Thru Mt. Panorama, a screen only 233 reaches); 21's north-west
door (exit 2, spawn above the 19 exit 2 door) still leads to the Plains; and the Plains' south door (19 exit 2) now
enters 21's north-west door instead of 233. 21's north-east door (exit 1 -> 19 exit 1) is left as the original has it.
Only the target fields change; spawns, headings, collision and Digimon stay the player's own. The exit slots of
content/maps (MIHA03: exit 9, Birdramon's landing) are applied as the maps without a recipe get them (content.build_map).

    python3 spore-area-link.py OUT_DIR       writes OUT_DIR/MIHA05.MAP, MIHA03.MAP and MIHA01.MAP (they replace the disc's)
"""
import os
import sys
from mapbase import extracted, dwmap, check_arrivals
from maps import reach
import content

SPORE, VARIANT, PLAINS = 233, 21, 19
# file -> [(exit, original target, new target)]
LINKS = {
    'MIHA05': [(2, (PLAINS, 2), (VARIANT, 0))],
    'MIHA03': [(0, (18, 1), (SPORE, 2))],
    'MIHA01': [(2, (SPORE, 2), (VARIANT, 2))],
}


def repair(name, data):
    m = dwmap.MapFile(data)
    for slot, old, new in LINKS[name]:
        w = m.warps[slot]
        if (w['targetMap'], w['targetExit']) != old:
            raise ValueError(f'{name}: exit {slot} is not the original one: {(w["targetMap"], w["targetExit"])}')
        w['targetMap'], w['targetExit'] = new
    content.apply_map_warps(m, (content.load_maps().get(name) or {}).get('warps', []), name)
    check_arrivals(m, name, traps=False)               # the original arrivals stay free and off their own exit tiles
    return m.build()


def joins(m, a, b):
    """Can the tamer walk from the arrival of exit a to a tile that triggers exit b?"""
    R = reach.from_spawn_coordinates(m, starts=[(m.warps[a]['x'], m.warps[a]['z'])])
    tiles = {(reach.col(x), reach.row(z)) for x, z in R}
    return any(m.collision[tz * 100 + tx] == 110 + b for tx, tz in tiles)


def main(out):
    os.makedirs(out, exist_ok=True)
    for name in LINKS:
        with open(extracted(name) + '.MAP', 'rb') as f:
            data = repair(name, f.read())
        with open(os.path.join(out, name + '.MAP'), 'wb') as f:
            f.write(data)
        if name == 'MIHA03':                            # in the new chain the room joins its south door to the north-west one
            m = dwmap.MapFile(data)
            if not (joins(m, 0, 2) and joins(m, 2, 0)):
                sys.exit('MIHA03: the south and north-west doors are not joined')
        print(f'{name}: {LINKS[name]}')


if __name__ == '__main__':
    main(sys.argv[1])
