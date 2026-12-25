"""The arenas of the cups after the original's: one slot per arena after the banners in STDDAT/GRADE/NEWCUPS.BIN.

    python3 -m tools.cup_arenas size                        # the model's size
    python3 -m tools.cup_arenas import NAME DIR             # DIR's generated pictures to content/arenas/NAME (Pillow)
    python3 -m tools.cup_arenas fine NAME [CLIFF.png|"" [DITHER [SHARPEN]]]   # b.png as the fine picture, a.png and c.png for its palette

One slot per new cup, in cup order (content/arenas/arenas.json, which also describes each arena's pictures for the
generator). A slot is TIM_SECTORS of textures then TMD_SECTORS of model, read by STD_loadArenaAssets in place of the
File City arena's. Both stay within what the File City arena (STDDAT/T_TOGI) takes: its textures
go to the same video memory and its model to the same heap block, so a new arena costs no memory.

The model is ours, made here: a round floor with a medallion at the centre, a low wall round it, eight pillars and a
cliff with a dark sky. Its three objects play the parts of the File City arena's, so the game draws it with that
arena's renderer: object 0 the floor and the wall (drawn finer in the champion scene), object 1 what stands above
(the File City arena's lights; here the pillars), object 2 everything round it.

The textures are the generator's art (content/arenas/<name>/), kept as three pictures that share one palette of 256
colours, the size of the places the File City arena's textures take in video memory:
    a.png 256x240  floor tile (0,0)-(127,127), medallion (128,0)-(255,127), wall (0,128)-(255,239)
    b.png 256x120  cliff; the fine kind ("backdrop_fine" in arenas.json, see fine_backdrop) is 256x240, 4 bits a texel
    c.png 128x120  pillar; with "split_medallion" in arenas.json, the medallion's left half instead (no pillar is drawn),
                   and the medallion's place in a.png holds its right half
`import` makes them from the generator's five pictures (floor.png, medallion.png, wall.png, cliff.png, pillar.png).
No Pillow, no downloads to pack them: the player's build packs them too.
"""
import json
import math
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in (ROOT, os.path.join(ROOT, 'tools')):
    if path not in sys.path:
        sys.path.insert(0, path)
ART = os.path.join(ROOT, 'content', 'arenas')
SECTOR = 2048
TIM_SECTORS = 54                # STD_ARENA_TIM_SECTORS: T_TOGI.TIM is 109376 bytes
TMD_SECTORS = 13                # STD_ARENA_TMD_SECTORS: the heap block T_TOGI.TMD takes (26264 bytes, rounded)
SLOT_SECTORS = TIM_SECTORS + TMD_SECTORS
_ENTRIES = json.load(open(os.path.join(ART, 'arenas.json')))['arenas']
ARENAS = [a.get('same_as', a['name']) for a in _ENTRIES]   # cup order
# arenas whose medallion is stored in two halves, for twice the texels across (see floor_object)
SPLIT_MEDALLION = {a['name'] for a in _ENTRIES if a.get('split_medallion')}
# arenas that give the cliff's lower levels, the ones on screen, more of its picture (see surround_object)
BACKDROP_ROWS = {a['name']: a['backdrop_rows'] for a in _ENTRIES if a.get('backdrop_rows')}
# arenas whose cliff picture is the fine kind (see fine_backdrop): 256x240 texels of 4 bits instead of 256x120 of 8
FINE = {a['name'] for a in _ENTRIES if a.get('backdrop_fine')}
# The fine picture's texture rows, top of the cliff first: how many go to each of the cliff's levels (top level first),
# and the rows where the picture changes to the next 16-colour palette (a band takes one). 120 must be a cut: the
# picture's upper 120 rows are in one texture page and the lower 120 in the next.
FINE_TIERS = [24, 56, 96, 64]
FINE_BANDS = [0, 24, 80, 120, 176, 208, 240]

# Video memory: the rectangles T_TOGI.TIM fills (x in 16-bit units), all 8-bit textures on one palette.
PAGES = {'a': ((512, 0), (256, 240)), 'b': ((640, 0), (256, 120)), 'c': ((640, 120), (128, 120))}
CLUT_XY = (512, 254)
TSB = {'a': 8 | 0x80, 'b': 10 | 0x80, 'c': 10 | 0x80}       # texture page, 8-bit
CBA = (CLUT_XY[1] << 6) | (CLUT_XY[0] >> 4)
FINE_TSB = (10, 11)                                          # the fine picture's two pages, 4-bit: x = 640 and 704
FINE_ROWS_PER_PAGE = 120


