"""WereGurumon (484) is WereGarurumon (62) in other colours: the same model, rig and clips, a recoloured palette.

The model is WereGarurumon's record original (content/models/imports/models.json, entry "twin"). Only the texture
differs: `recolour` rewrites palette entries of WereGarurumon's own texture, so nothing of the game is stored here.
The pants are camouflage (a seeded pattern painted over the jeans pixels). The body turns black, the stripes and claw tips silver, the pants green and the sleeves (row 4) tan; the eye rows keep
their whites and turn orange and red to yellow; the teeth (row 3) and the skull on the pants stay as they are.
The silver tips of the head fur fade into the black, as the blue tips of WereGarurumon fade into its fur.
The fur tufts on the torso (shoulders and lower back) are removed; the head, the vertices and the clip programs are
untouched.
"""
import colorsys
import math
import random
import struct

from mmd import TMD, Tim4

from tools.models.nativecopy import hsv, pack

SLEEVE_ROW = 4
EYE_ROWS = (2, 9)
TEETH_ROWS = (3, 6, 7)      # the whites of these rows stay (teeth, skull)


def _make(h, s, v):
    return pack(0, *colorsys.hsv_to_rgb(h, s, v))


def _black(v, low):
    return _make(0, 0, 0.03 + 0.30 * max(0, (v - low) / (1 - low)))


def _entry(row, colour):
    """The new colour of one palette entry."""
    h, s, v = hsv(colour)
    stp = colour & 0x8000
    if row == SLEEVE_ROW:                # dark olive or neutral entries turn tan, the brown pads stay
        if (0.1 < h < 0.25 and s < 0.16 and v <= 0.7) or (s < 0.05 and 0.1 < v < 0.7):
            return stp | _make(0.09, 0.45, min(0.85, 0.2 + v * 1.3))
        return colour
    if row in EYE_ROWS:                  # only orange and red turn yellow, the whites stay
        if (h < 0.1 or h > 0.95) and s > 0.5 and v > 0.25:
            return stp | _make(0.14, 0.95, min(1, v + 0.35))
        if 0.66 <= h < 0.8 and s >= 0.55 and v < 0.55:
            return stp | _make(0, 0, min(1, 0.45 + v * 0.9))
        if 0.6 <= h < 0.8:
            return stp | _black(v, 0.45)
        return colour
    if 0.5 < h < 0.66 and s > 0.25:      # pants green
        return stp | _make(0.38, 0.8, 0.04 + 0.5 * v)
    if 0.66 <= h < 0.8:
        if s >= 0.55 and v < 0.55:       # stripes and tips turn silver
            return stp | _make(0, 0, min(1, 0.45 + v * 0.9))
        if v >= 0.5:                     # the body turns black
            return stp | _black(v, 0.45)
        return stp | _make(0, 0, 0.02 + 0.3 * v)
    if 0.1 < h < 0.25 and s < 0.16 and v > 0.3 and row not in TEETH_ROWS:
        return stp | _black(v, 0.3)
    return colour


def recolour(texture):
    """WereGarurumon's TIM bytes -> WereGurumon's."""
    tim = Tim4(texture)
    for r, row in enumerate(tim.pal):
        for i, colour in enumerate(row):
            if colour:
                row[i] = _entry(r, colour)
    return tim.to_bytes()


# Camouflage pants: the jeans pixels of the leg faces (bones 10, 11, 12, 15 and 16, whose objects are 9, 10, 11, 14, 15)
# on palette row 7 are repainted with a seeded blotch pattern in four greens and a tan.
LEG_OBJECTS = (9, 10, 11, 14, 15)
JEANS_ROW = 7
JEANS = (0, 1, 2, 4, 6)                  # palette entries of the jeans
CAMO = {0: (0.25, 0.6, 0.20), 1: (0.27, 0.5, 0.38), 2: (0.12, 0.38, 0.62), 4: (0.07, 0.6, 0.25), 6: (0.27, 0.5, 0.38)}
SEED = 7
DARK = {0: 0.08, 1: 0.16}                # palette row 6 entries 0 and 1 (shading of the fingers and feet): near black


