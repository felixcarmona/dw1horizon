"""Botamon (type 1) + Tanemon's leaf texture -> Nyokimon: a furry drop with a white rim, neck and stem, two leaves.

The design (a picture mock-up built on Botamon) turned into a model:

  body    Botamon's own mesh, fur and eyes below y = -68 (ears cut off), a lathed drop tip above it
  rim     an inverted shell (only its far side survives the engine's back-face culling), so it shows as a band around the
          silhouette from every yaw: the body and tip pushed out (one width all round, under the body too), and the white neck
  stem    a lathed tube, white at the foot fading to leaf green, a rounded notch between the leaf roots
  leaves  two bent leaves in a V, each a thin lens with a raised midrib and curled edges, textured with Tanemon's leaf (torn edge filled, recoloured brighter)
  face    Botamon's eyes moved two texels inward in every eye frame; bare fur in the mouth windows, where the build puts
          Tsunomon's mouth from the player's disc (tools/models/babies/nyokimon_mouth.py)

Everything is designed in GROUND space (world units, y negative = up) at the mock-up's size, scaled by SIZE and written
into bone 2's local space. The mesh is four objects (body, stem, two leaves). The programs written here are Botamon's
three-bone ones: run tools/models/field_animations/nyokimon_calm and then nyokimon_leaves (which adds the sprout's
motion on all six bones) on the output before encoding:

  .venv/bin/python tools/models/babies/authoring/nyokimon.py
  .venv/bin/python -m tools.models.field_animations.nyokimon_calm build/babies-authoring/Nyokimon.MMD build/babies-authoring/Nyokimon.MMD
  .venv/bin/python -m tools.models.field_animations.nyokimon_leaves build/babies-authoring/Nyokimon.MMD build/babies-authoring/Nyokimon.MMD
  python3 -m tools.models.babies encode 473 build/babies-authoring/Nyokimon.MMD build/babies-authoring/Nyokimon.TIM

Then set 473 in tools/derive/recipes/species-pins.json to the SHA-1s of edit.provider_output(473, ...).

Rule: the black body ends in a pointed tip and nothing on the model may cover it. Every white piece near it is turned
inside out (only its far side draws); tools/test_nyokimon_calm.py fails if anything is drawn over the point.
"""
from lib import *
import math, os
sys.path.insert(0, REPO)
from tools.models.field_animations.nyokimon_leaves import STEM_PIVOT, LEAF_PIVOTS

DONOR = 1                       # Botamon (MMD0/BOTA): one object on bone 2
LEAF_DONOR = 44                 # Tanemon: only its ALLTIM page (a second source of the texture delta)
SIZE = 0.8                      # of the mock-up
BONE_Y = -45.0                  # bone 2's rest translation: local = ground - (0, BONE_Y, 0)
CUT = -68.0                     # Botamon's mesh is kept below this height
RIM = 5.0                       # rim width, mock-up units
# drop tip above the cut: (ground y, radius as a fraction of the ring at the cut)
TIP = [(-68, 1.0), (-78, 0.80), (-88, 0.50), (-99, 0.22), (-108, 0.10)]
APEX = -120.0
# the white neck: (ground y, radius); the rim shell never gets thinner than this. As on Tanemon the stem flares into
# the body: the profile only widens on the way down, and the stem's foot ring IS the shell's top ring
NECK = [(-124.0, 9.6), (-112.6, 12.6), (-101.9, 21.1), (-93.8, 34.7)]
SLEEVE = 9.0                    # design units the stem reaches into the neck
STEM_DY = -111.4                # the sprout's own coordinates -> ground
STEM = [(-12.6, 9.6, 9.6), (-20, 8.0, 9.0), (-44, 6.9, 7.9), (-52, 9.2, 9.7), (-59.6, 11.3, 11.4)]   # y, x radius, z radius
# one leaf in sprout coordinates: (distance from the axis, y, half width)
LEAF = [(11.3, -59.6, 11.4), (20.1, -68.7, 20.3), (32.2, -72.6, 29.7), (48.5, -77.3, 42.6), (70.1, -82.7, 39.0),
        (91.9, -87.3, 35.5), (107.6, -90.1, 26.1), (119.5, -91.8, 17.1), (131.5, -92.8, 0.0)]
LEAF_GREEN = (143, 168, 45)

