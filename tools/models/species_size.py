"""Partner sizes: per-bone proportions and one uniform size, baked after the field overlay.

content/models/imports/sizes.json names, per imported species, an optional
`bones` map (bone -> factor), a `width` map (bone -> factor on that bone's own mesh, x only or [kx, ky, kz]), a `squash` list (part of a bone's mesh shortened or lengthened along one axis), a `joints` list (the offsets of child bones moved
along with a squash, in every animation, so they stay attached), a `paint` list (parts of the mesh drawn with
recoloured copies of their palette rows) and a uniform `factor`. A bone factor scales the
bone's whole subtree, like a pose scale would: its vertices and the offsets of
its descendants in every animation (battle and field), so a child that should
keep its size takes the inverse factor. Lowered or raised feet are put back on
the ground in every clip. The uniform factor is then baked with the field
cycles retimed to keep their follow pace (tools/models/resize.py).

The species record follows the model: height, radius, the condition bubble and
the effect points attached to a bone.
"""
import copy
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for p in (ROOT, os.path.join(ROOT, 'tools')):
    if p not in sys.path:
        sys.path.insert(0, p)
import mmd
import sizes as sizes_tools
from tools.models import resize as resize_tools

MANIFEST = os.path.join(ROOT, 'content/models/imports/sizes.json')


def rows():
    import json
    with open(MANIFEST) as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith('_')}


def variant_row(row, release):
    """Row `row` as it applies to source release `release` (its `variants` entry, e.g. another factor
    for another release's model), or the row itself."""
    over = row.get('variants', {}).get(release) if release else None
    return {**row, **over} if over else row


def _translation(a):
    return (6, 7, 8) if a.has_scale else (3, 4, 5)


def _clamp(v, what):
    v = int(round(v))
    if not -32768 <= v <= 32767:
        raise ValueError(f'{what} leaves signed 16-bit storage')
    return v


def cumulative(skeleton, bones):
    """Each bone's scale: the product of its own factor and every ancestor's."""
    out = []
    for b, (_, parent) in enumerate(skeleton):
        k = float(bones.get(b, 1.0))
        out.append(k * (out[parent] if 0 <= parent < b else 1.0))
    return out


def _ground(model, skeleton):
    pts = sizes_tools.posed_points(model, skeleton)
    return max(p[1] for p in pts)


def bake_bones(data, skeleton, bones):
    """Scale each listed bone's subtree (bone -> factor) in mesh and every animation; keep the idle on the ground."""
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    ground = _ground(model, skeleton)
    cum = cumulative(skeleton, bones)
    tmd = model.tmd
    for b, (o, _) in enumerate(skeleton):
        if o < 0 or cum[b] == 1.0:
            continue
        ob = tmd.objects[o]
        for i in range(ob.vert_start, ob.vert_start + ob.nvert):
            x, y, z, p = tmd.verts[i]
            tmd.verts[i] = (_clamp(x * cum[b], 'vertex'), _clamp(y * cum[b], 'vertex'), _clamp(z * cum[b], 'vertex'), p)
    parent_scale = [cum[parent] if parent >= 0 else 1.0 for _, parent in skeleton]
    for a in model.anims.anims:
        ti = _translation(a)
        for c in range(1, nb):
            if parent_scale[c] != 1.0:
                v = a.pose[c - 1]
                for j in ti:
                    v[j] = _clamp(v[j] * parent_scale[c], 'pose offset')
        for ins in a.instrs:
            if ins['op'] != 'key':
                continue
            for block in ins['bones']:
                c = block['bone']
                if c < nb and parent_scale[c] != 1.0:
                    for ch in ('tx', 'ty', 'tz'):
                        if ch in block['vals']:
                            block['vals'][ch] = _clamp(block['vals'][ch] * parent_scale[c], 'key offset')
    lift = round(ground - _ground(model, skeleton))
    if lift:
        carriers = [c for c in range(1, nb) if skeleton[c][1] == 0]
        for a in model.anims.anims:
            ti = _translation(a)
            for c in carriers:
                a.pose[c - 1][ti[1]] = _clamp(a.pose[c - 1][ti[1]] + lift, 'grounded pose')
    return model.build(), cum, lift


