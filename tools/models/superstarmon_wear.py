"""SuperStarmon on Starmon's body: Starmon's mesh and clips wearing SuperStarmon's textures and sunglasses.

Made at build time from the player's two imports; nothing here is game data. Starmon's texture areas are matched to
SuperStarmon's by size and bone, the two areas without a match keep Starmon's art in the new colours, and the glasses
(one bone of the old SuperStarmon) are moved onto the head bone."""
import colorsys
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (ROOT, os.path.join(ROOT, 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import mmd  # noqa: E402

BODY_BONES = 20                     # Starmon's rig
OWN_BONES = 27                      # the SuperStarmon import's rig
HEAD, GLASSES = 1, 26
CLUT_Y = 488
# glasses vertex (local to its bone) -> Starmon's head bone: v @ M + T
M = ((0.943151, 0.0, 0.0), (0.0, 0.934273, -0.156167), (0.0, 0.163588, 0.891886))
T = (0.5, 2.626, -16.15)


def _objects(model, bone):
    return model.tmd.objects[bone - 1]


def _motifs(model, bones):
    """[(palette row, u0, v0, u1, v1, bones)] of the texture areas the faces use, overlapping boxes merged."""
    boxes = {}
    for bone in range(1, bones):
        for prim in _objects(model, bone).prims:
            d = prim.decode()
            if not d.get('uv'):
                continue
            row = (d['cba'] >> 6) - CLUT_Y
            for corners in ((0, 1, 2), (1, 3, 2))[:2 if len(d['uv']) == 4 else 1]:
                uv = [d['uv'][i] for i in corners]
                box = [min(u for u, v in uv), min(v for u, v in uv), max(u for u, v in uv), max(v for u, v in uv),
                       {bone}]
                found = boxes.setdefault(row, [])
                while True:
                    for o in found:
                        if box[0] < o[2] and o[0] < box[2] and box[1] < o[3] and o[1] < box[3]:
                            found.remove(o)
                            box = [min(box[0], o[0]), min(box[1], o[1]), max(box[2], o[2]), max(box[3], o[3]),
                                   box[4] | o[4]]
                            break
                    else:
                        break
                found.append(box)
    return [(row, *box) for row in sorted(boxes) for box in sorted(boxes[row], key=lambda a: a[:4])]


def _match(A, B):
    match, used = {}, set()
    for i, (row, x0, y0, x1, y1, bones) in enumerate(A):
        c = [j for j, (s, a0, b0, a1, b1, other) in enumerate(B)
             if abs((a1 - a0) - (x1 - x0)) <= 1 and abs((b1 - b0) - (y1 - y0)) <= 1 and bones & other and s != 12]
        c.sort(key=lambda j: (j in used, -len(bones & B[j][5]) / len(bones | B[j][5]), j))
        if c:
            match[i] = c[0]
            used.add(c[0])
    for i, a in enumerate(A):       # the face's gem area has its own counterpart
        if a[:3] == (4, 40, 64):
            match[i] = next(j for j, b in enumerate(B) if b[:3] == (7, 152, 24))
    return match


def _recolour(row, c):
    """Starmon's colour in SuperStarmon's scheme."""
    if c == 0:
        return c
    r, g, b, _ = mmd.c15_to_rgba(c)
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    grey = s < 0.3 and v > 0.2
    if row in (4, 5, 6, 7) and 215 <= h <= 300 and s > 0.3:
        h, s, v = 0, 0.02, min(1, 0.42 + 0.62 * v / 0.65 * 0.9)
    elif grey and row in (0, 1, 3, 5):
        h, s, v = 57, (0.55 if v > 0.93 else 0.92), min(1, v * 1.18)
    elif grey and row in (4, 7):
        h, s, v = 55, 0.93, min(1, v * 1.12)
    elif row == 2 and s > 0.3:
        h, s = 205, min(1, s)
    elif row == 8 and s > 0.3:
        h, s = h * 0.3, min(1, s * 1.02)
    else:
        return c
    r, g, b = colorsys.hsv_to_rgb(h / 360, s, v)
    return mmd.rgba_to_c15(int(r * 255), int(g * 255), int(b * 255)) | (c & 0x8000)


def dress(body_mmd, body_tim, own_mmd, own_tim):
    body, own = mmd.MMD.parse(body_mmd, BODY_BONES), mmd.MMD.parse(own_mmd, OWN_BONES)
    skin, tim = mmd.Tim4(body_tim), mmd.Tim4(own_tim)
    A, B = _motifs(body, BODY_BONES), _motifs(own, OWN_BONES)
    match = _match(A, B)

    # texture: SuperStarmon's own, with the unmatched Starmon areas copied into free texels and palette rows
    used = bytearray(256 * 128)
    for row, x0, y0, x1, y1, bones in B:
        for v in range(y0, y1 + 1):
            used[v * 256 + x0:v * 256 + x1 + 1] = bytes([1]) * (x1 - x0 + 1)
    free_row = max(row for row, *rest in B) + 1
    rows, spot = {}, {}
    for i, (row, x0, y0, x1, y1, bones) in enumerate(A):
        if i in match:
            continue
        w, h = x1 - x0 + 1, y1 - y0 + 1
        u, v = next((u, v) for v in range(128 - h + 1) for u in range(256 - w + 1)
                    if not any(used[(v + j) * 256 + u:(v + j) * 256 + u + w].count(1) for j in range(h)))
        for j in range(h):
            used[(v + j) * 256 + u:(v + j) * 256 + u + w] = bytes([1]) * w
            tim.idx[(v + j) * 256 + u:(v + j) * 256 + u + w] = skin.idx[(y0 + j) * 256 + x0:(y0 + j) * 256 + x0 + w]
        if row not in rows:
            rows[row] = free_row + len(rows)
            tim.pal[rows[row]] = [_recolour(row, c) for c in skin.pal[row]]
        spot[i] = (u, v)

    # mesh: Starmon's faces onto those areas, the glasses onto the head
    verts, norms = [], []

    def index(table, value):
        return table.setdefault(value, len(table))

    def moved(v):
        return tuple(int(round(sum(v[k] * M[k][a] for k in range(3)) + T[a])) for a in range(3))

    def turned(n):      # n @ inverse(M) transposed, at the TMD's unit length
        (a, _, _), (_, b, c), (_, d, e) = M
        det = b * e - c * d
        out = (n[0] / a, (e * n[1] - d * n[2]) / det, (b * n[2] - c * n[1]) / det)
        length = sum(x * x for x in out) ** 0.5 or 1
        return tuple(int(round(x / length * 4096)) for x in out)

    for bone in range(1, BODY_BONES):
        obj = _objects(body, bone)
        vlist, nlist, prims = {}, {}, []
        parts = [(body, bone, False)] + ([(own, GLASSES, True)] if bone == HEAD else [])
        for model, source, glasses in parts:
            tmd = model.tmd
            pts = [tuple(v[:3]) for v in tmd.obj_verts(source - 1)]
            normals = [tuple(n[:3]) for n in tmd.obj_norms(source - 1)]
            for prim in _objects(model, source).prims:
                d = prim.decode()
                if d.get('uv') and not glasses:
                    row = (d['cba'] >> 6) - CLUT_Y
                    i = next(i for i, (q, x0, y0, x1, y1, _) in enumerate(A)
                             if q == row and all(x0 <= u <= x1 and y0 <= v <= y1 for u, v in d['uv']))
                    q, x0, y0, x1, y1, _ = A[i]
                    if i in match:
                        s, a0, b0, a1, b1, _ = B[match[i]]
                        d['uv'] = [(int(round(a0 + (u - x0) * (a1 - a0) / max(1, x1 - x0))),
                                    int(round(b0 + (v - y0) * (b1 - b0) / max(1, y1 - y0)))) for u, v in d['uv']]
                    else:
                        s = rows[row]
                        d['uv'] = [(spot[i][0] + u - x0, spot[i][1] + v - y0) for u, v in d['uv']]
                    d['cba'] = (CLUT_Y + s) << 6
                d['verts'] = [index(vlist, moved(pts[i]) if glasses else pts[i]) for i in d['verts']]
                d['norms'] = [index(nlist, turned(normals[i]) if glasses else normals[i]) for i in d['norms']]
                prims.append(mmd.Prim.encode(d))
        obj.prims = prims
        obj.vert_start, obj.nvert = len(verts), len(vlist)
        obj.norm_start, obj.nnorm = len(norms), len(nlist)
        verts += [(*v, 0) for v in vlist]
        norms += [(*v, 0) for v in nlist]
    body.tmd.verts, body.tmd.norms = verts, norms
    data = body.build()
    mmd.MMD.parse(data, BODY_BONES)
    return data, tim.to_bytes()
