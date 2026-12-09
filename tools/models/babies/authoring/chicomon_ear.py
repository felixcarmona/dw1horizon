"""Chicomon's ear on its own bone: splits the ear out of the body object, hangs it on a new bone under the body and
keys its swing in every animation (a damped follow-through in Sleep and Hit, never through the floor).

Starts from the one-object model as stored, so run it once, before `encode`:

    .venv/bin/python tools/models/babies/authoring/chicomon_ear.py   # build/babies-authoring/Chicomon.MMD/.TIM
    python3 -m tools.models.babies encode 481 build/babies-authoring/Chicomon.MMD build/babies-authoring/Chicomon.TIM
"""
import copy
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import mmd
from tools.models import babies

SKELETON = [[-1, -1], [-1, 0], [0, 1], [1, 2]]
FIRST_EAR = 143                     # vertices from here on are the ear
# animation slot: (swing in degrees, frames per beat)
SWING = {0: (10, 40), 2: (16, 20), 4: (20, 12), 5: (26, 14), 8: (18, 16), 9: (24, 40), 10: (8, 10), 13: (18, 14),
         14: (8, 40), 40: (30, 14), 42: (28, 16), 43: (10, 40), 46: (20, 22)}
SPRING = {9: 8, 40: 11}            # slot: largest bend in degrees
STEP = 2


def split(m):
    tmd = m.tmd
    assert len(tmd.objects) == 1, 'the ear is already split off'
    body = tmd.objects[0]
    assert body.nvert == body.nnorm
    ear = copy.copy(body)
    ear.prims, rest = [], []
    for p in body.prims:
        d = p.decode()
        used = set(d['verts']) | set(d['norms'])
        if min(used) >= FIRST_EAR:
            d['verts'] = [i - FIRST_EAR for i in d['verts']]
            d['norms'] = [i - FIRST_EAR for i in d['norms']]
            ear.prims.append(mmd.Prim.encode(d))
        else:
            assert max(used) < FIRST_EAR
            rest.append(p)
    V = np.array([v[:3] for v in tmd.verts[FIRST_EAR:]], float)
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    pivot = np.rint(V[V[:, 2] <= z0 + 0.06 * (z1 - z0)].mean(0)).astype(int)
    for i in range(FIRST_EAR, len(tmd.verts)):
        v = tmd.verts[i]
        tmd.verts[i] = tuple(int(v[k] - pivot[k]) for k in range(3)) + tuple(v[3:])
    total = body.nvert
    body.prims, body.nvert, body.nnorm = rest, FIRST_EAR, FIRST_EAR
    ear.vert_start = ear.norm_start = FIRST_EAR
    ear.nvert = ear.nnorm = total - FIRST_EAR
    tmd.objects.append(ear)
    return [int(x) for x in pivot]


