"""Botamon (type 1) -> Chicomon: the donor keeps only its skeleton and animations; the mesh, UVs and texture page are
ours, following the look the Council settled: Botamon's body a little lower, Veemon's bright blue, Poyomon's eyes,
Tanemon's mouth and blush, and one ear on top that sweeps back to a point (from Veemon's).

Same conventions as yukimibotamon.py. CLUT rows: 0 skin, 1 eyes, 2 mouth. The eye and mouth frames are Poyomon's and
Tanemon's own texels from the player's disc, composed over the blue."""
from lib import *
import math

b = Baby('Chicomon', 1)
tmd = b.m.tmd

TOP, BOT = -43.0, 44.0
RZ = 0.96
PROFILE_Y = [-43, -41, -35, -20, -5, 25, 37, BOT]
PROFILE_R = [0, 33, 49, 61, 72, 72, 60, 46]


def body_r(y):
    return float(np.interp(y, PROFILE_Y, PROFILE_R))


RINGS = [-41, -35, -28, -19, 7, 24, 35, BOT]                 # eye cell -19..7, mouth cell 7..24
EYE_BAND, MOUTH_BAND = 3, 4


def body_pt(th, y):
    r, a = body_r(y), math.radians(th)
    return (r * math.sin(a), y, -RZ * r * math.cos(a))


ROW_SKIN, ROW_EYE, ROW_MOUTH = 0, 1, 2
BAND_V0, BAND_V1 = 40, 119


def band_u(th):
    a = abs(th)
    g = 0.75 * a if a <= 90 else 67.5 + (a - 90) * (43.0 / 90)
    return 112 + (g if th >= 0 else -g)


def band_v(y):
    return BAND_V0 + (y - TOP) / (BOT - TOP) * (BAND_V1 - BAND_V0)


verts, faces = [], []


def V(p):
    verts.append((float(p[0]), float(p[1]), float(p[2]))); return len(verts) - 1


def quad(ids, uvs, row, ref):
    faces.append(dict(v=list(ids), uv=[(int(round(u)), int(round(v))) for u, v in uvs], row=row, ref=ref))


top = V((0, TOP, 0))
# the face cells need their own edges: azimuths of eyes (13..42) and mouth (-18..18)
cols = [-42, -18, -13, 13, 18, 42, 66, 90, 120, 150, 180, -150, -120, -90, -66]
grid = [[V(body_pt(th, y)) for th in cols] for y in RINGS]
bot = V((0, BOT, 0))
NC = len(cols)
SKIN_UV = [(200, 100), (210, 100), (200, 110), (210, 110)]           # a plain blue patch


def j_of(th):
    return cols.index(th)


def span(i, a, c, uvs, row):
    """One quad across several columns of band i would leave T-junctions, so the face cells are split per column
    and each part gets its share of the frame."""
    js = [j_of(a)]
    while cols[js[-1]] != c:
        js.append((js[-1] + 1) % NC)
    (u0, v0), (u1, v1) = uvs
    for j, k in zip(js, js[1:]):
        fa, fb = (cols[j] - a) / (c - a), (cols[k] - a) / (c - a)
        ua, ub = u0 + (u1 - u0) * fa, u0 + (u1 - u0) * fb
        quad([grid[i][j], grid[i][k], grid[i + 1][j], grid[i + 1][k]], [(ua, v0), (ub, v0), (ua, v1), (ub, v1)],
             row, (0, 0.8 * (RINGS[i] + RINGS[i + 1]) / 2, 0))


def covered(j, i):
    a = cols[j]
    if i == EYE_BAND:
        return -42 <= a < -13 or 13 <= a < 42
    if i == MOUTH_BAND:
        return -18 <= a < 18
    return False


span(EYE_BAND, -42, -13, [(8, 8), (31, 23)], ROW_EYE)       # both eyes drawn the same way round, as Poyomon's
span(EYE_BAND, 13, 42, [(8, 8), (31, 23)], ROW_EYE)
span(MOUTH_BAND, -18, 18, [(0, 24), (23, 39)], ROW_MOUTH)


def band_quad_uv(a, c, ya, yb):
    if a == 180 and c < 0: a = -180
    ua, uc = band_u(a), band_u(c)
    return [(ua, band_v(ya)), (uc, band_v(ya)), (ua, band_v(yb)), (uc, band_v(yb))]


