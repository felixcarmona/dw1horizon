"""Partner sizes: per-bone proportions and one uniform size, baked after the field overlay.

content/models/imports/sizes.json names, per imported species, an optional
`bones` map (bone -> factor), a `width` map (bone -> factor on that bone's own mesh, x only or [kx, ky, kz]), a `squash` list (part of a bone's mesh shortened or lengthened along one axis), a `move` list (single vertices of a bone's mesh moved), a `joints` list (the offsets of child bones moved
along with a squash, in every animation, so they stay attached), a `reshape` list (part of a bone's own mesh scaled,
turned and moved), a `paint` list (parts of the mesh drawn with recoloured copies of their palette rows), a `palette`
list (colours of the species' own palette recoloured in place, see palette()), a `pose` list
(bone rotations set at the start of a clip or added all through it, its motion kept), a `floor` list (clips lifted so
their lowest point stands on the floor), the `ground` bones (those whose lowest point stays on the ground; all by
default) and a uniform `factor`. A bone factor scales the
bone's whole subtree, like a pose scale would: its vertices and the offsets of
its descendants in every animation (battle and field), so a child that should
keep its size takes the inverse factor. Lowered or raised feet are put back on
the ground in every clip. The uniform factor is then baked with the field
cycles retimed to keep their follow pace (tools/models/resize.py).

The species record follows the model: height, radius, the condition bubble and
the effect points attached to a bone.
"""
import copy
import importlib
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


def _ground(model, skeleton, on=None):
    """The lowest point of the idle (of the bones `on` only, when given)."""
    if on is not None:
        skeleton = [(o if b in on else -1, parent) for b, (o, parent) in enumerate(skeleton)]
    pts = sizes_tools.posed_points(model, skeleton)
    return max(p[1] for p in pts)


def bake_bones(data, skeleton, bones, on=None):
    """Scale each listed bone's subtree (bone -> factor) in mesh and every animation; keep the idle on the ground (the
    lowest point of the bones `on`, when given: the feet, so a held staff may reach below them)."""
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    ground = _ground(model, skeleton, on)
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
    lift = round(ground - _ground(model, skeleton, on))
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


def move(data, skeleton, moves):
    """Move single vertices of a bone's own mesh (`by`: vertex number inside the bone's mesh -> [dx, dy, dz]); the bone must
    still have the `nverts` vertices the moves were made for. Animations and the other bones stay as they are."""
    model = mmd.MMD.parse(data, len(skeleton))
    tmd = model.tmd
    for m in moves:
        ob = tmd.objects[skeleton[m['bone']][0]]
        if ob.nvert != m['nverts']:
            raise ValueError(f"move: bone {m['bone']} has {ob.nvert} vertices, not {m['nverts']}")
        for n, d in m['by'].items():
            i = ob.vert_start + int(n)
            x, y, z, p = tmd.verts[i]
            tmd.verts[i] = (_clamp(x + d[0], 'vertex'), _clamp(y + d[1], 'vertex'), _clamp(z + d[2], 'vertex'), p)
    return model.build()


def joints(data, skeleton, moves):
    """Move the offsets of the listed child bones (`bones`) from their parent along one axis (`axis` 0-2) by `k` around
    `pivot` (default 0) in every animation: the rest pose takes the pivot and `add` (units added to the offset), the keys
    (changes of offset) only `k`."""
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
                v[j] = _clamp(pivot + (v[j] - pivot) * k + float(move.get('add', 0)), 'pose offset')
            for ins in a.instrs:
                if ins['op'] != 'key':
                    continue
                for block in ins['bones']:
                    if block['bone'] in bones and channel in block['vals']:
                        block['vals'][channel] = _clamp(block['vals'][channel] * k, 'key offset')
    return model.build()



def _row_verts(ob, rows):
    """The numbers (inside the bone's mesh) of the vertices of the faces drawn with palette rows `rows`."""
    out = set()
    for p in ob.prims:
        d = p.decode()
        if d['cba'] and (d['cba'] >> 6) - 488 in rows:
            out |= set(d['verts'])
    return out


def _moved(v, part):
    """Vertex v (x, y, z) scaled around `pivot`, turned in the x-z plane around `turn_pivot` and moved by `offset`."""
    import math
    k = part.get('scale', 1.0)
    kx, ky, kz = k if isinstance(k, (list, tuple)) else (k, k, k)
    px, py, pz = part.get('pivot', (0, 0, 0))
    x, y, z = px + (v[0] - px) * kx, py + (v[1] - py) * ky, pz + (v[2] - pz) * kz
    if part.get('turn'):
        a = math.radians(float(part['turn']))
        c, s = math.cos(a), math.sin(a)
        tx, tz = part.get('turn_pivot', (0, 0))
        dx, dz = x - tx, z - tz
        x, z = tx + dx * c - dz * s, tz + dx * s + dz * c
    ox, oy, oz = part.get('offset', (0, 0, 0))
    return x + ox, y + oy, z + oz