ROW_EYE, ROW_FUR, ROW_LEAF, ROW_FLAT = 0, 1, 2, 3
LEAF_RECT = (0, 72, 32, 48)     # u, v, w, h: the leaf texture (Tanemon's page holds it at v 48)
STEM_RECT = (40, 72, 4, 48)     # white (bottom of the strip) to green
# the rim is the stem's white: the same texel and the same normal as the stem's foot, so the light treats them alike
WHITE_UV = (STEM_RECT[0] + 1, STEM_RECT[1] + STEM_RECT[3] - 2)
UP = (0, -1, 0)

b = Baby('Nyokimon', DONOR)
m = b.m
tim = b.tim
W = tim.w
ob0 = m.tmd.objects[0]
donor_verts = [np.array(v[:3], float) for v in m.tmd.verts]
donor_norms = [np.array(v[:3], float) / 4096 for v in m.tmd.norms]
donor_prims = [p.decode() for p in ob0.prims]


class Mesh:
    def __init__(self):
        self.v, self.n, self.tris = [], [], []
        self.vi, self.ni = {}, {}
        self.part, self.parts = 0, []     # 0 body, 1 stem, 2 and 3 the leaves: one TMD object and bone each

    def vert(self, p):
        """p in ground space at mock-up size."""
        q = tuple(int(round(c)) for c in (SIZE * p[0], SIZE * p[1] - BONE_Y, SIZE * p[2]))
        if q not in self.vi:
            self.vi[q] = len(self.v); self.v.append(q + (0,))
        return self.vi[q]

    def norm(self, n):
        n = np.asarray(n, float); n = n / (np.linalg.norm(n) or 1)
        q = tuple(int(round(c * 4096)) for c in n)
        if q not in self.ni:
            self.ni[q] = len(self.n); self.n.append(q + (0,))
        return self.ni[q]

    def tri(self, P, uv, N, row, out=None):
        """`out`: the direction the face is seen from; None keeps the given winding."""
        ids = [self.vert(p) for p in P]
        if len(set(ids)) < 3:
            return
        nids = [self.norm(n) for n in N]
        uv = [(int(round(u)), int(round(v))) for u, v in uv]
        if out is not None:
            a, bb, c = (np.array(self.v[i][:3], float) for i in ids)
            if np.cross(bb - a, c - a) @ np.asarray(out, float) > 0:      # front = clockwise on screen
                ids, uv, nids = [ids[0], ids[2], ids[1]], [uv[0], uv[2], uv[1]], [nids[0], nids[2], nids[1]]
        self.tris.append(list(zip(ids, nids, uv)) + [row])
        self.parts.append(self.part)

    def prims(self):
        """Triangle pairs that share an edge (same vertices, normals, UVs and palette) become one PS1 quad."""
        out, used = [], set()
        edges = {}
        for i, t in enumerate(self.tris):
            for k in range(3):
                edges.setdefault((self.parts[i], t[3], t[k], t[(k + 1) % 3]), []).append((i, k))
        for i, t in enumerate(self.tris):
            if i in used:
                continue
            used.add(i)
            mate = None
            # on the leaves the next triangle goes first: a quad's own two halves, not the neighbouring quad's (their normals match)
            for first in ((True, False) if self.parts[i] >= 2 else (None,)):
                for k in range(3):
                    for j, l in edges.get((self.parts[i], t[3], t[(k + 1) % 3], t[k]), []):
                        if j not in used and (first is None or (j == i + 1) == first):
                            mate = (k, self.tris[j][(l + 2) % 3]); used.add(j); break
                    if mate:
                        break
                if mate:
                    break
            head = dict(flag=0, cba=0x7A00 + (t[3] << 6), tsb=5, colors=[], pad=[])
            if mate:
                k, d = mate                  # shared edge t[k] -> t[k+1]; a quad draws (0,1,2) and (1,3,2)
                q = [t[(k + 2) % 3], t[k], t[(k + 1) % 3], d]
                head.update(mode=0x3C, olen=12, uvpad=[0, 0])
            else:
                q = t[:3]
                head.update(mode=0x34, olen=9, uvpad=[0])
            head.update(verts=[c[0] for c in q], norms=[c[1] for c in q], uv=[c[2] for c in q])
            out.append((self.parts[i], head))
        return out


mesh = Mesh()

# ------------------------------------------------------------------ Botamon below the cut
DOWN = np.array([0.0, BONE_Y, 0.0])
source = []                       # [(3 x (ground point, uv, normal), palette row)]
for d in donor_prims:
    ids = d['verts']
    for c in [(0, 1, 2)] + ([(1, 3, 2)] if len(ids) == 4 else []):
        source.append(([(donor_verts[ids[k]] + DOWN, np.array(d['uv'][k], float),
                         donor_norms[d['norms'][k if len(d['norms']) > 1 else 0]]) for k in c], (d['cba'] >> 6) - 488))
