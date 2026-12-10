#!/usr/bin/env python3
"""Bake the agreed new Starmon (pose.py, stcmp2.py, retarget.py) into a model: new meshes and real bone animations.

Offline authoring tool: the build only replays the stored model delta. Input is a finished build/council holding the
Starmon this one replaces; the result is in final game units (no size factor on top). Run from the checkout:

  .venv/bin/python tools/models/starmon-new/bake.py OUT.MMD
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / 'tools/models'), str(ROOT / 'tools'), str(ROOT)]
import numpy as np

import animsheet
import mmd
import motioncyclelayer
import motionstorage
import preview as P

SID = 243
MIRROR = ((0, 1, 2), (1, 3, 2))     # the corner orders of an unmirrored triangle (and their rotations)
# chain of the left (+x) copy -> its bones; the other side keeps the bone numbers retarget.py names
OTHER = {5: 2, 6: 3, 7: 4, 13: 9, 14: 10, 15: 11}
EMPTY = (8, 12)                     # the hips have no mesh left
REMAP = {33: 5, 36: 35, 47: 49, 52: 50, 50: 52}   # 36 is the movement the game plays: the agreed battle move
GROUNDED = (14, 35, 36)
BATTLE_IDLE = 33
TIGHT = {35: 3, 36: 3}   # the fast battle move loses its arm swing at the common tolerance
MIN_TECH = 20
TOL = int(__import__('os').environ.get('TOL', '7'))


class UV(tuple):
    """A UV pair that remembers which corner of its primitive it is."""


def tag_corners():
    posed = P.posed

    def tagged(model, skeleton, slot=0, tick=1, scale=1.0):
        tris, faces = posed(model, skeleton, slot, tick, scale)
        out, seen = [], {}
        for b, pts, uv, d in tris:
            k = seen[id(d)] = seen.get(id(d), -1) + 1
            corners = MIRROR[k]
            new = []
            for c, pair in zip(corners, uv):
                u = UV(pair)
                u.corner = c
                new.append(u)
            out.append((b, pts, new, d))
        return out, faces
    P.posed = tagged


def mirrored(uv):
    c = tuple(u.corner for u in uv)
    return not any(c == m[i:] + m[:i] for m in MIRROR for i in range(3))


def load_preview():
    """The functions and the rest geometry of retarget.py, without its video."""
    tag_corners()
    src = (HERE / 'retarget.py').read_text()
    src = src[:src.index('import json\nW = 300')].replace('if high < -295:', 'if False:')
    ns = {'__file__': str(HERE / 'retarget.py')}
    sys.argv = [sys.argv[0], '/dev/null']
    exec(compile(src, 'retarget.py', 'exec'), ns)
    return ns


def bake(out_path):
    ns = load_preview()
    rest, mm, sm, fit = ns['rest'], ns['mm'], ns['sm'], ns['fit']
    old, skeleton = sm[0], sm[1]
    old.type = SID
    mmd.exe().add_type(SID, skeleton)
    nb = len(skeleton)

    # which rigid part each triangle belongs to: its bone, and the side it is on for the limbs
    limb = {b for chain in ((5, 6, 7), (13, 14, 15)) for b in chain}
    parts = [(b, (1 if mirrored(uv) else -1) if b in limb else 0) for b, p, uv, d in rest]
    # retarget.py tells the sides apart by position: it must agree with what was mirrored
    for (b, p, uv, d), (_, s) in zip(rest, parts):
        if b in limb and ns['key'](b, p)[1] != s:
            raise SystemExit(f'a triangle of bone {b} crosses the middle')

    def bone_of(part):
        b, s = part
        return OTHER[b] if s > 0 else b
    members = {}
    for i, part in enumerate(parts):
        members.setdefault(bone_of(part), []).append(i)
    rest_pts = {b: np.concatenate([np.array(rest[i][1], float) for i in ids]) for b, ids in members.items()}

    # joints: where each part turns (its bone's origin; the bones are bound without rotation)
    joint = {1: rest_pts[1].mean(0)}
    for chain in ((2, 3, 4), (5, 6, 7), (9, 10, 11), (13, 14, 15), (16, 17), (18, 19)):
        mid = [rest_pts[b].mean(0) for b in chain]
        if chain[0] >= 16:
            pts = rest_pts[chain[0]]
            joint[chain[0]] = pts[np.argsort(pts[:, 1])[:4]].mean(0)
        else:
            joint[chain[0]] = mid[0]
        for i in range(1, len(chain)):
            joint[chain[i]] = (mid[i - 1] + mid[i]) / 2
    joint[8], joint[12] = joint[9], joint[13]

    # the old idle, to carry normals and the body's attached points over to the new rest shape
    idle = mmd.AnimPlayer(old.anims.anims[old.anims.table[0]], nb, 0)
    idle.tick(stop_at_infinite_loop=True)
    pose = [list(v) for v in idle.pose]
    pose[0] = [4096] * 3 + [0] * 6
    old_world = mmd.bone_matrices(old, pose)
    before = P.posed(old, skeleton, 0, 1, sm[2])[0]
    old_corner = {}
    for b, p, uv, d in before:
        for q, u in zip(p, uv):
            old_corner[b, repr(d), u.corner] = np.array(q, float)

    def similarity(a, b):
        ca, cb = a.mean(0), b.mean(0)
        U, S, Vt = np.linalg.svd((a - ca).T @ (b - cb))
        return Vt.T @ U.T, S.sum() / ((a - ca) ** 2).sum(), ca, cb

    tmd = old.tmd
    old_norms = {skeleton[b][0]: np.array([n[:3] for n in tmd.obj_norms(skeleton[b][0])], float) for b in range(1, nb)}
    verts, norms, objects = [], [], {}
    body_map = None
    for b in range(1, nb):
        obj = tmd.objects[skeleton[b][0]]
        vlist, nlist, prims = {}, {}, []

        def index(table, value):
            return table.setdefault(value, len(table))
        if b in EMPTY:
            d = tmd.objects[skeleton[1][0]].prims[0].decode()
            d['verts'] = [index(vlist, (0, 0, 0))] * len(d['verts'])
            d['norms'] = [index(nlist, (0, -4096, 0))] * len(d['norms'])
            prims.append(mmd.Prim.encode(d))
        else:
            ids = members[b]
            faces = {}
            for i in ids:
                source, p, uv, d = rest[i]
                face = faces.setdefault((source, repr(d)), (d, {}, mirrored(uv)))
                for q, u in zip(p, uv):
                    face[1][u.corner] = np.array(q, float)
            src = np.array([old_corner[(*k, c)] for k, (d, pts, _) in faces.items() for c in sorted(pts)])
            dst = np.array([pts[c] for d, pts, _ in faces.values() for c in sorted(pts)])
            Q, scale, ca, cb = similarity(src, dst)
            if b == 1:
                body_map = (Q, scale, ca, cb)
            for (source, _), (d, pts, flip) in faces.items():
                d = {k: list(v) if isinstance(v, list) else v for k, v in d.items()}
                R_old = np.array(old_world[source], float)[:3, :3]
                n = len(d['verts'])
                local = [tuple(int(v) for v in np.round(pts[c] - joint[b])) for c in range(n)]
                normals = []
                for k in d['norms']:
                    v = Q @ R_old @ old_norms[skeleton[source][0]][k]
                    normals.append(tuple(int(x) for x in np.round(v / (np.linalg.norm(v) or 1) * 4096)))
                if flip:        # a mirrored face winds the other way: swap corners 1 and 2
                    order = [0, 2, 1, 3][:n]
                    local = [local[i] for i in order]
                    d['uv'] = [d['uv'][i] for i in order]
                    if len(normals) == n:
                        normals = [normals[i] for i in order]
                    if d['colors'] and len(d['colors']) == n:
                        d['colors'] = [d['colors'][i] for i in order]
                d['verts'] = [index(vlist, v) for v in local]
                d['norms'] = [index(nlist, v) for v in normals]
                prims.append(mmd.Prim.encode(d))
        new = mmd.TMDObject()
        new.prims, new.scale = prims, obj.scale
        new.vert_start, new.nvert = len(verts), len(vlist)
        new.norm_start, new.nnorm = len(norms), len(nlist)
        verts += [(*v, 0) for v in vlist]
        norms += [(*v, 0) for v in nlist]
        objects[skeleton[b][0]] = new
    originals = {s: animsheet.slot_frames(old, nb, s) for s, i in enumerate(old.anims.table) if i is not None}
    mamemon_loops = {s: animsheet.slot_frames(mm[0], len(mm[1]), s)[1] for s in originals}

    def world_of(out):
        W = {0: (np.eye(3), np.zeros(3))}
        pts = [np.array(p, float) for p, _, _ in out]
        for b, ids in members.items():
            R, a, c = fit(rest_pts[b], np.concatenate([pts[i] for i in ids]))
            W[b] = (R, R @ (joint[b] - a) + c)
        R, t = W[1]
        for b in EMPTY:
            W[b] = (R, t + R @ (joint[b] - joint[1]))
        return W

    def locals_of(W, root, history):
        frame = [[4096] * 3 + [0, 0, 0] + [int(v) for v in root]]
        for b in range(1, nb):
            R, t = W[b]
            Rp, tp = W[skeleton[b][1]]
            e = mmd.matrix_euler((Rp.T @ R).tolist(), history.get(b))
            history[b] = e
            frame.append([4096] * 3 + [int(round(v)) for v in e] + [int(round(v)) for v in Rp.T @ (t - tp)])
        return frame

    anims, table, done = [], [None] * len(old.anims.table), {}
    for slot in originals:
        src = REMAP.get(slot, slot)
        frames, loop, events = originals[src]
        n = len(frames)
        want = max(n, MIN_TECH) if slot >= 46 else n
        mlen = ns['length'](mm, src)
        idle = slot == BATTLE_IDLE
        if idle:
            # agreed: the battle idle is the happy clip looped, so one whole donor cycle (its last pose is its first)
            events, loop, want = originals[slot][2], 0, mlen
        signature = (idle, old.anims.table[src], src in GROUNDED, mm[0].anims.table[src], want)
        if signature in done:
            table[slot] = done[signature]
            continue
        if idle:
            n, frames = want, originals[slot][0][:1] * want
        looping = idle or loop is not None and mamemon_loops[src] is not None and n > 1 and mlen > 1
        cycles = max(1, round((n - 1) / (mlen - 1))) if looping else 0
        history, samples = {}, []
        for k in range(want):
            at = min(k, n - 1)
            if looping:
                tick = (at * cycles * (mlen - 1) // (n - 1)) % (mlen - 1) + 1
                sway = at * max(1, round((n - 1) / 21)) * 21 / (n - 1)
            else:
                tick, sway = k + 1, k + 1
            out = ns['frame'](src, tick)
            out = ns['grounded'](out, src, tick) if src in GROUNDED else ns['recentred'](out, sway)
            samples.append(locals_of(world_of(out), frames[at][0][6:9], history))
        if loop is not None:
            samples[-1][1:] = samples[0][1:] if looping else samples[-1][1:]
        clip = mmd.encode_anim(samples, nb, loop, [e for e in events if e[1] in ('sound', 'tex') and e[0] < want],
                               tol=TIGHT.get(slot, TOL), repeats=False)
        table[slot] = done[signature] = len(anims)
        anims.append(clip)
        print(slot, 'from', src, 'ticks', want, 'mamemon', mlen, 'loop', loop, flush=True)

    tmd.objects = [objects[i] for i in range(len(objects))]
    tmd.verts, tmd.norms = verts, norms
    for a in anims:
        a.tail = b''
    old.anims.anims, old.anims.table = motioncyclelayer.share_identical_streams(anims, table)
    data = old.build()
    mmd.MMD.parse(data, nb)
    Path(out_path).write_bytes(data)

    # the record's numbers for the new shape (the size row no longer scales them)
    record = json.loads(next((ROOT / 'build/council/species').glob(f'{SID}-*.json')).read_text())
    Q, scale, ca, cb = body_map
    R_old = np.array(old_world[1], float)[:3, :3]
    t_old = np.array(old_world[1], float)[:3, 3]

    def move(offset):
        world = sm[2] * (R_old @ np.array(offset, float) + t_old)
        return [int(v) for v in np.round(scale * Q @ (world - ca) + cb - joint[1])]
    check = mmd.MMD.parse(data, nb)
    tris = P.posed(check, skeleton, 0, 1, sm[2])[0]
    pts = np.array([q for _, p, _, _ in tris for q in p])
    print(json.dumps({'height': round(float(-pts[:, 1].min())),
                      'radius': round(float(np.hypot(pts[:, 0], pts[:, 2]).max())),
                      'effect_origins': [e[:5] + move(e[5:]) for e in record['effect_origins']],
                      'condition_bubble': move(record['condition_bubble'][:3]) + record['condition_bubble'][3:],
                      'bytes': len(data)}))
    print(json.dumps(motionstorage.audit(data, nb)))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    bake(sys.argv[1])