def widen(data, skeleton, width):
    """Widen the mesh of each listed bone (bone -> factor on its own vertices' x, or [kx, ky, kz] per axis):
    animations, offsets and the other bones stay as they are, so no clip changes."""
    model = mmd.MMD.parse(data, len(skeleton))
    tmd = model.tmd
    for b, k in width.items():
        kx, ky, kz = k if isinstance(k, (list, tuple)) else (k, 1.0, 1.0)
        ob = tmd.objects[skeleton[b][0]]
        for i in range(ob.vert_start, ob.vert_start + ob.nvert):
            x, y, z, p = tmd.verts[i]
            tmd.verts[i] = (_clamp(x * kx, 'vertex'), _clamp(y * ky, 'vertex'), _clamp(z * kz, 'vertex'), p)
    return model.build()


def squash(data, skeleton, cuts):
    """Shorten (k < 1) or lengthen (k > 1) part of a bone's own mesh along one axis (`axis` 0-2) around `pivot`: the vertices
    listed in `verts` (numbers inside the bone's mesh), those on the far side of `below`, or all of them; animations and
    the other bones stay as they are."""
    model = mmd.MMD.parse(data, len(skeleton))
    tmd = model.tmd
    for cut in cuts:
        ob = tmd.objects[skeleton[cut['bone']][0]]
        axis, k, pivot = cut['axis'], float(cut['k']), float(cut['pivot'])
        for n, i in enumerate(range(ob.vert_start, ob.vert_start + ob.nvert)):
            v = list(tmd.verts[i])
            if 'verts' in cut and n not in cut['verts']:
                continue
            if 'below' in cut and not v[axis] < cut['below']:
                continue
            v[axis] = _clamp(round(pivot + (v[axis] - pivot) * k), 'vertex')
            tmd.verts[i] = tuple(v)
    return model.build()


def joints(data, skeleton, moves):
    """Move the offsets of the listed child bones (`bones`) from their parent along one axis (`axis` 0-2) by `k` around
    `pivot` (default 0) in every animation: the rest pose takes the pivot, the keys (changes of offset) only `k`."""
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    for move in moves:
        axis, k, pivot = move['axis'], float(move['k']), float(move.get('pivot', 0))
        bones = {int(b) for b in move['bones']}
        channel = ('tx', 'ty', 'tz')[axis]
        for a in model.anims.anims:
            j = _translation(a)[axis]
            for c in bones:
                v = a.pose[c - 1]
                v[j] = _clamp(pivot + (v[j] - pivot) * k, 'pose offset')
            for ins in a.instrs:
                if ins['op'] != 'key':
                    continue
                for block in ins['bones']:
                    if block['bone'] in bones and channel in block['vals']:
                        block['vals'][channel] = _clamp(block['vals'][channel] * k, 'key offset')
    return model.build()


# paint: the blue-violet tones of a palette row (blue over red by more than 12 and over green by more than 25, every
# channel under 175) take the ramp's dark, middle or light colour by brightness (mean under 62, under 95, above)
PAINT_STEPS = (62, 95)


def _painted(row, ramp):
    out = []
    for c in row:
        r, g, b, _ = mmd.c15_to_rgba(c)
        if c & 0x7fff and b > r + 12 and b > g + 25 and max(r, g, b) < 175:
            mean = (r + g + b) / 3
            step = sum(mean >= s for s in PAINT_STEPS)
            c = mmd.rgba_to_c15(*ramp[step]) | (c & 0x8000)
        out.append(c)
    return out