body = []                         # the clipped triangles, for the rim's radii


for i in list(range(0, 91)) + [146, 147, 152, 208, 209, 214]:
    V, row = source[i]
    poly = []
    for k in range(3):
        a, bb = V[k], V[(k + 1) % 3]
        ia, ib = a[0][1] >= CUT, bb[0][1] >= CUT
        if ia:
            poly.append(a)
        if ia != ib:
            s = (CUT - a[0][1]) / (bb[0][1] - a[0][1])
            poly.append(tuple(a[j] + (bb[j] - a[j]) * s for j in range(3)))
    for j in range(1, len(poly) - 1):
        T = [poly[0], poly[j], poly[j + 1]]
        body.append([v[0] for v in T])
        mesh.tri([v[0] for v in T], [v[1] for v in T], [v[2] for v in T], row)
# the two triangles that close the sides where the ears were
for k in (1, -1):
    P = [np.array(p, float) for p in ((63 * k, -62, 11), (50 * k, -73, 33), (59 * k, -73, -14))]
    if np.cross(P[1] - P[0], P[2] - P[0])[0] * k > 0:
        P = P[::-1]
    poly = []
    for j in range(3):
        a, bb = P[j], P[(j + 1) % 3]
        if a[1] >= CUT:
            poly.append(a)
        if (a[1] >= CUT) != (bb[1] >= CUT):
            poly.append(a + (bb - a) * ((CUT - a[1]) / (bb[1] - a[1])))
    for j in range(1, len(poly) - 1):
        T = [poly[0], poly[j], poly[j + 1]]
        body.append(T)
        mesh.tri(T, [(24 + 23 * (q[2] + 14) / 48, 39 + 15 * (q[1] + 49) / 27) for q in T], [(k, 0, 0)] * 3, ROW_FUR)

# ------------------------------------------------------------------ the drop tip
ring = {}
for T in body:
    for x, y, z in T:
        if abs(y - CUT) < 0.5:
            key = round(float(math.atan2(z, x)), 1); r = math.hypot(x, z)
            if key not in ring or r > math.hypot(*ring[key]):
                ring[key] = (x, z)
half = [(x, z) for x, z in (ring[k] for k in sorted(ring)) if x > 0.5]
mids = [(0.0, z) for x, z in ring.values() if abs(x) <= 0.5]
RING = sorted(half + [(-x, z) for x, z in half] + mids, key=lambda q: math.atan2(q[1], q[0]))


def fur_v(y):
    return 24 + abs(((15 - (CUT - y) * 0.5) % 30) - 15)


def tip_point(k, j):
    y, f = TIP[j]
    x, z = RING[k % len(RING)]
    return np.array((x * f, y, z * f))


def tip_normal(p):
    return np.array((p[0], -0.7 * math.hypot(p[0], p[2]), p[2]))


for k in range(len(RING)):
    A, B = np.array(RING[k]), np.array(RING[(k + 1) % len(RING)])
    wu = min(23.0, float(np.linalg.norm(B - A)) * 0.5)
    for j in range(len(TIP) - 1):
        a0, b0, a1, b1 = tip_point(k, j), tip_point(k + 1, j), tip_point(k, j + 1), tip_point(k + 1, j + 1)
        v0, v1 = fur_v(TIP[j][0]), fur_v(TIP[j + 1][0])
        out = (a0 + b0) / 2 * (1, 0, 1) + (0, -10, 0)
        for P, uv in (((a0, b0, b1), ((24, v0), (24 + wu, v0), (24 + wu, v1))), ((a0, b1, a1), ((24, v0), (24 + wu, v1), (24, v1)))):
            mesh.tri(P, uv, [tip_normal(p) for p in P], ROW_FUR, out)
    a, bb = tip_point(k, len(TIP) - 1), tip_point(k + 1, len(TIP) - 1)
    apex = np.array((0, APEX, 0))
    mesh.tri((a, bb, apex), ((24, fur_v(TIP[-1][0])), (24 + wu, fur_v(TIP[-1][0])), (24, fur_v(APEX))),
             [tip_normal(a), tip_normal(bb), (0, -1, 0)], ROW_FUR, (a + bb) / 2 * (1, 0, 1) + (0, -10, 0))
    body.append([a, bb, apex])
    for j in range(len(TIP) - 1):
        body += [[tip_point(k, j), tip_point(k + 1, j), tip_point(k + 1, j + 1)], [tip_point(k, j), tip_point(k + 1, j + 1), tip_point(k, j + 1)]]