for j in range(NC):
    j1 = (j + 1) % NC
    a, c = cols[j], cols[j1]
    uv = band_quad_uv(a, c, RINGS[0], RINGS[0])
    quad([top, grid[0][j], grid[0][j1]], [((uv[0][0] + uv[1][0]) / 2, band_v(TOP)), uv[0], uv[1]], ROW_SKIN, (0, TOP * 0.8, 0))
    for i in range(len(RINGS) - 1):
        if not covered(j, i):
            quad([grid[i][j], grid[i][j1], grid[i + 1][j], grid[i + 1][j1]], band_quad_uv(a, c, RINGS[i], RINGS[i + 1]),
                 ROW_SKIN, (0, 0.8 * (RINGS[i] + RINGS[i + 1]) / 2, 0))
    quad([bot, grid[-1][j1], grid[-1][j]], SKIN_UV[:3], ROW_SKIN, (0, BOT - 10, 0))

# ---------------------------------------------------------------- the ear: one loft from the front of the head to the tip
# (z, top y, half width, bottom y, or None where it sits on the head)
EAR = [(-45, -33, 14, None), (-33, -46, 24, None), (-20, -62, 31, None), (-8, -71, 36, None), (8, -81, 38, None),
       (22, -79, 35, None), (36, -69, 27, None), (49, -59, 23, -22), (66, -57, 16, -37), (90, -53, 9, -41)]
TIP = (0, -46, 120)


def surface(x, z):
    return float(np.interp(math.hypot(x, z / RZ), [0, 33, 49, 61, 72], [-43, -41, -35, -20, -5]))


rings = []
for z, ty, w, by in EAR:
    base = surface(w, z) + 3 if by is None else (ty + by) / 2
    h = base - ty
    if by is None:      # root: a rounded knob with two low bumps beside the middle
        side = [(w, base), (w * 0.68, base - h * 0.66), (w * 0.40, ty - 1)]
        bottom = surface(0, z) + 8
    else:
        side = [(w * 0.8, base + h * 0.55), (w, base), (w * 0.6, base - h * 0.7)]
        bottom = by
    pts = [(x, y) for x, y in side] + [(0, ty + 3 if by is None else ty)] + [(-x, y) for x, y in reversed(side)] + [(0, bottom)]
    rings.append(([V((x, y, z)) for x, y in pts], (0, (ty + bottom) / 2, z)))
for (r0, c0), (r1, c1) in zip(rings, rings[1:]):
    hidden = rings.index((r1, c1)) <= 6                            # the underside of the root is inside the head
    for k in range(6 if hidden else 8):
        k1 = (k + 1) % 8
        ref = tuple((np.array(c0) + np.array(c1)) / 2)
        quad([r0[k], r0[k1], r1[k], r1[k1]], SKIN_UV, ROW_SKIN, ref)
tip = V(TIP)
nose = V((0, surface(0, -48) + 6, -48))
for k in range(8):
    k1 = (k + 1) % 8
    quad([tip, rings[-1][0][k], rings[-1][0][k1]], SKIN_UV[:3], ROW_SKIN, rings[-1][1])
    quad([nose, rings[0][0][k1], rings[0][0][k]], SKIN_UV[:3], ROW_SKIN, rings[0][1])

# ---------------------------------------------------------------- drop the vertices no face kept (ear parts inside the head)
used = sorted(set(v for f in faces for v in f['v']))
remap = {old: new for new, old in enumerate(used)}
verts = [verts[v] for v in used]
for f in faces:
    f['v'] = [remap[v] for v in f['v']]

# ---------------------------------------------------------------- normals (outward, area weighted) and winding
P = np.array(verts)
nacc = np.zeros((len(verts), 3))
for f in faces:
    ids = f['v']
    corners = [(0, 1, 2)] + ([(1, 3, 2)] if len(ids) == 4 else [])
    for c in corners:
        p0, p1, p2 = (P[ids[k]] for k in c)
        n = np.cross(p1 - p0, p2 - p0)
        centre = (p0 + p1 + p2) / 3
        if n @ (centre - np.array(f['ref'])) < 0: n = -n
        for k in c: nacc[ids[k]] += n
nrm = nacc / np.maximum(np.linalg.norm(nacc, axis=1), 1e-9)[:, None]
for f in faces:                         # front face: cross(v1-v0, v2-v0) against the outward normal
    ids = f['v']; p0, p1, p2 = (P[ids[k]] for k in (0, 1, 2))
    if np.cross(p1 - p0, p2 - p0) @ nrm[ids].mean(0) > 0:
        f['v'][1], f['v'][2] = f['v'][2], f['v'][1]
        f['uv'][1], f['uv'][2] = f['uv'][2], f['uv'][1]