def band_cba(group):
    """The 4-bit palette of the fine picture: entries 16 * group .. 16 * group + 15 of the shared palette."""
    return (CLUT_XY[1] << 6) | ((CLUT_XY[0] >> 4) + group)
# Regions (page, u0, v0, u1, v1), inclusive texel bounds.
FLOOR = ('a', 0, 0, 127, 127)
MEDALLION = ('a', 128, 0, 255, 127)
WALL = ('a', 0, 128, 255, 239)
CLIFF = ('b', 0, 0, 255, 119)
PILLAR = ('c', 0, 120, 127, 239)

# Shape (PlayStation units, y down, the floor at 0). The fight's area and collision are the original's (B_TOGI.ATR):
# the floor reaches the File City arena's cage at 3120.
SEGMENTS = 24
MEDALLION_R = 1000
# The last ring passes under the wall, so no gap shows at its foot. No ring between 2300 and 2800: the camera of the
# bracket circles at 2890, and a corner there lands more than 663 lines below the centre of the picture without
# leaving the range the game drops polygons at; in the lower of the two display buffers that is past the last line a
# coordinate holds, and the polygon is drawn across the picture every other frame. The File City arena's rings are
# at 2000 and 3100.
FLOOR_RINGS = [1000, 1600, 2200, 3260]
WALL_R, WALL_H, WALL_T = 3120, 560, 200
# The cup's opening shot and the bracket look from about 5150 out and 3430 up (GS_VIEWPOINT, measured), from outside
# the room as in the File City arena (its walls stand at 4000): the cliff near that camera shows it its back, which
# is not drawn. Nothing may stand beside or behind that camera (it flickers across the picture), so the pillars
# keep to the half across from it.
TERRACE_R, TERRACE_RINGS = 4400, 1
PILLARS, PILLAR_R, PILLAR_W, PILLAR_H = 8, 3950, 380, 2400
CLIFF_SEGMENTS, CLIFF_TIERS, CLIFF_H = 16, 4, 4200
SKY_TOP = -6500
SKY = [(72, 66, 70), (36, 33, 38), (14, 13, 18)]   # the vault's shade (128 = as drawn): cliff top, middle, top


class Mesh:
    def __init__(self):
        self.verts, self.index, self.prims = [], {}, []

    def v(self, x, y, z):
        key = (int(round(x)), int(round(y)), int(round(z)))
        if key not in self.index:
            self.index[key] = len(self.verts)
            self.verts.append(key)
        return self.index[key]

    def quad(self, p, uv, region, color=(128, 128, 128), toward=None, cba=None, tsb=None):
        """p: four points in the PlayStation quad order (0 1 / 2 3); the side facing the point `toward` is drawn.
        color: one colour, or one per corner (the texture is multiplied by it, 128 = as drawn)."""
        page = region[0]
        colors = list(color) if isinstance(color[0], (tuple, list)) else [color] * 4
        p, both = facing(p, list(zip(uv, colors)), toward)
        uv, colors = [t[0] for t in both], [t[1] for t in both]
        flat = all(c == colors[0] for c in colors)       # one colour: the flat kind, 12 bytes smaller
        colors = colors[:1] if flat else colors
        self.prims.append(dict(mode=0x2D if flat else 0x3D, flag=1, uv=[tuple(int(round(c)) for c in t) for t in uv],
                               cba=CBA if cba is None else cba, tsb=TSB[page] if tsb is None else tsb,
                               colors=[tuple(c) + (0,) for c in colors], verts=[self.v(*q) for q in p]))

    def tri(self, p, uv, region, color=(128, 128, 128), toward=None, cba=None, tsb=None):
        page = region[0]
        colors = list(color) if isinstance(color[0], (tuple, list)) else [color] * 3
        p, both = facing(p, list(zip(uv, colors)), toward)
        uv, colors = [t[0] for t in both], [t[1] for t in both]
        self.prims.append(dict(mode=0x35, flag=1, uv=[tuple(int(round(c)) for c in t) for t in uv],
                               cba=CBA if cba is None else cba, tsb=TSB[page] if tsb is None else tsb,
                               colors=[tuple(c) + (0,) for c in colors], verts=[self.v(*q) for q in p]))