# ------------------------------------------------------------------ the rim shell and the neck
def radius(theta, y):
    """The farthest the body reaches from the axis in direction theta at height y (0 above its apex)."""
    d = np.array((math.sin(theta), -math.cos(theta)))
    best = 0.0
    for T in body:
        pts = []
        for k in range(3):
            p, q = T[k], T[(k + 1) % 3]
            if (p[1] - y) * (q[1] - y) <= 0 and p[1] != q[1]:
                s = p + (q - p) * ((y - p[1]) / (q[1] - p[1]))
                pts.append(np.array((s[0], s[2])))
        if len(pts) < 2:
            continue
        a, bb = pts[0], max(pts[1:], key=lambda s: np.linalg.norm(s - pts[0]))
        den = d[0] * (bb - a)[1] - d[1] * (bb - a)[0]
        if abs(den) < 1e-9:
            continue
        t = (a[0] * (bb - a)[1] - a[1] * (bb - a)[0]) / den          # distance along the ray
        s = (a[0] * d[1] - a[1] * d[0]) / den                        # position along the segment
        if -1e-6 <= s <= 1 + 1e-6 and t > best:
            best = t
    return best


def neck_radius(y):
    ys = [p[0] for p in NECK]
    return float(np.interp(y, ys, [p[1] for p in NECK])) if ys[0] <= y <= ys[-1] else 0.0


SIDES = 14
LEVELS = [-90.0, -101.9, -112.6, STEM[0][0] + STEM_DY]


def shell_point(k, j):
    y = LEVELS[j]
    th = 2 * math.pi * (k % SIDES) / SIDES
    r = radius(th, min(-2.0, max(APEX + 1, y)))
    r = max((r + RIM) / math.cos(math.pi / SIDES) if y > APEX else 0.0, neck_radius(y))     # chords outside the rim
    return np.array((r * math.sin(th), y, -r * math.cos(th)))


# the outline: the body and its tip pushed out by RIM and turned inside out, so only the far side draws and the white
# keeps one width all round, under the body too
def ground(i):
    x, y, z, _ = mesh.v[i]
    return np.array((x, y + BONE_Y, z), float) / SIZE


solid = [[ground(c[0]) for c in t[:3]] for t in mesh.tris]
planes = {}
for P in solid:
    n = -np.cross(P[1] - P[0], P[2] - P[0])            # front faces wind clockwise
    n = n / (np.linalg.norm(n) or 1)
    for q in P:
        here = planes.setdefault(tuple(q), [])
        if all(n @ m < 0.99 for m in here):
            here.append(n)


def pushed(q):
    N = np.array(planes[tuple(q)])
    o = np.linalg.lstsq(N.T @ N + 0.05 * np.eye(3), N.T @ np.ones(len(N)) * RIM, rcond=None)[0]
    o *= RIM / max(1e-6, float(np.median(N @ o)))
    length = np.linalg.norm(o)
    return q + o * min(1.0, 1.7 * RIM / (length or 1))


for P in solid:
    n = -np.cross(P[1] - P[0], P[2] - P[0])
    mesh.tri([pushed(q) for q in P], [WHITE_UV] * 3, [UP] * 3, ROW_FLAT, -n)
GLOW_DEFAULT = '8,3,.5'           # option 1 of the five Wolf was shown (GLOW=off turns it off)
GLOW = os.environ.get('GLOW', GLOW_DEFAULT)
if GLOW == 'off':
    GLOW = ''
if GLOW:                        # the soft white glow inside the rim: width inward, shells, brightest
    GW, GN, GT = (float(x) for x in GLOW.split(','))
    n_black = len(solid)

    def taper(q):
        return float(np.interp(q[1], [-120.0, -104.0, -76.0], [0.0, 0.1, 1.0]))

    def inward(q, d):
        return q - (pushed(q) - q) * (d * taper(q) / RIM)

    for k in range(1, int(GN) + 1):              # outermost first
        for P in solid:
            n = -np.cross(P[1] - P[0], P[2] - P[0])
            mesh.tri([inward(q, GW * k / (GN + 1)) for q in P], [(45, 74 + 4 * (k - 1))] * 3, [UP] * 3, ROW_FLAT, -n)
    moved = {}
    for i in range(len(mesh.tris)):
        if i >= n_black:
            break
        t = mesh.tris[i]
        for c in range(3):
            vi = t[c][0]
            if vi not in moved:
                q = np.array((mesh.v[vi][0], mesh.v[vi][1] + BONE_Y, mesh.v[vi][2]), float) / SIZE
                near = min((p for P in solid for p in P), key=lambda p: np.linalg.norm(p - q))
                r = inward(near, GW)
                moved[vi] = len(mesh.v)
                mesh.v.append(tuple(int(round(x)) for x in (SIZE * r[0], SIZE * r[1] - BONE_Y, SIZE * r[2])) + (0,))
            t[c] = (moved[vi],) + tuple(t[c][1:])