# ---------------------------------------------------------------- write the TMD object
ob = tmd.objects[0]
tmd.verts = [(int(round(x)), int(round(y)), int(round(z)), 0) for x, y, z in verts]
tmd.norms = [(int(round(x * 4096)), int(round(y * 4096)), int(round(z * 4096)), 0) for x, y, z in nrm]
ob.vert_start, ob.nvert, ob.norm_start, ob.nnorm = 0, len(verts), 0, len(verts)
ob.prims = []
for f in faces:
    n = len(f['v'])
    ob.prims.append(mmd.Prim.encode(dict(mode=0x3C if n == 4 else 0x34, flag=0, olen=12 if n == 4 else 9, uv=f['uv'],
                                         cba=0x7A00 + (f['row'] << 6), tsb=5, uvpad=[0] * (n - 2), colors=[],
                                         norms=f['v'], verts=f['v'], pad=[])))

# ---------------------------------------------------------------- texture
t = b.tex
BLUE = (96, 160, 184)
PINK = [(120, 160, 184), (152, 168, 192), (184, 176, 192), (208, 176, 184)]
t[:] = BLUE + (255,)


def blush_at(th, y):
    return np.clip(1.25 - np.hypot((np.abs(th) - 45) / 14.0, (y - 11) / 12.0), 0, 1)


def blush_paint(th, y):
    i = np.clip(np.round(blush_at(th, y) * len(PINK)), 0, len(PINK)).astype(int)
    out = np.zeros(i.shape + (3,), np.uint8) + np.array(BLUE, np.uint8)
    out[i > 0] = np.array(PINK, np.uint8)[i[i > 0] - 1]
    return out


vv, uu = np.mgrid[BAND_V0:BAND_V1 + 1, 0:192].astype(float)
g = np.abs(uu - 112.0)
th = np.where(g <= 67.5, g / 0.75, 90 + (g - 67.5) * (90.0 / 43))
t[BAND_V0:BAND_V1 + 1, 0:192, :3] = blush_paint(th, TOP + (vv - BAND_V0) / (BAND_V1 - BAND_V0) * (BOT - TOP))

fv, fu = np.mgrid[0:16, 0:24].astype(float)
eye_bg = blush_paint(13 + fu * 29 / 23, -19 + fv * 26 / 15)          # the right eye's cell; mirrored for the left
poyo, tane = Baby('x', 29).tex, Baby('x', 44).tex


def eye_frame(x):
    art = cv2.resize(np.ascontiguousarray(poyo[3:18, x + 8:x + 23, :3]), (24, 16), interpolation=cv2.INTER_NEAREST)
    ink = art.astype(int) @ [1, 1, 1] < 235 * 3
    flood = np.pad(ink.astype(np.uint8), 1)
    cv2.floodFill(flood, None, (0, 0), 2)                          # what the outline encloses (the gleam) is eye too
    eye = flood[1:-1, 1:-1] != 2
    f = np.zeros((16, 24, 4), np.uint8); f[..., 3] = 255
    f[..., :3] = np.where(eye[..., None], (art // 8) * 8, BLUE)
    return f


for dst, src_x in {48: 32, 72: 64, 96: 96, 120: 32, 144: 128, 168: 160}.items():
    t[0:16, dst:dst + 24] = eye_frame(src_x)
t[8:24, 8:32] = eye_frame(0)

def mouth_frame(x):
    """Tanemon's mouth: its page holds the centre at column 8 and one lobe to the right, mirrored here."""
    half = tane[24:48, x + 8:x + 24, :3]
    art = np.ascontiguousarray(np.concatenate([half[:, ::-1], half], 1)).astype(float)
    lum_ = art @ [0.299, 0.587, 0.114]
    inside = (art[..., 0] - art[..., 1] > 24) & (lum_ < 175)       # the red of an open mouth
    ink = (lum_ < 110) | inside
    a_ = cv2.resize(ink.astype(np.float32), (24, 22), interpolation=cv2.INTER_AREA)
    red = cv2.resize(inside.astype(np.float32), (24, 22), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((22, 24, 3), np.uint8) + np.array(BLUE, np.uint8)
    canvas[a_ > 0.2] = (24, 24, 32)
    canvas[red > 0.5] = (136, 72, 64)
    f = np.zeros((16, 24, 4), np.uint8); f[..., :3] = canvas[:16]; f[..., 3] = 255
    return f


for dst, src_x in {48: 0, 72: 104, 96: 80, 120: 56}.items():
    t[16:32, dst:dst + 24] = mouth_frame(src_x)
t[24:40, 0:24] = mouth_frame(0)

print(b.save())
print('verts', len(verts), 'faces', len(faces), 'mmd bytes', os.path.getsize(os.path.join(OUT, 'Chicomon.MMD')))
for r in range(3):
    print('row', r, 'colours', len(set(b.tim.pal[r]) - {0}))
