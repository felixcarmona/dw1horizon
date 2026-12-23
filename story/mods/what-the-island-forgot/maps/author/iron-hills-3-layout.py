#!/usr/bin/env python3
"""Authoring of the third Iron Hills screen (screen 319, files IRON03, 640x768), run by hand (needs numpy and cv2): the
art is the team's picture (Panon's winding Iron Hills map, art/full/iron-hills-3-1072x1467.png: its middle 5:6, full
width, resampled to 640x768) and the track is segmented from it by colour: the red sandstone (hue red, saturated) is rock,
everything else connected to the track is ground, small holes (stones, patches of bare earth) are ground, and the
terrace ledges with the machinery stay rock because the red face encloses them. What stands on the track is blocked
by the traced polygons (BLOCKED), and the two ends of the track are the exits. Writes maps/iron-hills-3-data.json
for the build-time recipe maps/iron-hills-3.py, and OUT_DIR/IRON03-zones.png (green: the real reach, blue: exit
tiles, white: arrival points).

    python3 author/iron-hills-3-layout.py OUT_DIR
"""

# Allow both direct script execution and package imports.
import sys as _image_sys
from pathlib import Path as _ImagePath
_image_sys.path.insert(0, str(next(p for p in _ImagePath(__file__).resolve().parents if (p / 'tools').is_dir())))
import json, os, sys
import numpy as np, cv2
from tools.image import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from mapbase import base_map, Cam, MOD, check_arrivals
from maps import reach

ART_FULL = os.path.join(MOD, 'art', 'full', 'iron-hills-3-1072x1467.png')   # the team's picture; the 640x768 art is its middle 5:6
ART = os.path.join(MOD, 'art', 'iron-hills-3.png')
DATA = os.path.join(MOD, 'maps', 'iron-hills-3-data.json')
CHECKPOINT = os.environ.get('SAM_CHECKPOINT', os.path.join(MOD, '..', '..', '..', 'build', 'new-maps', 'models', 'sam_vit_h_4b8939.pth'))
CAMERA = (7000, 46)                                     # the pass's eye and lens, 46 degrees down for the tall screen
PROJECTION = 1200
W, H = 640, 768
BLOCKED = {}                                           # polygons for what the colour cut misses (none needed for this art)
EXIT_S = (0, 738, 640, 768)                           # box: the bottom edge, back down to 318
EXIT_N = (400, 0, 620, 22)                              # box: the top edge, on up the pass (320, when it exists)
EXITS = [
    {'warp': 0, 'target': (318, 1), 'spawn_px': (250, 690), 'face_px': (320, 500)},    # from 318: at the bottom, facing the hill
    {'warp': 1, 'target': (320, 0), 'spawn_px': (500, 60), 'face_px': (300, 250)},     # from 320: at the top, facing down
]