# the neck: the white flaring from the tip into the stem's foot
shell = [[shell_point(k, j) for j in range(len(LEVELS))] for k in range(SIDES)]
for k in range(SIDES):
    for j in range(len(LEVELS) - 1):
        a0, b0, a1, b1 = shell[k][j], shell[(k + 1) % SIDES][j], shell[k][j + 1], shell[(k + 1) % SIDES][j + 1]
        inward = -((a0 + b0 + a1 + b1) / 4 * (1, 0, 1))
        for P in ((a0, b0, b1), (a0, b1, a1)):
            mesh.tri(P, [WHITE_UV] * 3, [UP] * 3, ROW_FLAT, inward)

# ------------------------------------------------------------------ the front slope
# The idle pose leans forward and Botamon's body sits behind the tip's axis, so from the side the upper front slope
# looked thinner than the back one. Its front half (body, tip, rim and neck) is filled out by this much to match.
FILL = [(-116.0, 0.0), (-108.0, 0.3), (-99.0, 2.0), (-88.0, 3.5), (-78.0, 4.0), (-68.0, 2.8), (-60.0, 2.0), (-36.0, 0.0)]
MIDDLE = -2.0                   # z of the body's middle
for i, (x, y, z, pad) in enumerate(mesh.v):
    gx, gy, gz = ground(i)
    r = math.hypot(gx, gz - MIDDLE)
    if gz < MIDDLE and r:
        dz = float(np.interp(gy, [p[0] for p in FILL], [p[1] for p in FILL])) * (MIDDLE - gz) / r
        mesh.v[i] = (x, y, int(round(z - SIZE * dz)), pad)
mesh.vi = {v[:3]: i for i, v in enumerate(mesh.v)}
if GLOW:                        # drop the vertices nothing uses any more
    used_v = sorted({c[0] for t in mesh.tris for c in t[:3]})
    re_v = {o: i for i, o in enumerate(used_v)}
    mesh.v = [mesh.v[o] for o in used_v]
    for t in mesh.tris:
        for c in range(3):
            t[c] = (re_v[t[c][0]],) + tuple(t[c][1:])
    mesh.vi = {v[:3]: i for i, v in enumerate(mesh.v)}

# ------------------------------------------------------------------ the stem
mesh.part = 1


def stem_point(k, j):
    y, rx, rz = STEM[j]
    th = 2 * math.pi * (k % SIDES) / SIDES                     # the shell's sides, so the ring is shared
    return np.array((rx * math.sin(th), y + STEM_DY, -rz * math.cos(th)))


# a sleeve from the stem's foot down into the neck, so a leaning stem opens no gap; turned inside out like the neck, so
# only its far side draws and it never covers the pointed tip
for k in range(SIDES):
    a, bb = stem_point(k, 0), stem_point(k + 1, 0)
    c, d = (np.array((q[0] * .75, q[1] + SLEEVE, q[2] * .75)) for q in (a, bb))
    out = np.array((a[0] + bb[0], 0, a[2] + bb[2]))
    for P in ((a, bb, d), (a, d, c)):
        mesh.tri(P, [WHITE_UV] * 3, [UP] * 3, ROW_FLAT, -out)


def stem_uv(y):
    """y: ground height."""
    u, v, w, h = STEM_RECT
    top, foot = STEM[-1][0] + STEM_DY, STEM[0][0] + STEM_DY
    return (u + 1, v + 1 + (h - 3) * min(1.0, max(0.0, (y - top) / (foot - top))))


def around(p):
    return (p[0], -1.5 * math.hypot(p[0], p[2]), p[2])


STEM_WHITE = -20 + STEM_DY         # from here down the stem is plain white
for k in range(SIDES):
    for j in range(len(STEM) - 1):
        a0, b0, a1, b1 = stem_point(k, j), stem_point(k + 1, j), stem_point(k, j + 1), stem_point(k + 1, j + 1)
        outward = (a0 + b0 + a1 + b1) / 4 * (1, 0, 1)
        for P in ((a0, b0, b1), (a0, b1, a1)):
            mesh.tri(P, [stem_uv(p[1]) for p in P], [UP if p[1] >= STEM_WHITE else around(p) for p in P], ROW_FLAT, outward)

