#!/usr/bin/env python3
"""Native Forest, the big field (MAYO03, screen 2): the way south to the Root Clearing (screen 314), through the gap
between the bushes on the field's bottom edge.

The field's grass already reaches the bottom edge between the bush at the left and the hedge. The pale tuft fringe
that fills the gap there is covered at build time with ground texture taken from the player's own background a
little higher up (two offsets, one mirrored, a smooth noise mask, a feathered edge, brightness matched to the ground
just above), so the gap reads as a passage. The patch is computed from the player's pixels and pasted with the palette
kept, so the evening and night palettes follow by index; nothing of the game's picture is in this repository. Exit 4 of the map (unused by the game) leads to the
clearing; the two bottom rows of the gap trigger it; the arrival from the clearing is four rows inside the field,
facing north.

    python3 mayo03-south.py OUT_DIR        writes OUT_DIR/MAYO03.MAP and MAYO03.TFS (they replace the disc's)
"""
import math, os, sys
from mapbase import extracted, Cam, dwmap, MOD, check_arrivals, bg
from maps import reach
from hunter_sightings import mark_sighting

EXIT_TILES = [(tx, tz) for tz in (71, 72) for tx in range(39, 43)]   # the bottom of the gap, right of the tuft of grass
SPAWN = (39, 67)                                        # tile of the arrival from the clearing
ROTATION = 0                                            # facing +Z: into the field
WARP = 4                                                # the first unused slot
TARGET = (314, 0)                                       # the Root Clearing's north path
FRINGE = [(151, 603), (270, 603), (268, 614), (256, 622), (252, 640), (150, 640)]   # the tuft fringe, on the 768x640 background
PAD = 10                                                # room around the polygon for the feathered edge


def _noise(w, h, seed=1, cell=12):
    """Smooth deterministic noise 0..1 over w x h (a coarse random grid, smoothstep interpolation), then contrast x4."""
    gw, gh = w // cell + 2, h // cell + 2; st = seed * 2654435761 & 0xFFFFFFFF; g = []
    for _ in range(gw * gh):
        st = (st * 1664525 + 1013904223) & 0xFFFFFFFF; g.append((st >> 8) / 16777216.0)
    out = []
    for y in range(h):
        fy = y / cell; y0 = int(fy); ty = fy - y0; ty = ty * ty * (3 - 2 * ty); row = []
        for x in range(w):
            fx = x / cell; x0 = int(fx); tx = fx - x0; tx = tx * tx * (3 - 2 * tx)
            a = g[y0 * gw + x0] * (1 - tx) + g[y0 * gw + x0 + 1] * tx
            b = g[(y0 + 1) * gw + x0] * (1 - tx) + g[(y0 + 1) * gw + x0 + 1] * tx
            row.append(min(1.0, max(0.0, ((a * (1 - ty) + b * ty) - 0.5) * 4 + 0.5)))
        out.append(row)
    return out


def _mask(poly, x0, y0, w, h, sigma=3.0):
    """The polygon as 0..1 over a w x h box at (x0, y0), 4x4 supersampled and blurred (gaussian sigma)."""
    def inside(px, py):
        c = False; n = len(poly)
        for i in range(n):
            ax, ay = poly[i]; bx, by = poly[(i + 1) % n]
            if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay): c = not c
        return c
    m = [[sum(inside(x0 + x + (i + .5) / 4, y0 + y + (j + .5) / 4) for i in range(4) for j in range(4)) / 16.0
          for x in range(w)] for y in range(h)]
    r = int(sigma * 3); k = [math.exp(-(i * i) / (2 * sigma * sigma)) for i in range(-r, r + 1)]; t = sum(k); k = [v / t for v in k]
    tmp = [[sum(k[i + r] * row[min(w - 1, max(0, x + i))] for i in range(-r, r + 1)) for x in range(w)] for row in m]
    return [[sum(k[i + r] * tmp[min(h - 1, max(0, y + i))][x] for i in range(-r, r + 1)) for x in range(w)] for y in range(h)]