def facing(p, extra, toward):
    """The quad or triangle with its order swapped if needed so that the side facing `toward` is the one drawn: the
    drawn side is the one (v1-v0)x(v2-v0) points away from (as in the File City arena's floor and cage)."""
    if toward is None:
        return p, extra
    e1 = [p[1][i] - p[0][i] for i in range(3)]
    e2 = [p[2][i] - p[0][i] for i in range(3)]
    n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
    c = [sum(q[i] for q in p) / len(p) for i in range(3)]
    if sum(n[i] * (toward[i] - c[i]) for i in range(3)) <= 0:
        return p, extra
    if len(p) == 4:
        order = [1, 0, 3, 2]
    else:
        order = [0, 2, 1]
    return [p[i] for i in order], [extra[i] for i in order]


ABOVE = (0, -20000, 0)
CENTRE = (0, -800, 0)


def ring(r, k, n, y=0):
    a = 2 * math.pi * k / n
    return (r * math.sin(a), y, r * math.cos(a))


def piece(region, i, n, j, m):
    """The corners' texture coordinates of the piece (i of n across, j of m down) of a region: the picture repeats
    seamlessly, so neighbouring quads that take the next pieces continue it."""
    _, u0, v0, u1, v1 = region
    w, h = (u1 + 1 - u0) // n, (v1 + 1 - v0) // m
    ua, va = u0 + w * i, v0 + h * j
    return [(ua, va), (ua + w - 1, va), (ua, va + h - 1), (ua + w - 1, va + h - 1)]


def floor_object(split=False):
    m = Mesh()
    _, u0, v0, u1, v1 = MEDALLION
    cu, cv, ru, rv = (u0 + u1) / 2, (v0 + v1) / 2, (u1 - u0) / 2, (v1 - v0) / 2
    uv = lambda p: (cu + p[0] / MEDALLION_R * ru, cv + p[2] / MEDALLION_R * rv)
    half = MEDALLION_R // 2
    for k in range(SEGMENTS):
        a, b = ring(half, k, SEGMENTS), ring(half, k + 1, SEGMENTS)
        m.tri([(0, 0, 0), b, a], [uv((0, 0, 0)), uv(b), uv(a)], MEDALLION, toward=ABOVE)
        c, d = ring(MEDALLION_R, k, SEGMENTS), ring(MEDALLION_R, k + 1, SEGMENTS)
        m.quad([b, a, d, c], [uv(b), uv(a), uv(d), uv(c)], MEDALLION, toward=ABOVE)
    if split:
        # each half of the disc takes a whole picture, the right one from the medallion's place and the left one from
        # the pillar's. SEGMENTS / 2 polygons of the ring fall on each side: none crosses x = 0.
        for i, p in enumerate(m.prims):
            right = i // 2 < SEGMENTS // 2
            u0, v0, rv = (128, MEDALLION[2], 127) if right else (PILLAR[1], PILLAR[2], PILLAR[4] - PILLAR[2])
            p['uv'] = [(int(round(u0 + (m.verts[j][0] + (0 if right else MEDALLION_R)) / MEDALLION_R * 127)),
                        int(round(v0 + (m.verts[j][2] / MEDALLION_R + 1) / 2 * rv))) for j in p['verts']]
            p['tsb'] = TSB[MEDALLION[0] if right else PILLAR[0]]
    # The picture spans two segments and two of the inner rings, about 9 units a texel: finer, its lines shimmer as
    # the camera moves (no mipmaps on the PlayStation). The outer ring is as long as two and takes the picture whole.
    for i, (r0, r1) in enumerate(zip(FLOOR_RINGS, FLOOR_RINGS[1:])):
        for k in range(SEGMENTS):
            p = [ring(r0, k, SEGMENTS), ring(r0, k + 1, SEGMENTS), ring(r1, k, SEGMENTS), ring(r1, k + 1, SEGMENTS)]
            uv = piece(FLOOR, k % 2, 2, i % 2, 2) if i < len(FLOOR_RINGS) - 2 else piece(FLOOR, k % 2, 2, 0, 1)
            m.quad([p[1], p[0], p[3], p[2]], uv, FLOOR, toward=ABOVE)
    return wall_object(m)


