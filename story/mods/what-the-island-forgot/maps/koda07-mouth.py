#!/usr/bin/env python3
"""Ancient Speedy Region, Meteormon's crater (KODA07, screen 86): a cleft in the rock of the crater's north rim, the
second mouth of the Bone Field (screen 306), the way back from the field through the fast-time region.

The cleft is our own picture (art/koda07-mouth.png, with transparency; made with Nano Banana on a 5x enlargement of
the rim and cut out of its answer: only the opening and its broken stone sides, feathered). It is laid over the
player's own KODA07 background at build time; nothing of the game's background is in this folder. Exit 1 of the map
(unused by the game) is the arrival from the Bone Field. The mouth tiles are step trigger 0; the arrival from the
field is three tiles into the crater, facing south. The cleft is always visible; the story opens it only after the
field has been visited.

    python3 koda07-mouth.py OUT_DIR        writes OUT_DIR/KODA07.MAP and KODA07.TFS (they replace the disc's)
"""
import glob, json, math, os, sys
from mapbase import extracted, Cam, dwmap, MOD, ROOT, check_arrivals, bg
from maps import reach

MOUTH_PNG = os.path.join(MOD, 'art', 'koda07-mouth.png')
MOUTH_AT = (146, 24)                                    # top-left of the picture on the 384x384 background
MOUTH_TILES = [(tx, tz) for tz in range(34, 37) for tx in range(48, 51)]   # the foot of the cleft, in the rim
SPAWN = (55, 39)                                        # east of unbeaten Meteormon and of Nanimon: outside both body boxes
ROTATION = 2048                                         # facing -Z: into the crater
STEP = 0                                                # KODA07 has no original step triggers
TARGET = (306, 1)                                       # the Bone Field's north exit


def main(out):
    os.makedirs(out, exist_ok=True)
    src = extracted('KODA07')
    m = bg([src + '.MAP', src + '.TFS', os.path.join(out, 'KODA07.TFS'),
            '--paste', MOUTH_PNG, str(MOUTH_AT[0]), str(MOUTH_AT[1])])
    cam = Cam(m)
    col = list(m.collision)
    for tx, tz in MOUTH_TILES: col[tz * 100 + tx] = 51 + STEP
    m.collision = col
    sx, sz = (SPAWN[0] - 50) * 100 + 50, (49 - SPAWN[1]) * 100 + 50
    m.warps[1].update({'x': sx, 'z': sz, 'rotation': ROTATION, 'targetMap': TARGET[0], 'targetExit': TARGET[1]})
    check_arrivals(m, 'KODA07')
    open(os.path.join(out, 'KODA07.MAP'), 'wb').write(m.build())
    # Neither Meteormon (until he is beaten) nor Nanimon (after) may trap the arrival or seal the return route: each is
    # checked alone, and the arrival must stand clear of his body box (a talk starts on touch, so inside it the tamer is stuck).
    for species in (113, 171):
        npc = next(n for n in m.digimon if n['type'] == species)
        radius = json.load(open(glob.glob(os.path.join(ROOT, f'content/species/{species}-*.json'))[0]))['model']['radius']
        if math.hypot(sx - npc['posX'], sz - npc['posZ']) < radius + 150:
            sys.exit(f'the arrival from the Bone Field stands inside the body box of Digimon {species}')
        R = reach.reach(m, starts=[(m.warps[0]['x'], m.warps[0]['z'])], footprints=[(npc['posX'], npc['posZ'], radius)])
        if (sx, sz) not in R: sys.exit(f'the arrival from the Bone Field is not reachable with Digimon {species} present')
    if not any((tx * 100 - 4950 + dx, 4950 - tz * 100 + dz) in R for tx, tz in MOUTH_TILES for dx in (-50, 0, 50) for dz in (-50, 0, 50)):
        sys.exit('the cleft is not reachable')
    print(f'KODA07: cleft step tiles {len(MOUTH_TILES)}, spawn px {cam.pixel(sx, sz)}, reach {len(R)}')


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