# the stem's foot is closed from below: a fallen pose would otherwise look up into the tube
for k in range(SIDES):
    mesh.tri((stem_point(k, 0), stem_point(k + 1, 0), np.array((0, STEM[0][0] + STEM_DY, 0))), [WHITE_UV] * 3, [UP] * 3,
             ROW_FLAT, (0, 1, 0))

# the rounded notch between the two leaf roots
TY, TX, TZ = STEM[-1][0] + STEM_DY, STEM[-1][1], STEM[-1][2]
DIP = -49 + STEM_DY


def notch(t):
    return (-TX * (1 - t) ** 2 + TX * t * t, (1 - t) ** 2 * TY + 2 * t * (1 - t) * DIP + t * t * TY, TZ - (TZ - 7.7) * 4 * t * (1 - t))


NOTCH = [notch(i / 4) for i in range(5)]
BY = -52 + STEM_DY
green_uv = stem_uv(TY)
for (x, y, z), (x2, y2, z2) in zip(NOTCH, NOTCH[1:]):
    faces = [(((x, y, -z), (x2, y2, -z2), (x2, y2, z2)), (0, -1, 0)), (((x, y, -z), (x2, y2, z2), (x, y, z)), (0, -1, 0)),
             (((0, BY, 9.7), (x, y, z), (x2, y2, z2)), (0, 0, 1)), (((0, BY, -9.7), (x2, y2, -z2), (x, y, -z)), (0, 0, -1))]
    for P, out in faces:
        P = [np.array(p, float) for p in P]
        mesh.tri(P, [green_uv] * 3, [(out[0], out[1] - 0.3, out[2])] * 3, ROW_FLAT, out)

# ------------------------------------------------------------------ the leaves
along = [0.0]
for (x0, y0, _), (x1, y1, _) in zip(LEAF, LEAF[1:]):
    along.append(along[-1] + math.hypot(x1 - x0, y1 - y0))


LEAF_THICK = 6.0                # a leaf is a lens: the midrib stands this far above and below the mid surface (mock-up units)
LEAF_CUP = 8.0                  # the edges curl up this far above the midrib's mid surface (a shallow gutter)
LEAF_WIDEST = max(w for _, _, w in LEAF)


def leaf_vert(sign, i, side, face):
    """face +1 the upper surface, -1 the lower one; both meet on the edges and at the tip."""
    x, y, w = LEAF[i]
    u0, v0, uw, vh = LEAF_RECT
    u = u0 + 15 + (13 * side if w > 0.1 else 0)
    k = min(1.0, w / LEAF_WIDEST)                       # 0 at the tip, 1 where the leaf is widest
    dy = -LEAF_CUP * k * abs(side)                       # edges curl up
    if side == 0:
        dy -= face * LEAF_THICK * k                      # the midrib is the ridge of both surfaces
    return (np.array((sign * x, y + STEM_DY + dy, side * w)), (u, v0 + (vh - 1) * along[i] / along[-1]))


for sign in (1, -1):
    mesh.part = 2 if sign > 0 else 3
    for i in range(len(LEAF) - 1):
        for c in (-1, 0):
            for face in (1, -1):
                q = [leaf_vert(sign, i, c, face), leaf_vert(sign, i + 1, c, face),
                     leaf_vert(sign, i + 1, c + 1, face), leaf_vert(sign, i, c + 1, face)]
                n = np.cross(q[2][0] - q[0][0], q[3][0] - q[1][0])     # one normal for the quad: its two triangles pack as one primitive
                n = n / (np.linalg.norm(n) or 1)
                if n[1] * face > 0:                      # outward: up for the upper surface, down for the lower one
                    n = -n
                # the underside is lit like the top (as the flat leaf was), keeping a lateral lean so the lens reads round
                N = n if face > 0 else np.array((n[0] * 0.6, -1.0, n[2] * 0.6))
                N = np.round(N * 4) / 4                  # a coarse grid: neighbours share normals, which are resident bytes
                if np.cross(q[1][0] - q[0][0], q[2][0] - q[0][0]) @ n > 0 or np.cross(q[2][0] - q[0][0], q[3][0] - q[0][0]) @ n > 0:
                    q = [q[0], q[3], q[2], q[1]]         # the quad's winding is decided once, so its triangles stay a pair
                for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                    mesh.tri([v[0] for v in tri], [v[1] for v in tri], [N] * 3, ROW_LEAF)