def wall_object(m):
    """The low wall round the floor, in the floor's object: drawn behind the fighters whatever the camera."""
    _, u0, v0, u1, v1 = WALL
    top = v0 + 14
    for k in range(SEGMENTS):
        a0, a1 = ring(WALL_R, k, SEGMENTS), ring(WALL_R, k + 1, SEGMENTS)
        t0, t1 = ring(WALL_R, k, SEGMENTS, -WALL_H), ring(WALL_R, k + 1, SEGMENTS, -WALL_H)
        # a quarter of the picture per segment: about the floor's texel size, finer than that shimmers
        ua = u0 + 64 * (k % 4)
        ub = ua + 63
        m.quad([t0, t1, a0, a1], [(ua, top), (ub, top), (ua, v1), (ub, v1)], WALL, toward=CENTRE)   # the inner face
        o0, o1 = ring(WALL_R + WALL_T, k, SEGMENTS, -WALL_H), ring(WALL_R + WALL_T, k + 1, SEGMENTS, -WALL_H)
        m.quad([o0, o1, t0, t1], [(ua, v0), (ub, v0), (ua, top), (ub, top)], WALL, toward=ABOVE)    # the capstones
    return m


def pillar_object():
    m = Mesh()
    _, u0, v0, u1, v1 = PILLAR
    u1 = u0 + 31                # a quarter of the picture across a face: broad bands, fine ones shimmer
    h = PILLAR_W / 2
    for k in ():                # no pillars: the bracket camera sweeps through wherever they stand and draws them huge
        a = 2 * math.pi * k / PILLARS
        cx, cz = PILLAR_R * math.sin(a), PILLAR_R * math.cos(a)
        corners = [(cx + dx * math.cos(a) + dz * math.sin(a), cz - dx * math.sin(a) + dz * math.cos(a))
                   for dx, dz in ((-h, -h), (h, -h), (h, h), (-h, h))]
        tiers = 3
        for f in range(4):
            (x0, z0), (x1, z1) = corners[f], corners[(f + 1) % 4]
            for t in range(tiers):
                ya, yb = -PILLAR_H * (t + 1) / tiers, -PILLAR_H * t / tiers
                out = (2 * (x0 + x1) / 2 - cx, 0, 2 * (z0 + z1) / 2 - cz)
                m.quad([(x0, ya, z0), (x1, ya, z1), (x0, yb, z0), (x1, yb, z1)],
                       [(u0, v0), (u1, v0), (u0, v1), (u1, v1)], PILLAR, toward=(out[0], (ya + yb) / 2, out[2]))
        top = [(x, -PILLAR_H, z) for x, z in corners]
        m.quad([top[0], top[1], top[3], top[2]], [(u0, v0), (u1, v0), (u0, v0 + 20), (u1, v0 + 20)], PILLAR, toward=ABOVE)
    return m


def fine_pieces(tiers=None, bands=None):
    """The fine picture cut into the pieces one polygon takes: (tier counted from the foot, first row, end row, group,
    page, v of the first row), rows counted from the top of the picture. A piece lies in one tier, one band (one
    16-colour palette) and one texture page."""
    tiers, bands = tiers or FINE_TIERS, bands or FINE_BANDS
    assert sum(tiers) == bands[-1] == 2 * FINE_ROWS_PER_PAGE and len(tiers) == CLIFF_TIERS
    tier_cuts = [sum(tiers[:i]) for i in range(len(tiers) + 1)]
    cuts = sorted(set(tier_cuts) | set(bands) | {FINE_ROWS_PER_PAGE})
    out = []
    for r0, r1 in zip(cuts, cuts[1:]):
        tier = CLIFF_TIERS - 1 - max(i for i, c in enumerate(tier_cuts[:-1]) if c <= r0)
        group = max(i for i, c in enumerate(bands[:-1]) if c <= r0)
        page = r0 // FINE_ROWS_PER_PAGE
        out.append((tier, r0, r1, group, page, r0 - page * FINE_ROWS_PER_PAGE))
    return out