def _blur(a, sigma):
    """`a` (rows of floats) blurred with a wrapped Gaussian, rows then columns (standard library only)."""
    k = int(sigma * 3)
    w = [math.exp(-x * x / (2 * sigma * sigma)) for x in range(-k, k + 1)]
    total = sum(w)
    w = [x / total for x in w]
    h, n = len(a), len(a[0])
    rows = [[sum(w[j] * r[(x + j - k) % n] for j in range(2 * k + 1)) for x in range(n)] for r in a]
    return [[sum(w[j] * rows[(y + j - k) % h][x] for j in range(2 * k + 1)) for x in range(n)] for y in range(h)]


def _quantile(values, q):
    """The q-quantile of `values`, interpolated linearly."""
    v = sorted(values)
    pos = q * (len(v) - 1)
    lo = int(pos)
    return v[lo] + (v[min(lo + 1, len(v) - 1)] - v[lo]) * (pos - lo)


def _pattern(tim):
    """Which jeans entry each pixel of the 256x128 texture gets: [row][column] of 0, 2, 1 or 4."""
    rng = random.Random(SEED)
    noise = [[[rng.random() for _ in range(256)] for _ in range(128)] for _ in range(2)]
    big, small = _blur(noise[0], 2.2), _blur(noise[1], 1.2)
    f = [[big[y][x] + 0.5 * small[y][x] for x in range(256)] for y in range(128)]
    flat = [v for r in f for v in r]
    q = [_quantile(flat, x) for x in (0.2, 0.4, 0.8)]
    return [[0 if v < q[0] else 2 if v < q[1] else 1 if v < q[2] else 4 for v in r] for r in f]


def camouflage(model, tim):
    """Repaint the jeans pixels under the leg faces of `model` (MMD bytes) in `tim` (a Tim4)."""
    tmd = TMD.parse(model, struct.unpack_from('<I', model, 0)[0])
    pick = _pattern(tim)
    for pal, colour in CAMO.items():
        tim.pal[JEANS_ROW][pal] = tim.pal[JEANS_ROW][pal] & 0x8000 | _make(*colour)
    for i, value in DARK.items():
        tim.pal[6][i] = tim.pal[6][i] & 0x8000 | _make(0, 0, value)
    for oi in LEG_OBJECTS:
        for prim in tmd.objects[oi].prims:
            d = prim.decode()
            if not d['uv'] or (d['cba'] >> 6) - tim.cy != JEANS_ROW:
                continue
            for corners in [(0, 1, 2)] + ([(1, 3, 2)] if len(d['verts']) == 4 else []):
                us = [d['uv'][k][0] for k in corners]
                vs = [d['uv'][k][1] for k in corners]
                for y in range(min(vs), max(vs) + 1):
                    for x in range(min(us), max(us) + 1):
                        if tim.idx[y * 256 + x] in JEANS:
                            tim.idx[y * 256 + x] = pick[y][x]


# The head fur (palette row 1 on the head's object, bone 2): WereGarurumon's tips are its palette entries 1 and 4 and
# fade into the blue ramp beside them. Here the tips run from silver to grey and three more greys continue the fade into
# the black fur. Those three take entries of the row whose recoloured colour another entry already has. Only the faces
# that reach behind the bone's origin (mane, ears, crest) fade: the stripes of the muzzle and forehead stay sharp.
HEAD_OBJECT = 1
FUR_ROW = 1
TIP = {1: 240, 4: 208}                   # palette entry -> silver level of the tip
FUR = (7, 8, 10, 12, 13, 14, 15)         # the entries of the fur beside it
FADE = ((3, 168), (9, 128), (11, 80))    # (entry, level), one pixel of fade each
SAME = {3: 7, 9: 7, 11: 10}              # what their pixels use instead


