#!/usr/bin/env python3
"""SaberLeomon (258) on Garurumon's rig: Garurumon's body, bones and clips in a gold palette, SaberLeomon's head and tail tuft.

The shipped SaberLeomon: the imports provider (tools/derive/importers) replays 258's delta (the SaberLeomon imported
from Digimon World 2) and hands it to `graft` (content/models/imports/models.json, entry "graft"), which builds this
model from it and the player's Garurumon. What the model is, all measured on the idle (slot 0, first tick, the root's
own motion left out):

- Garurumon's (22) mesh, skeleton and every clip, as on the disc. Its head (bone 4), jaw (bone 5) and tail fork (bone 17)
  carry no mesh any more: those bones keep animating, they just draw nothing.
- The blades on Garurumon's shoulders (bone 2, the vertices at |x| >= 60 below y = -215) are 1.7 times longer, stretched
  from (+-40, -200, -5) on the idle and carried by bone 2 from there (a rigid stretch: the first preview stretched them
  in world space on every tick, so they also amplified the chest's motion, by up to 50 units in the walk).
- SaberLeomon's head and jaw (its bones 3 and 4), scaled 0.975 about SaberLeomon's head joint and moved by
  (0, -15, 55) from Garurumon's head joint; the head is carried by Garurumon's head (bone 4), the jaw by its jaw
  (bone 5), so the mouth opens with every clip. The throat strip under its jaw is dressed as the chin where the closed
  jaw leaves it in sight (`close_chin`): as SaberLeomon has it, it showed as a dark slit under and beside the jaw.
- SaberLeomon's tail tuft: the part of its tail tip (bone 14) more than 80 units below the joint, set 35 units under the
  joint, centred on the tail's axis, scaled 0.8 and laid three times (0, 60 and 120 degrees about the vertical axis, a
  crossed tuft) on Garurumon's tail tip (bone 17).
- One texture: Garurumon's, its four palette rows turned gold (`gold`), with SaberLeomon's head and tuft texels moved
  into texels Garurumon's kept faces and its texture animations do not use (`pack`), and SaberLeomon's palette rows
  after Garurumon's.
- Technique slots 0x2E-0x3D exist (Garurumon's table stops at 0x39); the species step points each of 258's techniques
  at one of Garurumon's clips (`technique_clips_from`, content/models/imports/technique-clips.json).

SaberLeomon's head is taken from the delta replay with the size row it was reviewed with baked in (SABER_SIZE: the
model the reviewed preview read had it, and its field overlay; the overlay, which moved the idle's head by under 2
units and the tuft by under 5, is left out). 258's own rows (content/species/258-saberleomon.json, sizes.json) are
this model's: its skeleton is `build`'s, its size the shown 1.1435 times Garurumon's.

Inputs: Garurumon's native MMD and texture from the player's disc (both SHA-256 checked), and SaberLeomon's model and
texture as the delta replay makes them from the player's Digimon World 2. Nothing of either game is stored here.

  saberleomon_graft.py make OUT --build BUILD [--disc DIR]    OUT/258.MMD, OUT/258.TIM, OUT/skeleton.json, and a small
                                                              OUT/preview build (the Tamer and this model) that
                                                              tools/models/preview.py reads; SaberLeomon is replayed
                                                              from BUILD's source-games
"""
import argparse
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (ROOT, os.path.join(ROOT, 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import mmd  # noqa: E402

GARURUMON, SABERLEOMON = 22, 258
DROP = (4, 5, 17)                       # Garurumon's head, jaw and tail fork: their own mesh is left out
HEAD_BONE, JAW_BONE, TAIL_BONE, BLADE_BONE = 4, 5, 17, 2    # SaberLeomon's head and jaw go on the first two
SABER_HEAD, SABER_JAW, SABER_TAIL = 3, 4, 14
HEAD_SCALE, HEAD_OFFSET = 0.975, (0.0, -15.0, 55.0)
BLADE = dict(stretch=1.7, min_x=60, below=-215, base=(40, -200, -5))
TUFT = dict(below=80, overlap=35, scale=0.8, turns=(60, 120))
# SaberLeomon's head faces: the chin's front and the throat strip above it, cut at a quarter of its height
# (face numbers of the delta replay's head; the reviewed preview read them after mesh_stability, as 17 and 93)
CHIN = dict(chin=17, throat=82, cut=0.25)
SIZE = 1.1435                           # the shown size, relative to Garurumon (for the size step)
GOLD_RAMP = sorted((0.299 * r + 0.587 * g + 0.114 * b, (r, g, b)) for r, g, b in (
    (0x84, 0x42, 0x08), (0x8c, 0x7b, 0x29), (0x9c, 0x8c, 0x31), (0xa5, 0x94, 0x39), (0xad, 0x9c, 0x4a),
    (0xbd, 0xad, 0x4a), (0xce, 0xc6, 0x63), (0xdc, 0xce, 0x6b), (0xe7, 0xd6, 0x73), (0xe7, 0xde, 0x84),
    (0xf0, 0xe8, 0xa0)))
CLUT_ROW0 = 488                         # cba >> 6 of palette row 0
GARU_MMD, GARU_MMD_SHA256 = 'CHDAT/MMD0/GARU.MMD', 'aa30bb3d1994d1c889c660bbd577b8b29971192676d39f4b111a8cdbfa82159f'
GARU_TIM_SHA256 = '991b751833474ba92d33c80eb9e21ab062f107df7ac3c969727a0824c24d4c18'    # ALLTIM.TIM entry 22
# Garurumon's skeleton as the executable has it ([object, parent] per bone; the build reads no executable here)
GARU_SKELETON = [[-1, -1], [-1, 0], [0, 1], [1, 2], [2, 3], [3, 4], [-1, 2], [4, 6], [5, 7], [6, 8], [-1, 2], [7, 10],
                 [8, 11], [9, 12], [10, 1], [17, 14], [18, 15], [19, 16], [-1, 14], [11, 18], [12, 19], [13, 20],
                 [-1, 14], [14, 22], [15, 23], [16, 24]]
# SaberLeomon as imported (the delta replay) and the size row its head was reviewed with
SABER_SKELETON = [[-1, -1], [0, 0], [1, 1], [2, 2], [3, 3], [4, 1], [5, 5], [6, 6], [7, 1], [8, 8], [9, 9], [10, 1],
                  [11, 11], [12, 12], [13, 13], [14, 11], [15, 15], [16, 16], [17, 17], [18, 11], [19, 19], [20, 20],
                  [21, 21]]
SABER_SIZE = {'factor': 1.088, 'close_loops': [0, 1, 2, 3, 4],
              'width': {str(b): [1.4, 1.4, 1.4] for b in (15, 16, 17, 19, 20, 21)},
              'joints': [{'bones': [2], 'axis': 1, 'k': 1.32}] * 3 + [{'bones': [2], 'axis': 2, 'k': 0.5}]}
SLOTS = 0x3E                            # technique slots 0x2E-0x3D, the new ones on Garurumon's finisher until set


# ---------------------------------------------------------------- small matrix helpers (3x3 lists)
def _mul(A, v):
    return [sum(A[i][j] * v[j] for j in range(3)) for i in range(3)]


def _inv(M):
    a, b, c = M[0]
    d, e, f = M[1]
    g, h, i = M[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


def idle_worlds(model, skeleton, slot=0):
    """World matrices (4x4 lists) of every bone on the first tick of `slot`, the root's own motion and scale left out
    (as tools/models/preview.py poses)."""
    nb = len(skeleton)
    player = mmd.AnimPlayer(model.anims.anims[model.anims.table[slot]], nb, slot)
    player.tick(stop_at_infinite_loop=True)
    pose = [list(v) for v in player.pose]
    pose[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
    world = [None] * nb

    def get(b):
        if world[b] is None:
            v = pose[b]
            R = mmd.rot_matrix(*v[3:6])
            L = [[R[i][j] * v[j] / 4096 for j in range(3)] + [v[6 + i]] for i in range(3)] + [[0, 0, 0, 1]]
            parent = skeleton[b][1]
            world[b] = mmd.mat_mul(get(parent), L) if parent >= 0 else L
        return world[b]
    return [get(b) for b in range(nb)]


def _origin(M):
    return [M[0][3], M[1][3], M[2][3]]


def _linear(M):
    return [row[:3] for row in M[:3]]


def _to_world(M, p):
    return [sum(M[i][j] * p[j] for j in range(3)) + M[i][3] for i in range(3)]


def _to_local(M, q):
    """A world point -> the bone's local coordinates (the inverse of its world matrix)."""
    o = _origin(M)
    return _mul(_inv(_linear(M)), [q[k] - o[k] for k in range(3)])


def _normal_to_local(M, n):
    v = _mul(_inv(_linear(M)), n)
    length = math.sqrt(sum(c * c for c in v)) or 1
    return [c / length for c in v]


# ---------------------------------------------------------------- the chin
def _quad_edges(verts):
    """The four edges of a TMD quad (corners 0 1 3 2 around it)."""
    a, b, c, d = verts
    return {frozenset(e) for e in ((a, b), (b, d), (d, c), (c, a))}


def _edges(verts):
    if len(verts) == 4:
        return _quad_edges(verts)
    return {frozenset(e) for e in zip(verts, verts[1:] + verts[:1])}


def close_chin(verts, norms, prims):
    """(verts, norms, prims) of SaberLeomon's head (bone 3) with the throat strip under the closed jaw dressed as the
    chin. `verts` and `norms` are lists of xyz in one space (the idle's world space: x across the head), prims
    decoded; new vertices and normals are appended, the faces keep their places and new faces come after them.

    The throat strip (CHIN['throat']) rises from the chin's top edge into the lower jaw and is textured as the inside
    of the mouth. The closed jaw stops a few units above the chin, and the strip's two upper corners stand a few
    units outside the jaw's sides, so the strip showed as a dark slit under the closed jaw and as a dark line beside
    it. The fix:

    - the strip's upper corners take the x of the chin corners under them, so the strip stays within the jaw's
      sides (the cheek and mouth-wall faces that share those corners follow them: nothing opens);
    - the strip is cut at CHIN['cut'] of its height (the faces beside it are cut at the same points, so no edge
      ends in the middle of another): the lower band, the part the closed jaw leaves in sight, reads the chin's
      texels mirrored about the fold, with the chin's palette row; the upper part, what an open mouth shows, keeps
      the mouth's texels.

    No new texels: the band reads texels the chin already reads."""
    verts, norms, prims = [list(v[:3]) for v in verts], [list(n[:3]) for n in norms], list(prims)
    chin, throat = prims[CHIN['chin']], prims[CHIN['throat']]
    if len(chin['verts']) != 4 or len(throat['verts']) != 4 or not chin['uv'] or not throat['uv']:
        raise ValueError('chin: the head faces are not the textured quads expected')
    top = set(chin['verts']) & set(throat['verts'])
    if len(top) != 2 or frozenset(top) not in _quad_edges(chin['verts']) & _quad_edges(throat['verts']):
        raise ValueError('chin: the throat strip does not rise from the chin\'s top edge')

    def partner(quad, v):
        """The corner of `quad` across its side edge from top-edge corner v."""
        return next(w for w in quad if w not in top and frozenset((v, w)) in _quad_edges(quad))
    sides = {t: partner(throat['verts'], t) for t in top}          # chin top corner -> strip corner above it
    for t, up in sides.items():
        verts[up][0] = verts[t][0]

    def lerp(p, q, f):
        return [a + (b - a) * f for a, b in zip(p, q)]

    def unit(n):
        length = math.sqrt(sum(c * c for c in n)) or 1
        return [c / length for c in n]
    cut = CHIN['cut']
    mid = {}                                                      # chin top corner -> the new vertex above it
    for t in sorted(top):
        mid[t] = len(verts)
        verts.append(lerp(verts[t], verts[sides[t]], cut))
    corner_norm = {v: n for v, n in zip(throat['verts'], throat['norms'])}
    mid_norm = {}
    for t in sorted(top):
        mid_norm[t] = len(norms)
        norms.append(unit(lerp(norms[corner_norm[t]], norms[corner_norm[sides[t]]], cut)))

    # the faces beside the strip, cut at the same points
    for i, d in enumerate(list(prims)):
        if i == CHIN['throat']:
            continue
        for t in sorted(top):
            if frozenset((t, sides[t])) not in _edges(d['verts']):
                continue
            if len(d['verts']) != 3:
                raise ValueError('chin: a quad shares the strip\'s side')
            k = d['verts'].index(t)
            j = d['verts'].index(sides[t])
            uv = d['uv'] and lerp(d['uv'][k], d['uv'][j], cut)
            uv = uv and (int(round(uv[0])), int(round(uv[1])))
            n = d['norms'] and len(d['norms']) == 3 and len(norms)
            if n:
                norms.append(unit(lerp(norms[d['norms'][k]], norms[d['norms'][j]], cut)))
            halves = []
            for keep in (k, j):                                   # each half keeps one end of the cut edge
                h = dict(d, verts=list(d['verts']), uv=list(d['uv']), norms=list(d['norms']))
                drop = j if keep == k else k
                h['verts'][drop] = mid[t]
                if uv:
                    h['uv'][drop] = uv
                if n:
                    h['norms'][drop] = n
                halves.append(h)
            prims[i] = halves[0]
            prims.append(halves[1])
            d = prims[i]

    # the strip: the upper part keeps the mouth's texels, the band under it the chin's
    chin_uv = dict(zip(chin['verts'], chin['uv']))
    strip_uv = dict(zip(throat['verts'], throat['uv']))
    upper = dict(throat, verts=[], uv=[], norms=[])
    band = dict(throat, verts=[], uv=[], norms=[], cba=chin['cba'], tsb=chin['tsb'])
    for v, n in zip(throat['verts'], throat['norms']):
        if v in top:                                              # a corner on the chin's top edge
            u = lerp(strip_uv[v], strip_uv[sides[v]], cut)
            upper['verts'].append(mid[v])
            upper['uv'].append((int(round(u[0])), int(round(u[1]))))
            upper['norms'].append(mid_norm[v])
            band['verts'].append(v)
            band['uv'].append(chin_uv[v])
            band['norms'].append(n)
        else:                                                     # an upper corner
            t = next(w for w in top if sides[w] == v)
            upper['verts'].append(v)
            upper['uv'].append(strip_uv[v])
            upper['norms'].append(n)
            below = partner(chin['verts'], t)
            r = math.dist(verts[t], verts[mid[t]]) / math.dist(verts[t], verts[below])
            u = lerp(chin_uv[t], chin_uv[below], r)
            band['verts'].append(mid[t])
            band['uv'].append((int(round(u[0])), int(round(u[1]))))
            band['norms'].append(mid_norm[t])
    prims[CHIN['throat']] = upper
    prims.append(band)
    return verts, norms, prims


# ---------------------------------------------------------------- texture
def gold(texture):
    """Garurumon's TIM bytes with its palette rows 0-3 gold (blue fur gold, white fur cream, red marks warmer, row 3
    grey)."""
    tim = mmd.Tim4(texture)

    def enc(r, g, b):
        return mmd.rgba_to_c15(int(min(255, r)), int(min(255, g)), int(min(255, b)))

    def ramp(light):
        if light <= GOLD_RAMP[0][0]:
            return GOLD_RAMP[0][1]
        for (l0, c0), (l1, c1) in zip(GOLD_RAMP, GOLD_RAMP[1:]):
            if light <= l1:
                t = (light - l0) / (l1 - l0)
                return tuple(c0[i] + (c1[i] - c0[i]) * t for i in range(3))
        return GOLD_RAMP[-1][1]

    for row in (0, 1, 2):
        pal = tim.pal[row]
        for i, c in enumerate(pal):
            if not c:
                continue
            R, G, B = mmd.c15_to_rgba(c)[:3]
            if max(R, G, B) - min(R, G, B) < 12 and R > 0xb0:
                pal[i] = enc(R * .93, G * .90, B * .55)
            elif B > R + 8:
                light = 0.299 * R + 0.587 * G + 0.114 * B
                pal[i] = enc(*ramp(light * 0.78 + 40 * (light < 150)))
            elif R > G + 30 and R > B + 30:
                pal[i] = enc(R * 1.0, G * 1.15, B * 0.4) if R > 0x90 else enc(0x20, 0x20, 0x20)
    for i, c in enumerate(tim.pal[3]):
        if c:
            R, G, B = mmd.c15_to_rgba(c)[:3]
            v = (0.299 * R + 0.587 * G + 0.114 * B) * 0.38 + 10
            tim.pal[3][i] = enc(v, v, v * 1.02)
    return tim.to_bytes()


def _uv_tris(d):
    uv = d['uv']
    return [(uv[0], uv[1], uv[2])] + ([(uv[1], uv[3], uv[2])] if len(uv) == 4 else [])


def _cover(tris, W, H, clip=True):
    """Texels a list of UV triangles reads: every texel the triangle (or its edge, for a flat one) touches. Unclipped,
    the texels just outside the page count too (they come inside when the faces move)."""
    lo = 0 if clip else -1
    hit = set()
    for a, b, c in tris:
        xs, ys = (a[0], b[0], c[0]), (a[1], b[1], c[1])
        for y in range(max(lo, min(ys) - 1), min(H - 1 - lo, max(ys) + 1) + 1):
            for x in range(max(lo, min(xs) - 1), min(W - 1 - lo, max(xs) + 1) + 1):
                if _inside_or_near((x + .5, y + .5), a, b, c):
                    hit.add((x, y))
    return hit


def _inside_or_near(p, a, b, c, margin=0.75):
    """p inside triangle abc or within `margin` texels of it (degenerate UV triangles read along their edges)."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    s1, s2, s3 = side(a, b, p), side(b, c, p), side(c, a, p)
    if (s1 >= 0 and s2 >= 0 and s3 >= 0) or (s1 <= 0 and s2 <= 0 and s3 <= 0):
        return True
    for q, r in ((a, b), (b, c), (c, a)):
        dx, dy = r[0] - q[0], r[1] - q[1]
        n = dx * dx + dy * dy
        t = 0 if n == 0 else max(0, min(1, ((p[0] - q[0]) * dx + (p[1] - q[1]) * dy) / n))
        if math.hypot(q[0] + t * dx - p[0], q[1] + t * dy - p[1]) <= margin:
            return True
    return False


def _groups(covers, share):
    """Union of the keys of `covers` (key -> texel set) whose texels overlap: by any texel (share 0) or by more than
    `share` of the smaller set. [(keys, texels, covers)]"""
    parent = {k: k for k in covers}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    keys = sorted(covers, key=str)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            common = len(covers[a] & covers[b])
            if common and common > share * min(len(covers[a]), len(covers[b])):
                parent[find(a)] = find(b)
    groups = {}
    for k in keys:
        groups.setdefault(find(k), []).append(k)
    return [(members, set().union(*(covers[k] for k in members)), {k: covers[k] for k in members})
            for members in groups.values()]


def _place(taken, cells, W, H):
    """Where `cells` touch nothing in `taken` (rows of bits): (0, 0) when they fit where they are, else the first
    offset (dx, dy) in reading order (top to bottom, left to right); None when nowhere. Cells off the page are a
    margin: they may stay off it, and must be free where they land on it."""
    inside = [(x, y) for x, y in cells if 0 <= x < W and 0 <= y < H]
    x0, y0 = min(x for x, _ in cells), min(y for _, y in cells)
    y1 = max(y for _, y in cells)
    rows = [0] * (y1 - y0 + 1)
    for x, y in cells:
        rows[y - y0] |= 1 << (x - x0)
    page = (1 << W) - 1

    def free(dx, dy):
        left = x0 + dx
        for i, bits in enumerate(rows):
            y = y0 + dy + i
            if bits and 0 <= y < H:
                moved = (bits << left if left >= 0 else bits >> -left) & page
                if taken[y] & moved:
                    return False
        return True
    if free(0, 0):
        return 0, 0
    ix0, iy0 = min(x for x, _ in inside), min(y for _, y in inside)
    ix1, iy1 = max(x for x, _ in inside), max(y for _, y in inside)
    for dy in range(-iy0, H - iy1):
        for dx in range(-ix0, W - ix1):
            if free(dx, dy):
                return dx, dy
    return None


def pack(busy, groups, W, H):
    """[(prim keys, texels, (dx, dy))]: every group of faces moved so that its texels overlap neither `busy` nor
    another group's, kept where it is when it fits there, else at the first free place in reading order. Largest
    first; a group that fits nowhere whole is split into its faces (texels they share copied to each). Raises when a
    face does not fit."""
    taken = [0] * H                                   # one bit per texel, a row per int
    for x, y in busy:
        taken[y] |= 1 << x

    def order(group):
        return -len(group[1]), sorted(map(str, group[0]))
    queue = sorted(groups, key=order)
    placed = []
    while queue:
        members, cells, covers = queue.pop(0)
        at = _place(taken, cells, W, H)
        if at is None:
            if len(members) == 1:
                raise ValueError(f'texture: a face of {len(cells)} texels does not fit')
            queue = sorted(queue + [([k], covers[k], {k: covers[k]}) for k in members], key=order)
            continue
        placed.append((members, cells, at))
        for x, y in cells:
            if 0 <= x + at[0] < W and 0 <= y + at[1] < H:
                taken[y + at[1]] |= 1 << (x + at[0])
    return placed


def _texture_anim_cells(model, W, H):
    """Texels Garurumon's clips write (the eye frames copied over its eyes): whatever lies there is overwritten. The
    frames they copy from are only read, so they are free once nothing draws the eyes."""
    cells = set()
    for a in model.anims.anims:
        for ins in a.instrs:
            if ins['op'] == 'tex':
                (w, h), (dx, dy) = ins['size'], ins['dst']
                cells |= {(dx * 4 + x, dy + y) for x in range(w * 4) for y in range(h)
                          if 0 <= dx * 4 + x < W and 0 <= dy + y < H}
    return cells


# ---------------------------------------------------------------- the model
def build(garu_mmd, garu_skeleton, garu_tim, saber_mmd, saber_skeleton, saber_tim):
    """(MMD bytes, TIM bytes, skeleton) of the hybrid; skeleton is Garurumon's with the dropped bones meshless."""
    garu = mmd.MMD.parse(garu_mmd, len(garu_skeleton))
    saber = mmd.MMD.parse(saber_mmd, len(saber_skeleton))
    gw, sw = idle_worlds(garu, garu_skeleton), idle_worlds(saber, saber_skeleton)
    gtim, stim = mmd.Tim4(gold(garu_tim)), mmd.Tim4(saber_tim)
    W, H = gtim.w, gtim.h
    gobj = {b: o for b, (o, _) in enumerate(garu_skeleton) if o >= 0}
    sobj = {b: o for b, (o, _) in enumerate(saber_skeleton) if o >= 0}

    # Saber's parts in world space (its idle), each vertex with its normal
    def world_part(bone):
        o, M = sobj[bone], sw[bone]
        verts = [_to_world(M, v[:3]) for v in saber.tmd.obj_verts(o)]
        prims = [p.decode() for p in saber.tmd.objects[o].prims]
        count = max((n + 1 for d in prims for n in d['norms']), default=0)
        norms = [_mul(_linear(M), [c / 4096 for c in n[:3]]) for n in saber.tmd.obj_norms(o)[:count]]
        return verts, norms, prims

    head_joint = _origin(sw[SABER_HEAD])
    head = [world_part(SABER_HEAD), world_part(SABER_JAW)]
    head[0] = close_chin(*head[0])
    garu_head = gw[HEAD_BONE]
    gj = _origin(garu_head)
    # garu_head world = gj + R(S*(p - sj) + OFF) with R the head's turn since the idle, so at the idle (R = 1) the
    # point sits at gj + S*(p - sj) + OFF; its local coordinates follow the head bone from there
    # the head follows Garurumon's head bone; the jaw follows its jaw bone (a child of the head, its idle pose is the
    # closed mouth), so the jaw opens as Garurumon's does, about that bone's own hinge
    garu_jaw = gw[JAW_BONE]
    head = [([_to_local(bone, [gj[k] + HEAD_SCALE * (p[k] - head_joint[k]) + HEAD_OFFSET[k] for k in range(3)])
              for p in verts], [_normal_to_local(bone, n) for n in norms], prims)
            for bone, (verts, norms, prims) in zip((garu_head, garu_jaw), head)]

    # the tuft: tail tip faces wholly more than TUFT['below'] under the tail joint
    tverts, tnorms, tprims = world_part(SABER_TAIL)
    tj = _origin(sw[SABER_TAIL])
    tuft_prims = [d for d in tprims
                  if sum(tverts[v][1] - tj[1] for v in d['verts'][:3]) / 3 < -TUFT['below']]
    # (the reviewed preview measured each triangle; a quad counts by its first triangle: the tip has no quads)
    used = sorted({v for d in tuft_prims for v in d['verts']})
    ymax = max(tverts[v][1] - tj[1] for v in used)
    moved = {v: [tverts[v][0], tverts[v][1] - ymax + TUFT['overlap'], tverts[v][2]] for v in used}
    corners = [d['verts'][k] for d in tuft_prims for t in ((0, 1, 2), (1, 3, 2))[:len(d['verts']) - 2] for k in t]
    # centres are means over the triangles' corners, as the reviewed preview took them
    cx = sum(moved[v][0] for v in corners) / len(corners) - tj[0]
    cz = sum(moved[v][2] for v in corners) / len(corners) - tj[2]
    moved = {v: [p[0] - cx, p[1], p[2] - cz] for v, p in moved.items()}
    xc = sum(moved[v][0] for v in corners) / len(corners)
    zc = sum(moved[v][2] for v in corners) / len(corners)
    tail = gw[TAIL_BONE]
    tg = _origin(tail)
    tuft = []
    for turn in (0,) + TUFT['turns']:
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

        def spin(p):
            return [xc + (p[0] - xc) * c - (p[2] - zc) * s, p[1], zc + (p[0] - xc) * s + (p[2] - zc) * c]
        local = {v: _to_local(tail, [tg[k] + TUFT['scale'] * (spin(p)[k] - tj[k]) for k in range(3)])
                 for v, p in moved.items()}
        norms = [_normal_to_local(tail, spin(n)) for n in tnorms]
        tuft.append((local, norms, tuft_prims))

    # the blades: bone 2's vertices measured at the idle, stretched there, carried back to the bone
    blade = gw[BLADE_BONE]
    blade_verts = []
    for v in garu.tmd.obj_verts(gobj[BLADE_BONE]):
        p = _to_world(blade, v[:3])
        if abs(p[0]) >= BLADE['min_x'] and p[1] < BLADE['below']:
            sx = 1 if p[0] > 0 else -1
            base = (sx * BLADE['base'][0], BLADE['base'][1], BLADE['base'][2])
            p = _to_local(blade, [base[k] + BLADE['stretch'] * (p[k] - base[k]) for k in range(3)])
            v = tuple(int(round(c)) for c in p) + (v[3],)
        blade_verts.append(v)

    # texture: Saber's texels into free texels of Garurumon's page, its rows after Garurumon's
    keep_bones = [b for b in sorted(gobj) if b not in DROP]
    busy = _texture_anim_cells(garu, W, H)
    garu_rows = set()
    for b in keep_bones:
        for p in garu.tmd.objects[gobj[b]].prims:
            d = p.decode()
            if d['uv']:
                busy |= _cover(_uv_tris(d), W, H)
                garu_rows.add((d['cba'] >> 6) - CLUT_ROW0)
    sample = next(p.decode() for p in garu.tmd.objects[gobj[keep_bones[0]]].prims if p.decode()['uv'])
    graft_prims = {}
    for part, (_, _, prims) in enumerate(head):
        for i, d in enumerate(prims):
            graft_prims[(part, i)] = d
    for i, d in enumerate(tuft_prims):
        graft_prims[('tuft', i)] = d
    textured = {k: d for k, d in graft_prims.items() if d['uv']}
    # faces that read the same texels (a mirrored pair) move together; neighbours that only touch may part
    placed = pack(busy, _groups({k: _cover(_uv_tris(d), W, H, clip=False) for k, d in textured.items()}, 0.5), W, H)
    saber_rows = sorted({(d['cba'] >> 6) - CLUT_ROW0 for d in textured.values()})
    first = max(garu_rows) + 1
    if first + len(saber_rows) > gtim.ch:
        raise ValueError('texture: not enough palette rows')
    row_map = {r: first + i for i, r in enumerate(saber_rows)}
    for r, n in row_map.items():
        gtim.pal[n] = list(stim.pal[r])
    shift = {}
    for members, cells, (dx, dy) in placed:
        for k in members:
            shift[k] = (dx, dy)
        for x, y in cells:
            if 0 <= x < W and 0 <= y < H:
                gtim.idx[(y + dy) * W + x + dx] = stim.idx[y * W + x]

    def retexture(key, d):
        d = dict(d)
        if d['uv']:
            dx, dy = shift[key]
            d['uv'] = [(u + dx, v + dy) for u, v in d['uv']]
            d['cba'] = ((CLUT_ROW0 + row_map[(d['cba'] >> 6) - CLUT_ROW0]) << 6) | (sample['cba'] & 63)
            d['tsb'] = sample['tsb']
        return d

    # the TMD: Garurumon's objects of the kept bones, the head and the tuft; pools rebuilt per object
    tmd = mmd.TMD()
    tmd.id, tmd.flags = garu.tmd.id, garu.tmd.flags
    skeleton = [[-1, parent] for _, parent in garu_skeleton]

    def add(bone, verts, norms, prims, scale=0):
        ob = mmd.TMDObject()
        ob.vert_start, ob.nvert = len(tmd.verts), len(verts)
        ob.norm_start, ob.nnorm = len(tmd.norms), len(norms)
        ob.scale = scale
        tmd.verts += [tuple(v) for v in verts]
        tmd.norms += [tuple(n) for n in norms]
        ob.prims = [mmd.Prim.encode(d) for d in prims]
        skeleton[bone][0] = len(tmd.objects)
        tmd.objects.append(ob)

    def clamp16(c):
        c = int(round(c))
        if not -32768 <= c <= 32767:
            raise ValueError('vertex out of range')
        return c

    def nrm(n):
        return tuple(max(-32768, min(32767, int(round(c * 4096)))) for c in n) + (0,)

    for b in keep_bones:
        o = gobj[b]
        obj = garu.tmd.objects[o]
        verts = blade_verts if b == BLADE_BONE else garu.tmd.obj_verts(o)
        used_norms = [n for p in obj.prims for n in p.decode()['norms']]
        norms = garu.tmd.obj_norms(o)[:max(used_norms) + 1] if used_norms else []
        add(b, verts, norms, [p.decode() for p in obj.prims], obj.scale)

    # head and jaw: Saber's head on Garurumon's head bone, its jaw on the jaw bone
    for part, (pv, pn, pp) in enumerate(head):
        verts, norms, prims = [], [], []
        vbase, nbase = 0, 0
        verts += [tuple(clamp16(c) for c in p) + (0,) for p in pv]
        norms += [nrm(n) for n in pn]
        for i, d in enumerate(pp):
            d = retexture((part, i), d)
            d['verts'] = [v + vbase for v in d['verts']]
            d['norms'] = [n + nbase for n in d['norms']]
            prims.append(d)
        add((HEAD_BONE, JAW_BONE)[part], verts, norms, prims)

    # tuft: three crossed copies on Garurumon's tail tip
    verts, norms, prims = [], [], []
    for local, pn, pp in tuft:
        index = {v: len(verts) + k for k, v in enumerate(sorted(local))}
        verts += [tuple(clamp16(c) for c in local[v]) + (0,) for v in sorted(local)]
        nbase = len(norms)
        norms += [nrm(n) for n in pn]
        for i, d in enumerate(pp):
            d = retexture(('tuft', i), d)
            d['verts'] = [index[v] for v in d['verts']]
            d['norms'] = [n + nbase for n in d['norms']]
            prims.append(d)
    add(TAIL_BONE, verts, norms, prims)

    model = mmd.MMD()
    model.tmd, model.anims, model.nbones = tmd, garu.anims, len(garu_skeleton)
    return model.build(), gtim.to_bytes(), skeleton


# ---------------------------------------------------------------- the provider's step
def garurumon(extracted):
    """(MMD, TIM) of Garurumon from the player's extracted disc, SHA-256 checked."""
    import hashlib
    model = open(os.path.join(extracted, GARU_MMD), 'rb').read()
    texture = mmd.load_tim(os.path.join(extracted, 'CHDAT', 'ALLTIM.TIM'), GARURUMON).to_bytes()
    for data, expected in ((model, GARU_MMD_SHA256), (texture, GARU_TIM_SHA256)):
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('SaberLeomon graft: Garurumon source SHA-256 mismatch')
    return model, texture


def sized_saberleomon(data):
    """SaberLeomon's delta replay with the size row its head was reviewed with (SABER_SIZE). The skeleton is registered
    in a scoped species table, as the provider's replay does, so 258's own (this model's) is left alone."""
    from tools.derive.importers import replay_skeletons
    from tools.models import species_size
    with replay_skeletons():
        return species_size.apply(data, SABER_SKELETON, SABERLEOMON, SABER_SIZE)[0]


def grafted(extracted, saber_mmd, saber_tim):
    """(MMD, TIM, skeleton) of 258 from SaberLeomon's delta replay and the player's Garurumon."""
    garu_mmd, garu_tim = garurumon(extracted)
    data, texture, skeleton = build(garu_mmd, GARU_SKELETON, garu_tim, sized_saberleomon(saber_mmd), SABER_SKELETON,
                                    saber_tim)
    model = mmd.MMD.parse(data, len(GARU_SKELETON))
    table = model.anims.table
    table += [table[0x39]] * (SLOTS - len(table))
    return model.build(), texture, skeleton


def graft(extracted, saber_mmd, saber_tim):
    """(MMD, TIM) of 258: the imports provider's step after the delta replay (models.json entry "graft")."""
    return grafted(extracted, saber_mmd, saber_tim)[:2]


# ---------------------------------------------------------------- command line
def _inputs(build_dir, disc):
    """SaberLeomon replayed from the build's source discs, and the build (tools/models/preview.py's reading of it)."""
    import tempfile
    from tools.models import preview
    from tools.derive.importers import Provider
    b = preview.Build(build_dir, disc)
    with tempfile.TemporaryDirectory(prefix='saberleomon-graft-') as work:
        provider = Provider(os.path.join(build_dir, 'source-games'), work, ROOT)
        saber = provider.replay(SABERLEOMON)
    return saber, b


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make')
    m.add_argument('out')
    m.add_argument('--build', required=True)
    m.add_argument('--disc')
    a = p.parse_args(argv)
    (sm, st), b = _inputs(a.build, a.disc)
    model, texture, skeleton = grafted(b.disc, sm, st)
    os.makedirs(a.out, exist_ok=True)
    paths = {k: os.path.abspath(os.path.join(a.out, k)) for k in ('258.MMD', '258.TIM', 'skeleton.json')}
    open(paths['258.MMD'], 'wb').write(model)
    open(paths['258.TIM'], 'wb').write(texture)
    open(paths['skeleton.json'], 'w').write(json.dumps(skeleton) + '\n')
    # a two-species preview build: the Tamer as the build has it, SaberLeomon as this model
    folder = os.path.join(a.out, 'preview', 'species')
    os.makedirs(folder, exist_ok=True)
    for t in (0,):
        with open(b.files[t]) as h:
            s = json.load(h)
        open(os.path.join(folder, os.path.basename(b.files[t])), 'w').write(json.dumps(s))
    with open(b.files[SABERLEOMON]) as h:
        s = json.load(h)
    s['model'] = dict(s['model'], file=paths['258.MMD'], skeleton=skeleton)
    s['model'].pop('slot_aliases', None)
    s['texture'] = {'file': paths['258.TIM']}
    open(os.path.join(folder, os.path.basename(b.files[SABERLEOMON])), 'w').write(json.dumps(s))
    alltim = b._alltim()
    link = os.path.join(a.out, 'preview', 'ALLTIM.TIM')
    if not os.path.exists(link):
        os.symlink(alltim, link)
    print(f'{paths["258.MMD"]} ({len(model)} B), {paths["258.TIM"]}; preview build {os.path.dirname(folder)}')


if __name__ == '__main__':
    main()