def targets(m, anim, slot, pivot, loop):
    """(rx, ry, rz, dx, dy, dz) of the ear bone (4096 = a turn; d = shift of its root) at every frame."""
    n = anim.frame_count
    probe = copy.deepcopy(anim)
    frames = mmd.simulate(probe, 4)[0]
    frames = [frames[min(i, len(frames) - 1)] for i in range(n)]
    swing, beat = SWING.get(slot, SWING[0])
    start, end = (loop[0], loop[1]) if loop else (1, n)
    span = max(1, end - start)
    period = span / max(1, round(span / beat)) if loop else beat
    if slot in SPRING:
        pos = []
        for f in frames:
            q = [list(v) for v in f]
            q[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
            B = np.array(mmd.bone_matrices(m, q)[3], float)
            pos.append(B[:3, 3])
        pos = np.array(pos)
        acc = np.zeros(n)
        acc[1:-1] = pos[2:, 1] - 2 * pos[1:-1, 1] + pos[:-2, 1] + 0.6 * np.diff(pos[:, 2], 2)
        x = v = 0.0
        deg = []
        for i in range(n):
            v += 0.9 * acc[i] - 0.16 * x - 0.22 * v
            x += v
            deg.append(x)
        deg = np.array(deg)
        deg *= SPRING[slot] / max(1e-6, np.abs(deg).max())
        deg *= np.clip((n - 1 - np.arange(n)) / 8, 0, 1)
    else:
        deg = np.zeros(n)
        for i in range(n):
            ph = 2 * math.pi * (i + 1 - start) / period
            deg[i] = swing * (0.6 * math.sin(ph) + 0.3 * math.sin(ph - 1.6))
            if not loop:                                    # from rest and back to rest
                deg[i] *= min(1.0, i / 6, (n - 1 - i) / 6)
    out = [d * 4096 / 360 for d in deg]
    ear = np.array([v[:3] for v in m.tmd.obj_verts(1)], float)

    def lowest(i, rx):
        q = [list(v) for v in frames[i]]
        q[3] = [4096, 4096, 4096, rx, 0, 0] + pivot
        B = np.array(mmd.bone_matrices(m, q)[3], float)
        return (ear @ B[:3, :3].T + B[:3, 3])[:, 1].max()   # y grows downwards, the floor is 0

    turn = np.zeros((n, 6))
    turn[:, 0] = smooth(np.array(out)) if slot in SPRING else out
    body = np.array([v[:3] for v in m.tmd.obj_verts(0)], float)

    def floor(i):                                           # the body itself sinks a little in its squashes
        q = [list(v) for v in frames[i]]
        B = np.array(mmd.bone_matrices(m, q)[2], float)
        return B, max(2.0, (body @ B[:3, :3].T + B[:3, 3])[:, 1].max())

    if slot == 9:                                           # rolled over: the ear eases out onto the floor
        first = next(i for i in range(n) if lowest(i, out[i]) > floor(i)[1])
        sink = body.mean(0) - pivot
        sink *= 14 / np.linalg.norm(sink)
        rest = np.array(outwards(m, floor(n - 1)[0], ear, pivot, floor(n - 1)[1]) + list(sink))
        for i in range(max(0, first - 3), n):
            u = min(1.0, (i - first + 3) / 12)
            u = u * u * (3 - 2 * u)
            turn[i] = (1 - u) * turn[i] + u * rest
    elif slot != 40:                                        # a hit is a quick tumble: the ear stays on the head
        lift = np.zeros(n)
        for i in range(n):
            if lowest(i, out[i]) <= floor(i)[1]:
                continue
            tries = [s * k for k in range(32, 1056, 32) for s in (1, -1)]
            free = [t for t in tries if lowest(i, out[i] + t) <= floor(i)[1]]
            lift[i] = free[0] if free else min(tries + [0], key=lambda t: lowest(i, out[i] + t))
        turn[:, 0] += smooth(lift)
    turn = np.rint(turn).astype(int)
    if loop:
        turn[end - 1] = turn[start - 1]
    return turn.tolist()


def smooth(x):
    pad = np.concatenate([x[:1], x[:1], x, x[-1:], x[-1:]])
    return np.convolve(pad, np.ones(5) / 5, 'valid')        # no snapping


def outwards(m, body, ear, pivot, floor):
    """The turn that lays the ear out from its root, away from the body, as low as the floor allows."""
    A, root = body[:3, :3], body[:3, :3] @ pivot + body[:3, 3]
    tip = ear[np.argsort(np.linalg.norm(ear, axis=1))[-10:]].mean(0)
    verts = np.array([v[:3] for v in m.tmd.obj_verts(0)], float) @ A.T + body[:3, 3]
    away = root - verts.mean(0)
    away[1] = 0
    away /= max(1e-6, np.linalg.norm(away))
    for el in range(-30, 80, 3):
        to = away * math.cos(math.radians(el)) + np.array((0, -math.sin(math.radians(el)), 0))
        a, b = tip / np.linalg.norm(tip), np.linalg.solve(A, to)
        b /= np.linalg.norm(b)
        v, c = np.cross(a, b), a @ b
        K = np.array(((0, -v[2], v[1]), (v[2], 0, -v[0]), (-v[1], v[0], 0)))
        M = np.eye(3) + K + K @ K / (1 + c + 1e-9)
        if (ear @ M.T @ A.T + root)[:, 1].max() <= floor:
            break
    return [v * 4096 / (2 * math.pi) for v in (math.atan2(-M[1, 2], M[2, 2]), math.asin(max(-1, min(1, M[0, 2]))),
                                              math.atan2(-M[0, 1], M[0, 0]))]


def key(anim, frame, loop, entry):
    ins = anim.instrs
    at = next(i for i, x in enumerate(ins)
              if x['op'] == 'end' or (x['op'] != 'loop_start' and x['frame'] > frame)
              or (x['op'] == 'loop_end' and x['frame'] >= frame))
    if loop and frame < loop[0] and at and ins[at - 1]['op'] == 'loop_start':
        at -= 1
    for x in ins[:at][::-1]:
        if x['op'] == 'key' and x['frame'] == frame:
            x['bones'].append(entry)
            return
        if x['op'] == 'loop_start' or x.get('frame', frame) < frame:
            break
    ins.insert(at, dict(op='key', frame=frame, bones=[entry]))


def add_ear(data):
    m = mmd.MMD.parse(data, 3)
    pivot = split(m)
    mmd.exe().add_type(481, SKELETON, 'Chicomon')
    m.type, m.nbones = 481, 4
    slots = {}
    for slot, a in enumerate(m.anims.table):
        if a is not None and (a not in slots or (slot in SWING and slots[a] not in SWING)):
            slots[a] = slot
    for a, anim in enumerate(m.anims.anims):
        head = [4096, 4096, 4096] if anim.has_scale else []
        anim.pose.append(head + [0, 0, 0] + pivot)
        end = next((x for x in anim.instrs if x['op'] == 'loop_end'), None)
        loop = (end['jump'], end['frame']) if end else None
        rx = targets(m, anim, slots[a], pivot, loop)
        anim.pose[-1][len(head):] = rx[0][:3] + [pivot[k] + rx[0][3 + k] for k in range(3)]
        last = loop[1] if loop else anim.frame_count
        marks = sorted(set(range(1, last, STEP)) | {last} | ({loop[0]} if loop else set()))
        for f, g in zip(marks, marks[1:]):
            vals = {c: rx[g - 1][k] - rx[f - 1][k] for k, c in enumerate(('rx', 'ry', 'rz', 'tx', 'ty', 'tz'))
                    if k == 0 or any(r[k] for r in rx)}
            key(anim, f, loop, dict(bone=3, div=g - f, vals=vals))
        if not loop:
            key(anim, last, loop, dict(bone=3, div=1, vals={'rx': 0}))
        got = [p[3][3:6] + [p[3][6 + k] - pivot[k] for k in range(3)] for p in mmd.simulate(copy.deepcopy(anim), 4)[0]]
        assert all(got[g - 1] == rx[g - 1] for g in marks if g <= len(got)), (a, rx, got)
    return m.build()


def main():
    model, texture = babies.build_species(481, ROOT / 'extracted')
    new = add_ear(model)
    old, m = mmd.MMD.parse(model, 3), mmd.MMD.parse(new, 4)
    for a, (x, y) in enumerate(zip(old.anims.anims, m.anims.anims)):        # the body must move exactly as before
        (p, i), (q, j) = mmd.simulate(x, 3), mmd.simulate(y, 4)
        assert p == [f[:3] for f in q], f'animation {a}: body changed'
        if i['texs'] != j['texs'] or i['sounds'] != j['sounds']:
            print(f'animation {a}: texture or sound events changed', len(i['texs']), len(j['texs']))
    out = ROOT / 'build/babies-authoring'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'Chicomon.MMD').write_bytes(new)
    (out / 'Chicomon.TIM').write_bytes(texture)
    import motionstorage
    r = motionstorage.require(new, 4)
    print(len(model), '->', len(new), 'bytes; resident', r['resident_bytes'], 'of', r['resident_limit'])


if __name__ == '__main__':
    main()