def ground_mask(im):
    hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV).astype(int)
    h, sat = hsv[..., 0], hsv[..., 1]
    rock = (((h < 12) | (h > 170)) & (sat > 120)).astype(np.uint8)
    rock = cv2.morphologyEx(rock, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    rock = cv2.morphologyEx(rock, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    return cv2.morphologyEx(1 - rock, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))


def main(out):
    os.makedirs(out, exist_ok=True)
    full = Image.open(ART_FULL).convert('RGB'); w0, h0 = full.size; hh = round(w0 * 6 / 5); y0 = (h0 - hh) // 2
    im = np.array(full.crop((0, y0, w0, y0 + hh)).resize((W, H), Image.LANCZOS))
    floor = ground_mask(im)
    n, lbl, st, _ = cv2.connectedComponentsWithStats(1 - floor)                             # small holes (stones, patches of bare earth) are ground
    for i in range(1, n):
        x, y, w, h = st[i, :4]
        if x > 0 and y > 0 and x + w < W and y + h < H and st[i, cv2.CC_STAT_AREA] < 2500: floor[lbl == i] = 1
    for poly in BLOCKED.values(): cv2.fillPoly(floor, [np.array(poly, np.int32)], 0)
    n, lbl, st, _ = cv2.connectedComponentsWithStats(floor)
    if n > 1: floor = (lbl == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    print(f'floor pixels {int(floor.sum())}')

    m = base_map('GIAS07', *CAMERA); m.projection = PROJECTION; cam = Cam(m)
    col = [0x80] * 10000
    for tx, tz, u, v in cam.tiles():
        if u is None or not (0 <= u < W and 0 <= v < H): continue
        if floor[v, u]:
            col[tz * 100 + tx] = 0
            for k, (bx0, by0, bx1, by1) in enumerate((EXIT_S, EXIT_N)):
                if bx0 <= u <= bx1 and by0 <= v <= by1: col[tz * 100 + tx] = 110 + k
    m.collision = col
    for e in EXITS:
        x, z = cam.world(*e['spawn_px']); e['spawn_world'] = (x, z)
        m.warps[e['warp']].update({'x': x, 'z': z, 'rotation': cam.rotation((x, z), cam.world(*e['face_px'])),
                                   'targetMap': e['target'][0], 'targetExit': e['target'][1]})
    for _ in range(5):                                      # pockets where the tamer could never move again (hollows at the rock edge) are blocked
        traps = reach.trap_tiles(m)
        if not traps: break
        print(f'  blocking trap tiles {sorted(traps)}')
        for tx, tz in traps: col[tz * 100 + tx] = 0x80
        m.collision = col
    check_arrivals(m, 'IRON03')
    R = reach.from_spawn_coordinates(m, starts=[EXITS[0]['spawn_world']])
    for e in EXITS:
        x, z = e['spawn_world']
        if (round(x / 10) * 10, round(z / 10) * 10) not in R: sys.exit(f'the spawn of warp {e["warp"]} at {x},{z} (px {cam.pixel(x, z)}) is not reachable')
    for k in (110, 111):
        tiles = [(i % 100, i // 100) for i, c in enumerate(col) if c == k]
        if not any((tx * 100 - 4950 + dx, 4950 - tz * 100 + dz) in R for tx, tz in tiles for dx in (-50, 0, 50) for dz in (-50, 0, 50)):
            sys.exit(f'no exit tile of value {k} is reachable')
    json.dump({'camera': list(CAMERA), 'projection': PROJECTION, 'collision': col, 'warps': m.warps}, open(DATA, 'w'))
    print(f'IRON03: free tiles {col.count(0)}, exit tiles {col.count(110)} south + {col.count(111)} north, reach {len(R)}, '
          f'spawns {[(e["spawn_world"], m.warps[e["warp"]]["rotation"]) for e in EXITS]}')
    for name, px in [('enemy a', (320, 640)), ('enemy b', (300, 345)), ('enemy c', (360, 150))]:
        x, z = cam.world(*px); tx, tz = int(x / 100) + 50 - (1 if x < 0 else 0), 49 - int(z / 100) + (1 if z < 0 else 0)
        print(f'  {name} px {px} -> world ({x}, {z}) tile ({tx},{tz}) {"free" if not col[tz * 100 + tx] & 0x80 else "BLOCKED"}')
    bg = np.array(Image.open(ART).convert('RGB'))
    rp = np.zeros((H, W), np.uint8); ex = np.zeros((H, W), np.uint8)
    for x, z in R:
        p = cam.pixel(x, z)
        if p and 0 <= p[0] < W and 0 <= p[1] < H: rp[p[1], p[0]] = 1
    for tx, tz, u, v in cam.tiles():
        if u is not None and 110 <= col[tz * 100 + tx] < 120 and 0 <= u < W and 0 <= v < H: cv2.circle(ex, (u, v), 4, 1, -1)
    rp = cv2.dilate(rp, np.ones((3, 3), np.uint8)); ov = bg.copy(); ov[rp > 0] = (0, 200, 0); ov[ex > 0] = (0, 80, 255)
    img = (bg * 0.55 + ov * 0.45).astype(np.uint8)
    for e in EXITS: cv2.circle(img, cam.pixel(*e['spawn_world']), 4, (255, 255, 255), -1)
    Image.fromarray(img).resize((W * 2, H * 2), Image.NEAREST).save(os.path.join(out, 'IRON03-zones.png'))


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