# ------------------------------------------------------------------ write the objects
# each part's vertices are stored about its bone's pivot (tools/models/field_animations/nyokimon_leaves)
prims = mesh.prims()
tmd = m.tmd
while len(tmd.objects) < 4:
    tmd.objects.append(mmd.TMDObject())
tmd.verts, tmd.norms = [], []
stem_at = np.array(STEM_PIVOT)
foot, root = (np.array(mesh.v[mesh.vert(p)][:3]) for p in (np.array((0, STEM[0][0] + STEM_DY, 0)),
                                                          np.array((LEAF[0][0], LEAF[0][1] + STEM_DY, 0))))
assert tuple(foot) == STEM_PIVOT and tuple(root - foot) == LEAF_PIVOTS[0], (foot, root - foot)
ORIGIN = [(0, 0, 0), STEM_PIVOT] + [tuple(int(c) for c in stem_at + p) for p in LEAF_PIVOTS]
for oi, ob in enumerate(tmd.objects):
    vi, ni, encoded = {}, {}, []
    for part, head in prims:
        if part == oi:
            head = dict(head, verts=[vi.setdefault(v, len(vi)) for v in head['verts']],
                        norms=[ni.setdefault(n, len(ni)) for n in head['norms']])
            encoded.append(mmd.Prim.encode(head))
    ob.vert_start, ob.nvert, ob.norm_start, ob.nnorm, ob.prims = len(tmd.verts), len(vi), len(tmd.norms), len(ni), encoded
    tmd.verts += [tuple(c - o for c, o in zip(mesh.v[v][:3], ORIGIN[oi])) + (0,) for v in vi]
    tmd.norms += [mesh.n[n] for n in ni]
V = np.array([v[:3] for v in mesh.v], float)
print(f'{len(mesh.tris)} triangles in {len(prims)} primitives, {len(mesh.v)} verts, {len(mesh.n)} normals; '
      f'height {-(V[:, 1].min() + BONE_Y):.0f}, width {np.ptp(V[:, 0]):.0f}, depth {np.ptp(V[:, 2]):.0f}', file=sys.stderr)


# ------------------------------------------------------------------ texture page (Botamon's own, edited in place)
def c15(rgb):
    return mmd.rgba_to_c15(*[int(max(1, min(255, round(c)))) for c in rgb])


donor_idx = np.frombuffer(bytes(tim.idx), np.uint8).reshape(tim.h, W)
idx = donor_idx.copy()

# eyes: the glow two texels toward the middle, in the resting window and in every eye frame
EYE_X, EYE_Y, SHIFT = 18, 17, 2


def eye_weight(u, v):
    r, r2 = math.hypot(u + SHIFT - EYE_X, v - EYE_Y), math.hypot(u - EYE_X, v - EYE_Y)
    return max(min(1.0, max(0.0, (14 - r) / 5)), min(1.0, max(0.0, (10 - r2) / 3)))


for v in range(24):                          # nothing below the eye window: the mouth's fur stays Botamon's
    for u in range(44):
        k = int(round(SHIFT * eye_weight(u, v)))
        if k:
            idx[v, u] = donor_idx[v, min(47, u + k)]
for frame in range(6):                       # 24 x 16 frames at u 48 + 24 i, drawn over the window at (8, 8)
    fu = 48 + 24 * frame
    for v in range(16):
        for u in range(24):
            k = int(round(SHIFT * eye_weight(8 + u, 8 + v)))
            if k:
                idx[v, fu + u] = donor_idx[v, fu + min(23, u + k)]

# mouth: the windows are stored as bare fur (Botamon's closed frame); the build draws Tsunomon's mouth on them from the
# player's disc (tools/models/babies/nyokimon_mouth.py)
for fu in (72, 96, 120):
    idx[16:32, fu:fu + 24] = donor_idx[16:32, 48:72]

# the leaf: Tanemon's, torn edge and bite filled, in Nyokimon's greens
leaf_tim = mmd.load_tim(os.path.join(CH, 'ALLTIM.TIM'), LEAF_DONOR)
leaf = np.frombuffer(bytes(leaf_tim.idx), np.uint8).reshape(leaf_tim.h, leaf_tim.w)
filled = leaf[48:96, 0:32].copy()
for v in range(48):
    full = [u for u in range(32) if leaf[48 + v, u]]
    for u in range(32):
        if full and not leaf[48 + v, u]:
            filled[v, u] = leaf[48 + v, min(full, key=lambda a: abs(a - u))]
        elif not full:
            filled[v, u] = filled[v - 1, u]