def paint(data, texture, skeleton, parts):
    """(model, texture, proof): each part's bones (`bones`) drawn with recoloured copies (`ramp`, dark to light) of the
    palette rows they use (`rows`), put in the texture's empty rows; every other face and colour stays as it is."""
    model = mmd.MMD.parse(data, len(skeleton))
    tim = mmd.Tim4(texture)
    free = [r for r in range(tim.ch) if not any(tim.pal[r])]
    used = set()
    for ob in model.tmd.objects:
        for p in ob.prims:
            d = p.decode()
            if d['cba']:
                used.add((d['cba'] >> 6) - 488)
    free = [r for r in free if r not in used]
    rows = []
    for part in parts:
        new = {}
        for r in part['rows']:
            if not free:
                raise ValueError('paint: no empty palette row left')
            new[r] = free.pop(0)
            tim.pal[new[r]] = _painted(tim.pal[r], [tuple(c) for c in part['ramp']])
            rows.append([r, new[r]])
        for b in part['bones']:
            ob = model.tmd.objects[skeleton[int(b)][0]]
            for n, p in enumerate(ob.prims):
                d = p.decode()
                row = (d['cba'] >> 6) - 488 if d['cba'] else None
                if row in new:
                    d['cba'] = (d['cba'] & 63) | ((488 + new[row]) << 6)
                    ob.prims[n] = mmd.Prim.encode(d)
    return model.build(), tim.to_bytes(), dict(rows=rows)


def apply(data, skeleton, sid, row):
    """(model, proof): the bone proportions and uniform factor of manifest row `row` baked into model `data`."""
    nb = len(skeleton)
    mmd.exe().add_type(int(sid), skeleton)
    before = sizes_tools.extent(sizes_tools.posed_points(mmd.MMD.parse(data, nb), skeleton))
    if row.get('squash'):
        data = squash(data, skeleton, row['squash'])
    if row.get('joints'):
        data = joints(data, skeleton, row['joints'])
    bones = {int(b): float(k) for b, k in row.get('bones', {}).items()}
    cum, lift = [1.0] * nb, 0
    if bones:
        data, cum, lift = bake_bones(data, skeleton, bones)
    width = {int(b): ([float(c) for c in k] if isinstance(k, list) else float(k)) for b, k in row.get('width', {}).items()}
    if width:
        data = widen(data, skeleton, width)
    factor = float(row['factor'])
    paced = True
    if factor != 1.0:
        try:
            data = resize_tools.resize_with_pace(data, skeleton, int(sid), factor)
        except ValueError as why:
            # an incomplete field cycle, or retimed cycles that no longer fit the partner buffer
            if 'repeating field cycle' not in str(why) and 'storage budget' not in str(why):
                raise
            paced = False
            data = resize_tools.resize(data, nb, factor)
    after = sizes_tools.extent(sizes_tools.posed_points(mmd.MMD.parse(data, nb), skeleton))
    proof = dict(applied=True, factor=factor, bones={str(b): k for b, k in sorted(bones.items())}, width={str(b): k for b, k in sorted(width.items())},
                 paced=paced, ground_lift=lift, height_before=round(before[0]), height_after=round(after[0]),
                 point_scale=[round(c * factor, 6) for c in cum])
    return data, proof


def patch_record(s, proof):
    """Scale the record's model size and bone-attached points like the model."""
    s = copy.deepcopy(s)
    k = proof['factor']
    scale = proof['point_scale']
    m = s['model']
    if 'height' in m:
        m['height'] = round(m['height'] * proof['height_after'] / max(1, proof['height_before']))
    if 'radius' in m:
        m['radius'] = round(m['radius'] * k)

    def point(xyz, bone):
        f = scale[bone] if isinstance(bone, int) and 0 <= bone < len(scale) else k
        return [round(c * f) for c in xyz]

    if s.get('condition_bubble'):
        b = s['condition_bubble']
        s['condition_bubble'] = point(b[:3], b[3]) + [b[3]]
    if s.get('effect_origins'):
        out = []
        for e in s['effect_origins']:
            e = list(e)
            if isinstance(e[4], int):
                e[5:8] = point(e[5:8], e[4])
            out.append(e)
        s['effect_origins'] = out
    if s.get('effect_origin_fallback'):
        e = list(s['effect_origin_fallback'])
        if isinstance(e[0], int):
            e[1:4] = point(e[1:4], e[0])
        s['effect_origin_fallback'] = e
    return s