def surround_object(rows=None, fine=False):
    """rows: the cliff picture's row at each of its CLIFF_TIERS + 1 levels, foot first; None, evenly spread.
    fine: the cliff picture is the 4-bit one (fine_backdrop): its rows go to the levels as FINE_TIERS says, not rows."""
    m = Mesh()
    n = CLIFF_SEGMENTS
    radii = [FLOOR_RINGS[-1] - 10 + (TERRACE_R + 70 - FLOOR_RINGS[-1]) * i // TERRACE_RINGS for i in range(TERRACE_RINGS + 1)]
    for r0, r1 in zip(radii, radii[1:]):
        for k in range(n):
            p = [ring(r0, k, n), ring(r0, k + 1, n), ring(r1, k, n), ring(r1, k + 1, n)]
            m.quad([p[1], p[0], p[3], p[2]], piece(FLOOR, k % 2, 2, 0, 1), FLOOR, (96, 96, 96), toward=ABOVE)
    _, u0, v0, u1, v1 = CLIFF
    rows = rows or [v1 - (v1 - v0) * t // CLIFF_TIERS for t in range(CLIFF_TIERS + 1)]
    for k in range(n):
        # the picture once from the foot to the top of the cliff, half its width per segment
        ua, ub = u0 + (u1 + 1 - u0) * (k % 2) // 2, u0 + (u1 + 1 - u0) * (k % 2 + 1) // 2 - 1
        if fine:
            cuts = [sum(FINE_TIERS[:i]) for i in range(CLIFF_TIERS + 1)]
            for tier, r0, r1, group, page, v in fine_pieces():
                a, b = cuts[CLIFF_TIERS - 1 - tier], cuts[CLIFF_TIERS - tier]
                ytop, ybot = -CLIFF_H * (tier + 1) / CLIFF_TIERS, -CLIFF_H * tier / CLIFF_TIERS + (60 if tier == 0 else 0)
                ya, yb = (ytop + (ybot - ytop) * (r - a) / (b - a) for r in (r0, r1))
                p0, p1 = ring(TERRACE_R, k, n, ya), ring(TERRACE_R, k + 1, n, ya)
                q0, q1 = ring(TERRACE_R, k, n, yb), ring(TERRACE_R, k + 1, n, yb)
                m.quad([p0, p1, q0, q1], [(ua, v), (ub, v), (ua, v + r1 - r0 - 1), (ub, v + r1 - r0 - 1)], CLIFF, toward=CENTRE,
                       cba=band_cba(group), tsb=FINE_TSB[page])
            continue
        for t in range(CLIFF_TIERS):
            ya, yb = -CLIFF_H * (t + 1) / CLIFF_TIERS, -CLIFF_H * t / CLIFF_TIERS + (60 if t == 0 else 0)
            p0, p1 = ring(TERRACE_R, k, n, ya), ring(TERRACE_R, k + 1, n, ya)
            q0, q1 = ring(TERRACE_R, k, n, yb), ring(TERRACE_R, k + 1, n, yb)
            va, vb = rows[t + 1], rows[t]
            m.quad([p0, p1, q0, q1], [(ua, va), (ub, va), (ua, vb), (ub, vb)], CLIFF, toward=CENTRE)
    # The dark vault above the cliff: the rough top of the cliff picture, darker towards the top. Textured like
    # everything else: of the untextured kinds the game's GsSortObject4 has no working handler.
    mid_r, mid_y = TERRACE_R * .8, (-CLIFF_H + SKY_TOP) / 2 - 300
    one = [(u0 + 4, v0 + 2)] * 4      # one texel of the cliff's top for every corner: a plain shade, nothing to stretch
    sky = dict(cba=band_cba(0), tsb=FINE_TSB[0]) if fine else {}
    for k in range(n):
        a0, a1 = ring(TERRACE_R, k, n, -CLIFF_H), ring(TERRACE_R, k + 1, n, -CLIFF_H)
        b0, b1 = ring(mid_r, k, n, mid_y), ring(mid_r, k + 1, n, mid_y)
        m.quad([b0, b1, a0, a1], one, CLIFF, [SKY[1], SKY[1], SKY[0], SKY[0]], toward=CENTRE, **sky)
        m.tri([b0, b1, (0, SKY_TOP, 0)], one[:3], CLIFF, [SKY[1], SKY[1], SKY[2]], toward=CENTRE, **sky)
    return m


def bracket_check(meshes):
    """The bracket's camera circles the arena (view 0,500,3000, tilted 100/4096 of a turn, projection 500). The game
    drops a polygon with a corner out of the +-1023 range or nearer than 250; one that stays in range with a corner
    more than 663 lines below the centre passes the last line of the lower display buffer (+360) and is drawn across
    the picture every other frame. No polygon may do that at any angle."""
    ct, st = math.cos(2 * math.pi * 100 / 4096), math.sin(2 * math.pi * 100 / 4096)
    for step in range(0, 4096, 4):
        cp, sp = math.cos(2 * math.pi * step / 4096), math.sin(2 * math.pi * step / 4096)
        for m in meshes:
            for p in m.prims:
                low = False
                for x, y, z in (m.verts[i] for i in p['verts']):
                    z1 = -sp * x + cp * z
                    zv = st * y + ct * z1 + 3000
                    if zv < 250:
                        break
                    sx, sy = (cp * x + sp * z) * 500 / zv, (ct * y - st * z1 + 500) * 500 / zv
                    if abs(sx) > 1023 or abs(sy) > 1023:
                        break
                    low = low or sy > 663
                else:
                    if low:
                        raise ValueError('a polygon passes the last line of the display buffer under the bracket camera: '
                                         f'{[m.verts[i] for i in p["verts"]]}')


# Every polygon is unlit (flag 1) and textured: the kinds the File City arena uses, which GsSortObject4 draws.
def tmd(split=False, rows=None, fine=False):
    import mmd
    t = mmd.TMD()
    meshes = (floor_object(split), pillar_object(), surround_object(rows, fine))
    bracket_check(meshes)
    for mesh in meshes:
        ob = mmd.TMDObject()
        ob.vert_start, ob.nvert = len(t.verts), len(mesh.verts)
        t.verts += [v + (0,) for v in mesh.verts]
        ob.norm_start, ob.nnorm = 0, 0
        for p in mesh.prims:
            p = dict(p)
            if p['flag'] != 1 or not p['mode'] & 4:
                raise ValueError(f"a polygon of mode {p['mode']:#x}, flag {p['flag']}: the game has no handler for it")
            p.setdefault('uv', [])
            p.setdefault('cba', 0)
            p.setdefault('tsb', 0)
            ob.prims.append(mmd.Prim.encode(p))
        t.objects.append(ob)
    t.norms = [(0, -4096, 0, 0)]
    data = t.build()
    if len(data) > TMD_SECTORS * SECTOR:
        raise ValueError(f'the arena model is {len(data)} bytes, more than the {TMD_SECTORS * SECTOR} it may take')
    return data


def tim(name):
    """The three textures as TIMs at the File City arena's places, the palette with the first."""
    import dwmap
    out, palette = b'', None
    for i, page in enumerate('abc'):
        w, h, mode, rows, colours = dwmap.png_read(os.path.join(ART, name, page + '.png'))
        fine = page == 'b' and name in FINE
        want = (PAGES[page][1][0], 2 * FINE_ROWS_PER_PAGE) if fine else PAGES[page][1]
        if (w, h, mode) != (want[0], want[1], 'P'):
            raise ValueError(f'{name}/{page}.png: a {w}x{h} {mode} picture, it must be {want} with a palette')
        colours = (list(colours) + [(0, 0, 0)] * 256)[:256]
        if palette is None:
            palette = colours
        elif colours != palette:
            raise ValueError(f'{name}/{page}.png: the three pictures must share one palette')
        (x, y), _ = PAGES[page]
        if i == 0:
            clut = [max(1, (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10) for r, g, b in palette]   # never 0: opaque
            out += struct.pack('<II', 0x10, 9) + struct.pack('<IHHHH', 12 + 512, *CLUT_XY, 256, 1)
            out += struct.pack('<256H', *clut)
        else:
            out += struct.pack('<II', 0x10, 0 if fine else 1)      # no palette block; 4 or 8 bits a texel
        if fine:
            # 4 bits a texel, the picture's upper 120 rows in the texture page at x = 640 and the lower 120 in the one at
            # 704 (both the rectangle the File City arena's cliff takes); the left texel of a pair in the low nibble.
            # A row's palette is the high nibble of its indices (band_cba), which must be one per band.
            for r0, r1, group in ((a, b, g) for g, (a, b) in enumerate(zip(FINE_BANDS, FINE_BANDS[1:]))):
                if any(px >> 4 != group for row in rows[r0:r1] for px in row):
                    raise ValueError(f'{name}/b.png: rows {r0}-{r1 - 1} must use the palette entries {16 * group}-{16 * group + 15}')
            pack = lambda row: bytes(row[i] & 15 | (row[i + 1] & 15) << 4 for i in range(0, w, 2))
            data = b''.join(pack(rows[r]) + pack(rows[r + FINE_ROWS_PER_PAGE]) for r in range(FINE_ROWS_PER_PAGE))
            out += struct.pack('<IHHHH', 12 + len(data), x, y, len(data) // FINE_ROWS_PER_PAGE // 2, FINE_ROWS_PER_PAGE) + data
        else:
            out += struct.pack('<IHHHH', 12 + w * h, x, y, w // 2, h) + b''.join(bytes(row) for row in rows)
    if len(out) > TIM_SECTORS * SECTOR:
        raise ValueError(f'the arena textures are {len(out)} bytes, more than the {TIM_SECTORS * SECTOR} they may take')
    return out


def import_pictures(name, src):
    """The generator's pictures scaled to their places and reduced together to one palette of 256 colours."""
    from tools.image import Image

    def load(piece, w, h):
        return Image.open(os.path.join(src, piece + '.png')).convert('RGB').resize((w, h), Image.LANCZOS)
    a = Image.new('RGB', PAGES['a'][1])
    for piece, (_, u0, v0, u1, v1) in (('floor', FLOOR), ('medallion', MEDALLION), ('wall', WALL)):
        a.paste(load(piece, u1 + 1 - u0, v1 + 1 - v0), (u0, v0))
    b, c = load('cliff', *PAGES['b'][1]), load('pillar', *PAGES['c'][1])
    every = Image.new('RGB', (256, 480))
    every.paste(a, (0, 0)), every.paste(b, (0, 240)), every.paste(c, (0, 360))
    q = every.quantize(256)
    os.makedirs(os.path.join(ART, name), exist_ok=True)
    for page, box in (('a', (0, 0, 256, 240)), ('b', (0, 240, 256, 360)), ('c', (0, 360, 128, 480))):
        q.crop(box).save(os.path.join(ART, name, page + '.png'))


def _kmeans(points, weights, centres, free, iters=12):
    """Lloyd's algorithm on weighted rgb points; only the centres from index `free` on move."""
    import numpy as np
    for _ in range(iters):
        near = ((points[:, None, :] - centres[None]) ** 2).sum(2).argmin(1)
        for i in range(free, len(centres)):
            m = near == i
            if m.any():
                centres[i] = (points[m] * weights[m, None]).sum(0) / weights[m].sum()
    return centres


def _seed(points, weights, centres, n):
    """n more centres at the points the present ones fit worst (weighted by how many pixels have them)."""
    import numpy as np
    centres = [c for c in centres]
    for _ in range(n):
        err = ((points[:, None, :] - np.array(centres)[None]) ** 2).sum(2).min(1) * weights if centres else weights.astype(float)
        centres.append(points[err.argmax()].astype(float))
    return np.array(centres)


def _unsharp(a, radius, strength, threshold=2):
    """An unsharp mask (Gaussian blur of `radius`, `strength` times the difference, ignored under `threshold`) on an
    RGB array, as the image library's filter of that name did."""
    import numpy as np
    k = np.exp(-np.arange(-int(3 * radius + 1), int(3 * radius + 1) + 1) ** 2 / (2 * radius ** 2))
    k /= k.sum()
    f = a.astype(np.float64)
    pad = len(k) // 2
    blur = np.pad(f, ((0, 0), (pad, pad), (0, 0)), mode='edge')
    blur = sum(k[i] * blur[:, i:i + f.shape[1]] for i in range(len(k)))
    blur = np.pad(blur, ((pad, pad), (0, 0), (0, 0)), mode='edge')
    blur = sum(k[i] * blur[i:i + f.shape[0]] for i in range(len(k)))
    d = f - blur
    out = np.where(np.abs(d) >= threshold, f + d * strength, f)
    return np.clip(out.round(), 0, 255).astype(np.uint8)


def fine_backdrop(name, cliff=None, dither=0.0, sharpen=0.0):
    """Remakes content/arenas/NAME's b.png as the fine picture, 256x240 texels of 4 bits, and a.png and c.png for the
    palette it leaves (numpy, which the player's build does not need). The picture goes to the cliff's levels as FINE_TIERS says, each level showing the
    rows of the whole backdrop that BACKDROP_ROWS gives it; every band (FINE_BANDS) has a palette of its own of 16 of
    the 256 colours, entries 16 * band on. a.png and c.png use the colours the bands leave plus those, and may use all.
    cliff: a picture of the whole backdrop, as tall as it comes (None: the 256x120 b.png now in place).
    sharpen: an unsharp mask of that strength on the levels, to give the rows made up between those of a picture that
    has no more detail the edges the blocks had."""
    import numpy as np
    from tools.image import Image
    folder = os.path.join(ART, name)
    rgb = lambda page: Image.open(os.path.join(folder, page + '.png')).convert('RGB')
    src = Image.open(cliff).convert('RGB') if cliff else rgb('b')
    if src.size[1] == 2 * FINE_ROWS_PER_PAGE and not cliff:
        raise ValueError(f'{name}/b.png is the fine picture already: give the whole backdrop to make it from')
    rows = BACKDROP_ROWS.get(name) or [119 - (119 * t) // CLIFF_TIERS for t in range(CLIFF_TIERS + 1)]
    sh = src.size[1] / 120
    levels = []
    for t in range(CLIFF_TIERS - 1, -1, -1):       # the top level first, as the picture goes
        n = FINE_TIERS[CLIFF_TIERS - 1 - t]
        box = (0, rows[t + 1] * sh, src.size[0], (rows[t] + 1) * sh)
        level = src.crop(box).resize((256, n), Image.LANCZOS)      # (the box rounds to whole pixels)
        levels.append(_unsharp(np.asarray(level), 1.2, sharpen) if sharpen else np.asarray(level))
    pic = np.concatenate(levels).astype(np.float64)       # 240 x 256 x 3
    colours = np.zeros((256, 3))
    index = np.zeros((2 * FINE_ROWS_PER_PAGE, 256), np.uint8)
    for g, (r0, r1) in enumerate(zip(FINE_BANDS, FINE_BANDS[1:])):
        band = pic[r0:r1].reshape(-1, 3)
        pts, inv, cnt = np.unique(band.round(), axis=0, return_inverse=True, return_counts=True)
        centres = _kmeans(pts, cnt.astype(float), _seed(pts, cnt, [], 16), 0)
        colours[16 * g:16 * g + 16] = centres
        err = pic[r0:r1].copy()
        for y in range(r1 - r0):                    # nearest colour, with the error carried on when `dither` is not 0
            for x in range(256):
                i = ((centres - err[y, x]) ** 2).sum(1).argmin()
                index[r0 + y, x] = 16 * g + i
                e = (err[y, x] - centres[i]) * dither
                if x < 255: err[y, x + 1] += e * 7 / 16
                if y + 1 < r1 - r0:
                    if x: err[y + 1, x - 1] += e * 3 / 16
                    err[y + 1, x] += e * 5 / 16
                    if x < 255: err[y + 1, x + 1] += e / 16
    fixed = 16 * (len(FINE_BANDS) - 1)
    ac = {p: np.asarray(rgb(p)).reshape(-1, 3) for p in 'ac'}
    pts, inv, cnt = np.unique(np.concatenate(list(ac.values())), axis=0, return_inverse=True, return_counts=True)
    pts, cnt = pts.astype(float), cnt.astype(float)
    centres = _seed(pts, cnt, list(colours[:fixed]), 256 - fixed)
    centres = _kmeans(pts, cnt, centres, fixed)
    palette = np.clip(centres.round(), 0, 255).astype(np.uint8)
    flat = [int(c) for c in palette.reshape(-1)]
    def save(page, idx):
        im = Image.new('P', (idx.shape[1], idx.shape[0]))
        im.putpalette(flat)
        im.putdata(idx.reshape(-1).tolist())
        im.save(os.path.join(folder, page + '.png'))
    save('b', index)
    for p, a in ac.items():
        near = ((a.reshape(-1, 1, 3).astype(float) - palette[None].astype(float)) ** 2).sum(2).argmin(1)
        w, h = Image.open(os.path.join(folder, p + '.png')).size
        save(p, near.astype(np.uint8).reshape(h, w))


def slots():
    """Every arena's slot, in ARENAS order."""
    return b''.join(tim(n).ljust(TIM_SECTORS * SECTOR, b'\0') + tmd(n in SPLIT_MEDALLION, BACKDROP_ROWS.get(n), n in FINE).ljust(TMD_SECTORS * SECTOR, b'\0')
                    for n in ARENAS)


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == 'size':
        print(max(len(tmd(n in SPLIT_MEDALLION, BACKDROP_ROWS.get(n), n in FINE)) for n in ARENAS), 'bytes of model at most,',
              max(len(tim(n)) for n in ARENAS), 'of textures')
    elif len(sys.argv) == 4 and sys.argv[1] == 'import':
        import_pictures(sys.argv[2], sys.argv[3])
    elif len(sys.argv) in (3, 4, 5, 6) and sys.argv[1] == 'fine':
        fine_backdrop(sys.argv[2], (sys.argv[3:4] or [''])[0] or None, float((sys.argv[4:5] or ['0'])[0]),
                      float((sys.argv[5:6] or ['0'])[0]))
    else:
        sys.exit(__doc__)