def _silver(level):
    """A bright grey with a faint cool cast, which reads as metal rather than as white fur or blue."""
    return pack(0, (level - 8) / 255, level / 255, min(248, level + 8) / 255)


def _pixels(uv):
    """The texture pixels (y * 256 + x) inside a face's UVs, edges included."""
    out = set()
    for a, b, c in [uv[:3]] + ([(uv[1], uv[3], uv[2])] if len(uv) == 4 else []):
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if not area:
            continue
        for y in range(min(a[1], b[1], c[1]), max(a[1], b[1], c[1]) + 1):
            for x in range(min(a[0], b[0], c[0]), max(a[0], b[0], c[0]) + 1):
                if all(((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) * area >= 0
                       for p, q in ((a, b), (b, c), (c, a))):
                    out.add(y * 256 + x)
    return out


def fade_tips(model, tim):
    """Shade the edge of the head's silver tips into the black fur, in `tim` (a recoloured Tim4)."""
    tmd = TMD.parse(model, 8)
    head, fur, others = set(), set(), set()
    for oi, obj in enumerate(tmd.objects):
        for prim in obj.prims:
            d = prim.decode()
            if not d['uv']:
                continue
            pixels = _pixels(d['uv'])
            if (d['cba'] >> 6) - tim.cy != FUR_ROW:
                others |= pixels
                continue
            fur |= pixels
            if oi == HEAD_OBJECT and any(tmd.obj_verts(oi)[v][2] >= 0 for v in d['verts']):
                head |= pixels
    for i in fur - others:
        tim.idx[i] = SAME.get(tim.idx[i], tim.idx[i])
    head -= others
    edge = {i for i in head if tim.idx[i] in TIP}
    free = {i for i in head if tim.idx[i] in FUR}
    for entry, level in FADE:
        near = {i + step for i in edge for step in (-256, -1, 1, 256)} & free
        for i in near:
            tim.idx[i] = entry
        free -= near
        edge = near
        tim.pal[FUR_ROW][entry] = tim.pal[FUR_ROW][entry] & 0x8000 | _silver(level)
    for entry, level in TIP.items():
        tim.pal[FUR_ROW][entry] = tim.pal[FUR_ROW][entry] & 0x8000 | _silver(level)


# The fur tufts of the shoulders and lower back: double-sided sheets on the torso's object (bone 21), laid over its
# closed body, so dropping their faces leaves no hole.
TORSO_OBJECT = 20
TUFT_ROW = 1
TUFT_U, TUFT_V = (108, 131), (8, 39)     # the tufts' block of the texture
TUFT_FACES = 8


def shave(model, tim):
    """`model` (MMD bytes) without the torso's fur tufts; `tim` (a Tim4) places the palette rows."""
    off_anim = struct.unpack_from('<I', model, 4)[0]
    tmd = TMD.parse(model, 8)

    def tuft(prim):
        d = prim.decode()
        return (bool(d['uv']) and (d['cba'] >> 6) - tim.cy == TUFT_ROW
                and all(TUFT_U[0] <= u <= TUFT_U[1] and TUFT_V[0] <= v <= TUFT_V[1] for u, v in d['uv']))

    torso = tmd.objects[TORSO_OBJECT]
    keep = [p for p in torso.prims if not tuft(p)]
    if len(torso.prims) - len(keep) != TUFT_FACES:
        raise ValueError(f'WereGurumon: {len(torso.prims) - len(keep)} tuft faces on the torso, not {TUFT_FACES}')
    torso.prims = keep
    body = tmd.build()
    return struct.pack('<II', 8, 8 + len(body)) + body + model[off_anim:]


def make(model, texture):
    """WereGarurumon's (MMD, TIM) -> WereGurumon's: the palette recolour, then the camouflage pants and the faded tips, and no torso tufts."""
    tim = Tim4(recolour(texture))
    camouflage(model, tim)
    fade_tips(model, tim)
    return shave(model, tim), tim.to_bytes()