def fringe_patch(m, t, png):
    """Writes the RGBA patch that covers the fringe (ground texture from the player's own rows higher up) to `png`;
    returns its top-left pixel."""
    W, H, idx = t.image_indices(m)
    pal = t.palette_rgb(0)
    px = lambda x, y: pal[idx[y % H][x % W]][:3]
    xs = [p[0] for p in FRINGE]; ys = [p[1] for p in FRINGE]
    x0, y0 = min(xs) - PAD, min(ys) - PAD; w, h = max(xs) - x0 + PAD, H - y0           # to the picture's bottom edge
    poly = [(x, y + PAD) if y >= H else (x, y) for x, y in FRINGE]                       # the mask's clamp keeps the bottom edge covered
    mk = _mask(poly, x0, y0, w, h)
    nz = _noise(w, h)
    src = []
    for y in range(h):
        row = []
        for x in range(w):
            X, Y = x0 + x, y0 + y
            a = px(X, Y - 60); b = px(W - 1 - ((X - 100) % W), Y - 72)                   # two offsets, the second mirrored
            n = nz[y][x]; row.append([a[c] * n + b[c] * (1 - n) for c in range(3)])
        src.append(row)
    ref = [0.0] * 3; cnt = 0
    for y in range(585, 600):
        for x in range(150, 260):
            for c, v in enumerate(px(x, y)): ref[c] += v
            cnt += 1
    ref = [v / cnt for v in ref]
    sm = [0.0] * 3; cnt = 0
    for y in range(600 - y0, H - y0):
        for x in range(150 - x0, 260 - x0):
            for c in range(3): sm[c] += src[y][x][c]
            cnt += 1
    gain = [ref[c] / (sm[c] / cnt) * 0.97 for c in range(3)]
    rows = []
    for y in range(h):
        r = bytearray()
        for x in range(w):
            k = mk[y][x]
            if k < 0.02: r += bytes(4); continue
            o = px(x0 + x, y0 + y)
            r += bytes([min(255, max(0, int(round(o[c] * (1 - k) + src[y][x][c] * gain[c] * k)))) for c in range(3)] + [255])
        rows.append(bytes(r))
    dwmap.png_write(png, w, h, rows, mode='RGBA')
    return x0, y0


def main(out):
    os.makedirs(out, exist_ok=True)
    src = extracted('MAYO03')
    m0 = dwmap.MapFile(open(src + '.MAP', 'rb').read()); t0 = dwmap.TfsFile(open(src + '.TFS', 'rb').read())
    patch = os.path.join(out, 'MAYO03-fringe.png')
    ax, ay = fringe_patch(m0, t0, patch)
    try:
        m = bg([src + '.MAP', src + '.TFS', os.path.join(out, 'MAYO03.TFS'), '--paste', patch, str(ax), str(ay)])
    finally:
        os.remove(patch)
    cam = Cam(m)
    col = list(m.collision)
    for tx, tz in EXIT_TILES: col[tz * 100 + tx] = 110 + WARP
    m.collision = col
    sx, sz = (SPAWN[0] - 50) * 100 + 50, (49 - SPAWN[1]) * 100 + 50
    m.warps[WARP].update({'x': sx, 'z': sz, 'rotation': ROTATION, 'targetMap': TARGET[0], 'targetExit': TARGET[1]})
    mark_sighting(m, 'MAYO03')
    check_arrivals(m, 'MAYO03')
    open(os.path.join(out, 'MAYO03.MAP'), 'wb').write(m.build())
    R = reach.from_spawn_coordinates(m, starts=[(m.warps[0]['x'], m.warps[0]['z'])])          # from the arrival from MAYO01
    if (sx, sz) not in R: sys.exit('the arrival from the clearing is not reachable')
    if not any((tx * 100 - 4950 + dx, 4950 - tz * 100 + dz) in R for tx, tz in EXIT_TILES for dx in (-50, 0, 50) for dz in (-50, 0, 50)):
        sys.exit('the south gap is not reachable')
    print(f'MAYO03: south exit tiles {len(EXIT_TILES)}, spawn px {cam.pixel(sx, sz)}, reach {len(R)}')


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
