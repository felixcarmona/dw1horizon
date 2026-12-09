"""Botamon (type 1) -> YukimiBotamon: Botamon's own mesh, UVs and animations, its ears bigger, in one flat snow white,
with our own face painted where Botamon's eyes and mouth are, so every blink and mouth frame follows Botamon's.

The shapes below are drawn by us in a front view of the face (image units: X = 3 x + 225, Y = 3 y + 324, in the
posed model's units; y negative is up) and sampled back into the texture through Botamon's own UVs.
Texture: eye frames 24x16 at (48+24k, 0) copied to (8,8); mouth frames at (48+24k, 16) copied to (0,24). The upper
face uses CLUT row 0, the rest of the head row 1. Row 15's sprite area (u>=224, v>=96) is left alone.

    .venv/bin/python tools/models/babies/authoring/yukimibotamon.py    # build/babies-authoring/YukimiBotamon.MMD/.TIM
"""
import os
import numpy as np, cv2
from lib import Baby, mmd, OUT

b = Baby('YukimiBotamon', 1)
tmd, tim = b.m.tmd, b.tim
ob = tmd.objects[0]
(bone,) = [i for i, (oi, _) in enumerate(mmd.exe().skeleton[1]) if oi == 0]
bind = [list(v) for v in mmd.simulate(b.m.anims.anims[b.m.anims.table[0]], mmd.exe().bone_count[1])[0][0]]
bind[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
M = np.array(mmd.bone_matrices(b.m, bind)[bone], float)
R, T = M[:3, :3], M[:3, 3]
V0 = b.verts(0) @ R.T + T                                          # posed: y negative is up, ground at 0

# ---------------------------------------------------------------- the face, drawn by us
INK, WHITE = (24, 24, 24), (232, 240, 240)
GREY, GLINT = (104, 104, 104), (168, 168, 176)
BLUSH = (232, 160, 168)
CHEEK = [tuple(int(w + (c - w) * a / 255) & ~7 for w, c in zip(WHITE, BLUSH)) for a in (56, 104, 152, 176)]
BLUE = [(48, 72, 104), (64, 88, 120), (80, 104, 136), (96, 128, 160)]
SS = 2                                                             # the drawing is 2x the 450x330 face view
W, H = 450 * SS, 330 * SS


def px(points):
    return np.array([(round(x * SS), round(y * SS)) for x, y in points], np.int32)


def oval(img, c, r, colour, angle=0):
    cv2.ellipse(img, tuple(px([c])[0]), tuple(int(round(v * SS)) for v in r), angle, 0, 360, colour, -1)


def line(img, points, width, colour=INK):
    cv2.polylines(img, [px(points)], False, colour, int(width * SS))


def cut_eye(img, centre, radii, a, c, glints):
    """An oval eye cut by the straight lid through a and c: only what lies below it stays."""
    eye = np.zeros(img.shape[:2], np.uint8)
    oval(eye, centre, radii, 1)
    yy, xx = np.mgrid[0:H, 0:W] / SS
    eye[yy < a[1] + (xx - a[0]) * (c[1] - a[1]) / (c[0] - a[0])] = 0
    for p, r, col in glints:
        spot = np.zeros_like(eye)
        oval(spot, p, r, 1)
        img[(eye > 0) & (spot > 0)] = col
        eye[spot > 0] = 0
    img[eye > 0] = INK


def draw_eye(img, k):
    """The left eye (the right one is its mirror) in Botamon's eye states: 0 angry, 1 half-lidded, 2 closed smile,
    3 dome, 4 arch, 5 open."""
    if k == 5:
        oval(img, (126, 146), (35, 29), INK, -20)
        oval(img, (131, 130), (11, 9), GREY, -20)
        oval(img, (131, 129), (7, 6), GLINT, -20)
        oval(img, (120, 166), (7, 6), GLINT)
    elif k == 0:
        cut_eye(img, (126, 147), (35, 28), (110, 120), (161, 153), [((114, 160), (8, 7), GLINT), ((132, 142), (9, 6), GREY)])
    elif k == 1:
        cut_eye(img, (126, 145), (35, 30), (93, 149), (161, 139), [((115, 162), (8, 7), GLINT)])
    elif k == 3:                                                   # a dome: the upper half only
        cv2.ellipse(img, tuple(px([(127, 156)])[0]), (35 * SS, 34 * SS), 0, 180, 360, INK, -1)
        oval(img, (124, 136), (11, 9), GLINT)
    elif k == 2:
        line(img, [(93, 144), (101, 151), (113, 156), (127, 158), (141, 156), (152, 151), (160, 144)], 11)
    else:
        line(img, [(93, 150), (101, 137), (113, 129), (127, 126), (141, 129), (152, 137), (160, 150)], 11)


def draw_mouth(img, k):
    """The left half of the mouth (mirrored): 0 closed, 1 small, 2 medium, 3 big."""
    lip = [(150, 190), (153, 206), (165, 216), (182, 218), (201, 215), (216, 207), (226, 194)]
    bag = {2: [(188, 208), (194, 232), (207, 248), (226, 253)], 3: [(177, 204), (183, 230), (200, 250), (226, 257)]}
    if k == 1:
        line(img, [(194, 220), (203, 233), (214, 239), (226, 240)], 8)
    line(img, lip, 11)
    if k in bag:                                                   # an open mouth covers the middle of the lip
        shape = [bag[k][0], (206, 209), (216, 206), (226, 194), (226, bag[k][-1][1])] + bag[k][::-1][1:]
        cv2.fillPoly(img, [px(shape)], BLUE[0])
        for n, scale in enumerate((0.75, 0.52, 0.3)):
            cy = (shape[0][1] + bag[k][-1][1]) / 2 + 4
            cv2.fillPoly(img, [px([(225 + (x - 225) * scale, cy + (y - cy) * scale) for x, y in shape])], BLUE[n + 1])
        line(img, bag[k][:-1] + [(226, bag[k][-1][1])], 7)
        line(img, shape[:4], 6)


def face(eye, mouth):
    """The whole front view for one eye and one mouth state, mirrored down the middle."""
    img = np.full((H, W, 3), WHITE, np.uint8)
    for level, radii in zip(CHEEK, ((21, 31), (17, 26), (13, 20), (8, 13))):
        oval(img, (82, 186), radii, level)
    draw_eye(img, eye)
    draw_mouth(img, mouth)
    img[:, W // 2:] = img[:, :W // 2][:, ::-1]
    return img


# ---------------------------------------------------------------- Botamon's UVs: which point of the face each texel shows
tris = []
for p in ob.prims:
    d = p.decode()
    ids, uv = d['verts'], d['uv']
    for c in [(0, 1, 2)] + ([(1, 3, 2)] if len(ids) == 4 else []):
        P = np.array([V0[ids[k]] for k in c])
        tris.append((P, np.array([uv[k] for k in c], float), (d['cba'] >> 6) - 488))
front = [t for t in tris if t[0][:, 2].mean() <= 0]


def surface(u, v):
    """The front-face point shown at texture position (u, v), or None."""
    for P, uv, row in front:
        A = np.array([uv[1] - uv[0], uv[2] - uv[0]]).T
        if abs(np.linalg.det(A)) < 1e-6:
            continue
        s, t = np.linalg.solve(A, np.array((u, v)) - uv[0])
        if s >= -0.02 and t >= -0.02 and s + t <= 1.02:
            return P[0] + s * (P[1] - P[0]) + t * (P[2] - P[0]), row
    return None


SUB = 4
samples = {}                                                       # texel -> (face-view pixels, CLUT row)
for u in range(48):
    for v in range(40):
        got = [surface(u + (i + 0.5) / SUB, v + (j + 0.5) / SUB) for i in range(SUB) for j in range(SUB)]
        got = [g for g in got if g]
        if got:
            at = [(min(W - 1, max(0, int((3 * p[0] + 225) * SS))), min(H - 1, max(0, int((3 * p[1] + 324) * SS))))
                  for p, _ in got]
            samples[u, v] = (at, got[0][1])

PALETTE = {0: [WHITE, INK, GREY, GLINT] + CHEEK,
           1: [WHITE, INK, GREY, GLINT] + CHEEK + BLUE}


def texel(img, key):
    """Palette index of one texel: dark ink wins from a third of the texel, so thin strokes stay whole."""
    if key not in samples:
        return 1
    at, row = samples[key]
    got = np.array([img[y, x] for x, y in at], float)
    dark = got.sum(1) < 200
    mean = got[dark].mean(0) if dark.mean() >= 0.34 else got[~dark].mean(0)
    pal = np.array(PALETTE[row], float)
    return 1 + int(((pal - mean) ** 2).sum(1).argmin())


# ---------------------------------------------------------------- the texture page
page = np.frombuffer(bytes(tim.idx), np.uint8).reshape(tim.h, tim.w).copy()
sprite = page[96:, 224:].copy()
page[:] = 1
page[96:, 224:] = sprite

neutral = face(5, 0)
for u, v in samples:
    page[v, u] = texel(neutral, (u, v))
for k in range(6):
    img = face(k, 0)
    for u in range(24):
        for v in range(16):
            page[v, 48 + 24 * k + u] = texel(img, (8 + u, 8 + v))
for k in range(4):
    img = face(5, k)
    for u in range(24):
        for v in range(16):
            page[16 + v, 48 + 24 * k + u] = texel(img, (u, 24 + v))
tim.idx = bytearray(page.tobytes())
for row, colours in PALETTE.items():
    tim.pal[row] = [0] + [mmd.rgba_to_c15(*c) for c in colours] + [0] * (15 - len(colours))

# the back and the upper sides borrow face texels in Botamon: point them at plain white instead
ob.prims = list(ob.prims)
for i, p in enumerate(ob.prims):
    d = p.decode()
    if V0[d['verts']][:, 2].mean() > -10:
        d['uv'] = [(200, 80)] * len(d['uv'])
        ob.prims[i] = mmd.Prim.encode(d)

# ---------------------------------------------------------------- bigger ears (after the painting: the face stays put)
CENTRE, RADII = np.array((0, -45, 0.)), np.array((73, 48, 72.))
GROW = np.array((53 / 39, 46 / 34, 80 / 63))


def ears(p):
    if not (abs(p[0]) > 24 and p[1] < -72 and np.linalg.norm((p - CENTRE) / RADII) > 0.97):
        return p
    t = min(1, max(0, (abs(p[0]) - 24) / 16))
    ty = min(1, max(0, (-72 - p[1]) / 16))
    weight = t * t * (3 - 2 * t) * ty * ty * (3 - 2 * ty)
    root = np.array((np.sign(p[0]) * 26, -76, 8.))
    return p + (root + (p - root) * GROW - p) * weight


V1 = np.array([ears(p) for p in V0])
back = np.linalg.inv(R)
tmd.verts = list(tmd.verts)
for i, p in enumerate((V1 - T) @ back.T):
    tmd.verts[ob.vert_start + i] = (int(round(p[0])), int(round(p[1])), int(round(p[2])), tmd.verts[ob.vert_start + i][3])

# each normal follows its vertex: the inverse transpose of the local stretch
owner = {}
for p in ob.prims:
    d = p.decode()
    for n, v in zip(d['norms'], d['verts']):
        owner.setdefault(n, v)
tmd.norms = list(tmd.norms)
for n, v in owner.items():
    if np.allclose(V0[v], V1[v]):
        continue
    J = np.column_stack([ears(V0[v] + e) - ears(V0[v] - e) for e in np.eye(3) * 0.5])
    nx, ny, nz, pad = tmd.norms[ob.norm_start + n]
    posed = np.linalg.solve(J.T, R @ np.array((nx, ny, nz), float))
    local = back @ posed
    local *= np.linalg.norm((nx, ny, nz)) / max(np.linalg.norm(local), 1e-9)
    tmd.norms[ob.norm_start + n] = (int(round(local[0])), int(round(local[1])), int(round(local[2])), pad)

os.makedirs(OUT, exist_ok=True)
mmd_path, tim_path = os.path.join(OUT, 'YukimiBotamon.MMD'), os.path.join(OUT, 'YukimiBotamon.TIM')
open(mmd_path, 'wb').write(b.m.build())
open(tim_path, 'wb').write(tim.to_bytes())
view = np.concatenate([face(k, m) for k, m in ((5, 0), (0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 1), (5, 2), (5, 3))])
cv2.imwrite(os.path.join(OUT, 'YukimiBotamon-face.png'), cv2.cvtColor(view, cv2.COLOR_RGB2BGR))
cv2.imwrite(os.path.join(OUT, 'YukimiBotamon-tex.png'), cv2.resize(
    np.array([mmd.c15_to_rgba(tim.pal[1][i])[:3] for i in tim.idx], np.uint8).reshape(tim.h, tim.w, 3)[..., ::-1],
    None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST))
print(mmd_path, os.path.getsize(mmd_path), 'bytes')