def reshape(data, skeleton, parts):
    """(model, moved vertex counts): part of a bone's own mesh moved, one part after another: the vertices of the faces
    drawn with palette rows `rows`, all but those (`outside`), or all of them, scaled (`scale`, one factor or
    [kx, ky, kz]) around `pivot`, turned `turn` degrees in the x-z plane around `turn_pivot` ([x, z]) and moved by
    `offset`; animations and the other bones stay as they are."""
    model = mmd.MMD.parse(data, len(skeleton))
    tmd = model.tmd
    counts = []
    for part in parts:
        ob = tmd.objects[skeleton[int(part['bone'])][0]]
        chosen = set(range(ob.nvert))
        if 'rows' in part:
            chosen = _row_verts(ob, set(part['rows']))
        elif 'outside' in part:
            chosen -= _row_verts(ob, set(part['outside']))
        for n in sorted(chosen):
            i = ob.vert_start + n
            x, y, z, p = tmd.verts[i]
            tmd.verts[i] = tuple(_clamp(c, 'vertex') for c in _moved((x, y, z), part)) + (p,)
        counts.append(len(chosen))
    return model.build(), counts


def _start_pose(anim, nb, slot):
    player = mmd.AnimPlayer(anim, nb, slot)
    player.tick(stop_at_infinite_loop=True)
    return player.pose


def pose(data, skeleton, poses):
    """Set the rotations of bones (`bones`: bone -> [rx, ry, rz], 4096 a turn) at the first tick of the clips of `slots`,
    or with `add` turn them by those amounts all through the clip: the clip's own motion of those bones (its keys) is
    kept on top."""
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    for entry in poses:
        done = set()
        for slot in entry['slots']:
            ai = model.anims.table[slot] if slot < len(model.anims.table) else None
            if ai is None or ai in done:
                continue
            done.add(ai)
            a = model.anims.anims[ai]
            start = _start_pose(a, nb, slot)
            r0 = 3 if a.has_scale else 0
            for b, rot in entry['bones'].items():
                b = int(b)
                for j in range(3):
                    turn = int(rot[j]) if entry.get('add') else (int(rot[j]) - start[b][3 + j] + 2048) % 4096 - 2048
                    a.pose[b - 1][r0 + j] = _clamp(a.pose[b - 1][r0 + j] + turn, 'pose rotation')
    return model.build()