u0, v0, uw, vh = LEAF_RECT
idx[v0:v0 + vh, u0:u0 + uw] = filled
used = [int(leaf[48 + v, u]) for v in range(48) for u in range(32) if leaf[48 + v, u]]


def bright(c):
    return 0.3 * ((c & 31) * 8) + 0.59 * (((c >> 5) & 31) * 8) + 0.11 * (((c >> 10) & 31) * 8)


mean = sum(bright(leaf_tim.pal[4][i]) for i in used) / len(used)
row = list(leaf_tim.pal[4])
for i in set(used):
    k = max(0, bright(row[i]) / mean)
    h = min(1, 31 / max(1e-9, max(c * k / 8 for c in LEAF_GREEN)))
    r, g, bl = (max(1, int(round(c * k / 8 * h))) for c in LEAF_GREEN)
    row[i] = (row[i] & 0x8000) | r | (g << 5) | (bl << 10)
tim.pal[ROW_LEAF] = row

# flat row: entries 1..7 the stem (green to white), (the last one is also the rim's)
WHITE = (228, 232, 238)


def mix(a, bb, t):
    return tuple(a[i] + (bb[i] - a[i]) * t for i in range(3))


stem_colours = [mix(LEAF_GREEN, WHITE, i / 6) for i in range(7)]
tim.pal[ROW_FLAT] = [0] + [c15(c) for c in stem_colours + [WHITE] * 8]
if GLOW:
    GW, GN, GT = (float(x) for x in GLOW.split(','))
    for k in range(int(GN)):                     # 9.. greys from GT of the rim's white down toward the fur
        f = GT * (1 - k / GN)
        tim.pal[ROW_FLAT][9 + k] = c15(mix((66, 66, 60), WHITE, f))
        idx[72 + 4 * k:76 + 4 * k, 44:48] = 9 + k
u0, v0, uw, vh = STEM_RECT
for v in range(vh):
    # sprout height of this texel row, from the stem's top (green) to its foot (white)
    y = STEM[-1][0] + (STEM[0][0] - STEM[-1][0]) * (v - 1) / (vh - 3)
    w = min(1.0, max(0.0, (y - -44) / 24))
    idx[v0 + v, u0:u0 + uw] = 1 + int(round(6 * w * w * (3 - 2 * w)))

# the tournament's flat sprite (renderFlatDigimon): CLUT row 15, four 15x15 frames at u 224/240, v 96/112
ICON = ['.LL.........LL.',
        '.LLLL.....LLLL.',
        '..RLLLL.LLLLR..',
        '.....RLSLR.....',
        '.......S.......',
        '......WWW......',
        '.....WwwwW.....',
        '....WFFFFFW....',
        '...WFFFFFFFW...',
        '..WFFYFFFYFFW..',
        '..WFFFFFFFFFW..',
        '..WFFoFFFoFFW..',
        '..WFFFoooFFFW..',
        '...WFFFFFFFW...',
        '....WWWWWWW....']
ICON_PAL = {'.': None, 'F': (48, 48, 42), 'f': (72, 72, 64), 'W': (200, 206, 216), 'w': (240, 240, 244), 'Y': (240, 220, 8),
            'o': (112, 112, 101), 'L': (143, 168, 45), 'R': (112, 132, 36), 'S': (80, 100, 28)}
keys = list(ICON_PAL)
tim.pal[15] = [0] + [mmd.rgba_to_c15(*ICON_PAL[k]) for k in keys[1:]] + [0] * (16 - len(keys))
for f, (fu, fv) in enumerate(((224, 96), (240, 96), (224, 112), (240, 112))):
    idx[fv:fv + 16, fu:fu + 16] = 0
    for yy, line in enumerate(ICON):
        for xx, ch in enumerate(line):
            if f % 2 and ch == 'Y':
                ch = 'o'
            idx[fv + yy, fu + xx] = keys.index(ch)
tim.idx[:] = idx.tobytes()

os.makedirs(OUT, exist_ok=True)
mp, tp = os.path.join(OUT, 'Nyokimon.MMD'), os.path.join(OUT, 'Nyokimon.TIM')
open(mp, 'wb').write(m.build())
open(tp, 'wb').write(tim.to_bytes())
print(f'MMD {os.path.getsize(mp)} B', file=sys.stderr)
print(f'{mp}:{DONOR}:{tp}:0:Nyokimon')