def _clip_feet(model, skeleton, slot, max_ticks=2000):
    """The lowest point of the mesh (its largest y, Y down) at every tick of slot's clip until it ends or loops."""
    nb = len(skeleton)
    player = mmd.AnimPlayer(model.anims.anims[model.anims.table[slot]], nb, slot)
    verts = [(b, list(model.tmd.obj_verts(o))) for b, (o, _) in enumerate(skeleton) if o >= 0]
    out = []
    for _ in range(max_ticks):
        if not player.tick(stop_at_infinite_loop=True):
            break
        pose = [list(v) for v in player.pose]
        pose[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
        W = [None] * nb

        def world(b):
            if W[b] is None:
                v = pose[b]
                R = mmd.rot_matrix(*v[3:6])
                L = [[R[i][j] * v[j] / 4096 for j in range(3)] + [v[6 + i]] for i in range(3)] + [[0, 0, 0, 1]]
                parent = skeleton[b][1]
                W[b] = mmd.mat_mul(world(parent), L) if parent >= 0 else L
            return W[b]
        out.append(max(max(world(b)[1][0] * x + world(b)[1][1] * y + world(b)[1][2] * z + world(b)[1][3]
                           for x, y, z, _ in vs) for b, vs in verts) + player.root[1])
    return out


def ground(data, skeleton, entries):
    """(model, lifts): the clips of `slots` raised or lowered (their bones under the root) to put a point of the clip on
    the floor (Y 0): its first tick (`at` "start"), its deepest tick (default) or its highest one ("highest"); with `like`,
    every clip takes the lift that slot's clip needs."""
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    carriers = [c for c in range(1, nb) if skeleton[c][1] == 0]
    pick = {'start': lambda f: f[0], 'deepest': max, 'highest': min}
    lifts, done = {}, set()
    for entry in entries:
        how = pick[entry.get('at', 'deepest')]
        shared = round(-how(_clip_feet(model, skeleton, entry['like']))) if 'like' in entry else None
        for slot in entry['slots']:
            ai = model.anims.table[slot] if slot < len(model.anims.table) else None
            if ai is None or ai in done:
                continue
            done.add(ai)
            lift = shared if shared is not None else round(-how(_clip_feet(model, skeleton, slot)))
            a = model.anims.anims[ai]
            ti = _translation(a)
            for c in carriers:
                a.pose[c - 1][ti[1]] = _clamp(a.pose[c - 1][ti[1]] + lift, 'grounded pose')
            lifts[str(slot)] = lift
    return model.build(), lifts


def close_loops(data, skeleton, slots):
    """(model, closed): the repeating clips of `slots` (and every slot sharing their stream) closed over their last ticks
    (tools/motionloopfix.py), so a bone offset does not creep a little on every pass: the rounding of the resize, or a
    coalesced carriage, left the head and chest offsets a few units off per loop, and a long walk lifted them a body high.
    Streams that already close are left alone; `closed` lists the slots repaired."""
    import motionloopfix
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    streams = {model.anims.table[s] for s in slots if s < len(model.anims.table) and model.anims.table[s] is not None}
    closed = []
    for index in sorted(streams):
        slot = next(s for s, i in enumerate(model.anims.table) if i == index)
        animation, report = motionloopfix.repair_animation(model, skeleton, slot)
        if animation is None:
            continue
        model.anims.anims[index] = animation
        closed.append(slot)
    return model.build(), closed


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


def _brightness(c):
    r, g, b, _ = mmd.c15_to_rgba(c)
    return (r + g + b) / 3


def _matched(row, ramp, part):
    """Palette row `row` with its colours `entries` ([first, last], default 1-15) taken from `ramp` (15-bit colours):
    by brightness (`match` "nearest": the ramp colour nearest to the colour's brightness plus `lift`; "steps": the
    brightness from `lo` over `span` cut into as many steps as the ramp has, moved `bias` steps; "rank": the entries
    in order of brightness spread over the ramp, moved `bias` steps; "scale": every channel multiplied by the ratio
    that takes entry `ref` to the ramp's first colour, `strength` of the way, so neighbouring colours keep their
    contrast); the other colours and the
    semi-transparency bit stay."""
    import math
    first, last = part.get('entries', (1, len(row) - 1))
    order = sorted(ramp, key=_brightness)
    n = len(order)
    chosen = [i for i in range(first, last + 1) if row[i] & 0x7fff]
    ranks = {i: k for k, i in enumerate(sorted(chosen, key=lambda i: _brightness(row[i])))}
    if part['match'] == 'scale':
        to, base = mmd.c15_to_rgba(ramp[0])[:3], mmd.c15_to_rgba(row[int(part['ref'])])[:3]
        k = float(part.get('strength', 1))
    out = list(row)
    for i in chosen:
        light = _brightness(row[i])
        if part['match'] == 'nearest':
            c = min(ramp, key=lambda c: abs(_brightness(c) - (light + float(part.get('lift', 0)))))
        elif part['match'] == 'scale':
            c = mmd.rgba_to_c15(*[min(255, round(v * (1 + k * (t / max(1, f) - 1))))
                                  for v, t, f in zip(mmd.c15_to_rgba(row[i])[:3], to, base)])
        else:
            if part['match'] == 'steps':
                t = min(1.0, max(0.0, (light - float(part['lo'])) / float(part['span'])))
                j = math.ceil(t * n) - 1
            elif part['match'] == 'rank':
                j = round(ranks[i] * (n - 1) / max(1, len(chosen) - 1))
            else:
                raise ValueError(f'paint: unknown match {part["match"]}')
            c = order[max(0, min(n - 1, j + int(part.get('bias', 0))))]
        out[i] = (c & 0x7fff) | (row[i] & 0x8000)
    return out


def _source_ramp(source):
    """The colours `entries` of palette row `row` of species `species`' texture on the player's disc."""
    tim = mmd.load_tim(mmd.ALLTIM, int(source['species']))
    return [tim.pal[int(source['row'])][i] for i in source['entries']]


def paint(data, texture, skeleton, parts):
    """(model, texture, proof): each part's bones (`bones`; only their faces `prims` if listed) drawn with recoloured
    copies of the palette rows they use (`rows`), put in the texture's empty rows: the blue-violet tones take the `ramp`
    (dark to light; `prims` is a list, or a map from bone to its list), or the colours are matched to `from` (palette colours of a disc species, see _matched); the colours
    in `set` (colour number -> rgb) replace theirs. A part with `to` makes no row: its faces move to that palette row. `texels` renumbers the colours of the texture's pixels inside `box`
    ([x0, y0, x1, y1], end excluded) by `map` (old number -> new). Every other face and colour stays as it is."""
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
        # `to`: the faces join a palette row that is already there (an earlier part's new one, or a native one)
        new = {r: part['to'] for r in part['rows']} if 'to' in part else {}
        for r in part['rows'] if 'to' not in part else []:
            if not free:
                raise ValueError('paint: no empty palette row left')
            new[r] = free.pop(0)
            if 'from' in part:
                row = _matched(tim.pal[r], _source_ramp(part['from']), part)
            else:
                row = _painted(tim.pal[r], [tuple(c) for c in part['ramp']]) if 'ramp' in part else list(tim.pal[r])
            for c, rgb in part.get('set', {}).items():
                row[int(c)] = mmd.rgba_to_c15(*rgb)
            tim.pal[new[r]] = row
            rows.append([r, new[r]])
        if 'texels' in part:
            (x0, y0, x1, y1), renumber = part['texels']['box'], {int(a): b for a, b in part['texels']['map'].items()}
            for y in range(y0, y1):
                for x in range(x0, x1):
                    tim.idx[y * tim.w + x] = renumber.get(tim.idx[y * tim.w + x], tim.idx[y * tim.w + x])
        for b in part['bones']:
            ob = model.tmd.objects[skeleton[int(b)][0]]
            listed = part.get('prims')
            if isinstance(listed, dict):        # faces per bone: {"bone": [prim numbers]}
                listed = listed.get(str(b), [])
            for n, p in enumerate(ob.prims):
                if listed is not None and n not in listed:
                    continue
                d = p.decode()
                row = (d['cba'] >> 6) - 488 if d['cba'] else None
                if row in new:
                    d['cba'] = (d['cba'] & 63) | ((488 + new[row]) << 6)
                    ob.prims[n] = mmd.Prim.encode(d)
    return model.build(), tim.to_bytes(), dict(rows=rows)


def _palette_match(c, when):
    r, g, b, _ = mmd.c15_to_rgba(c)
    hi, lo = max(r, g, b), min(r, g, b)
    return (hi <= when.get('value_max', 255) and hi - lo <= when.get('spread_max', 255)
            and lo < when.get('min_below', 256))


def palette(texture, parts):
    """(texture, changed colour count): the species' own palette recoloured in place, part after part: in palette rows
    `rows` (default all but `skip_rows`), the colours `entries` (default all) that match `when` (`value_max`: brightest
    channel at most; `spread_max`: brightest minus darkest channel at most; `min_below`: darkest channel under; 0-255)
    take `scale` ([r, g, b] multipliers) and `add` ([r, g, b]), from their own channels or, with `grey`, all three from
    the red one; `set` (colour number -> rgb) replaces colours outright. Transparent colours (0) and the
    semi-transparency bit stay. The faces keep their rows, so every part of the model drawn with a row changes.
    A part with `copy` ([x0, y0, x1, y1], end excluded) and `to` ([x, y]) copies that block of the texture's pixels
    instead. A part with `finish` (a module, as in a row's `finish`) hands the texture to its `finish`, for what colours and
    blocks cannot say."""
    tim = mmd.Tim4(texture)
    changed = 0
    for part in parts:
        if 'finish' in part:
            done = mmd.Tim4(importlib.import_module(part['finish']).finish(tim.to_bytes()))
            changed += sum(a != b for a, b in zip(done.idx, tim.idx))
            changed += sum(a != b for old, new in zip(tim.pal, done.pal) for a, b in zip(old, new))
            tim = done
            continue
        if 'copy' in part:
            (x0, y0, x1, y1), (x, y) = part['copy'], part['to']
            block = [list(tim.idx[v * tim.w + x0:v * tim.w + x1]) for v in range(y0, y1)]
            for n, line in enumerate(block):
                for k, c in enumerate(line):
                    at = (y + n) * tim.w + x + k
                    changed += tim.idx[at] != c
                    tim.idx[at] = c
            continue
        rows = part.get('rows', [r for r in range(tim.ch) if r not in part.get('skip_rows', [])])
        when = part.get('when', {})
        scale, add = part.get('scale', (1, 1, 1)), part.get('add', (0, 0, 0))
        for r in rows:
            pal = tim.pal[int(r)]
            for i in part.get('entries', range(16)):
                c = pal[int(i)]
                if c == 0:
                    continue
                if str(i) in part.get('set', {}):
                    rgb = part['set'][str(i)]
                elif ('scale' in part or 'add' in part) and _palette_match(c, when):
                    src = mmd.c15_to_rgba(c)[:3]
                    if part.get('grey'):
                        src = (src[0],) * 3
                    rgb = [v * k + a for v, k, a in zip(src, scale, add)]
                else:
                    continue
                rgb = [max(0, min(255, int(v))) for v in rgb]
                pal[int(i)] = (mmd.rgba_to_c15(*rgb) & 0x7fff | (c & 0x8000)) or 0x8000
                changed += 1
    return tim.to_bytes(), changed


def apply(data, skeleton, sid, row, pace=True):
    """(model, proof): the bone proportions and uniform factor of manifest row `row` baked into model `data`. With
    `pace` false a uniform factor scales the clips without retiming the field cycles (a model that must keep its size)."""
    nb = len(skeleton)
    mmd.exe().add_type(int(sid), skeleton)
    before = sizes_tools.extent(sizes_tools.posed_points(mmd.MMD.parse(data, nb), skeleton))
    if row.get('squash'):
        data = squash(data, skeleton, row['squash'])
    if row.get('move'):
        data = move(data, skeleton, row['move'])
    if row.get('decals'):
        # a decal drawn on the very corners of the surface under it flickers behind it: lift it off
        from tools.models import mesh_cleanup
        model = mmd.MMD.parse(data, nb)
        for part in row['decals']:
            oi, (x0, y0, x1, y1), (dx, dy, dz) = skeleton[part['bone']][0], part['texels'], part['by']
            verts = model.tmd.obj_verts(oi)
            sides = {}
            for pi, prim in enumerate(model.tmd.objects[oi].prims):
                d = prim.decode()
                if d['uv'] and all(x0 <= u <= x1 and y0 <= v <= y1 for u, v in d['uv']):
                    sides.setdefault(1 if sum(verts[i][0] for i in d['verts']) > 0 else -1, []).append(pi)
            if not sides:
                raise ValueError(f"{sid}: no decal in texels {part['texels']}")
            for side, faces in sorted(sides.items()):
                mesh_cleanup.offset_layer(model, oi, faces, (side * dx, dy, dz))
        data = model.build()
    if row.get('joints'):
        data = joints(data, skeleton, row['joints'])
    bones = {int(b): float(k) for b, k in row.get('bones', {}).items()}
    cum, lift = [1.0] * nb, 0
    if bones:
        data, cum, lift = bake_bones(data, skeleton, bones, {int(b) for b in row['ground']} if 'ground' in row else None)
    width = {int(b): ([float(c) for c in k] if isinstance(k, list) else float(k)) for b, k in row.get('width', {}).items()}
    if width:
        data = widen(data, skeleton, width)
    reshaped = []
    if row.get('reshape'):
        data, reshaped = reshape(data, skeleton, row['reshape'])
    factor = float(row['factor'])
    paced = pace
    if factor != 1.0 and not pace:
        data = resize_tools.resize(data, nb, factor)
    elif factor != 1.0:
        try:
            data = resize_tools.resize_with_pace(data, skeleton, int(sid), factor)
        except ValueError as why:
            # an incomplete field cycle, or retimed cycles that no longer fit the partner buffer
            if 'repeating field cycle' not in str(why) and 'storage budget' not in str(why):
                raise
            paced = False
            data = resize_tools.resize(data, nb, factor)
    if row.get('pose'):
        data = pose(data, skeleton, row['pose'])
    lifts = {}
    if row.get('floor'):
        data, lifts = ground(data, skeleton, row['floor'])
    closed = []
    if row.get('close_loops'):
        data, closed = close_loops(data, skeleton, row['close_loops'])
    after = sizes_tools.extent(sizes_tools.posed_points(mmd.MMD.parse(data, nb), skeleton))
    proof = dict(applied=True, factor=factor, bones={str(b): k for b, k in sorted(bones.items())}, width={str(b): k for b, k in sorted(width.items())},
                 paced=paced, ground_lift=lift, **({'reshaped': reshaped} if reshaped else {}),
                 **({'clip_lifts': lifts} if lifts else {}), **({'closed_loops': closed} if closed else {}), height_before=round(before[0]), height_after=round(after[0]),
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
