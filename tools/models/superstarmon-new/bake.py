#!/usr/bin/env python3
"""Bake the agreed new SuperStarmon into a model: new idle shape, the clips it already had carried onto it.

Offline authoring tool: the build only replays the stored model delta. Input is the SuperStarmon it replaces at its
in-game size (`imported-species-models/244-size.MMD` of a build before this change), so the field cycles keep the
timing the size pass gave them; the result is in final game units (size row factor 1.0). Run from the checkout:

  .venv/bin/python tools/models/superstarmon-new/bake.py 244.MMD OUT.MMD

The new shape: the other Starmon's guard arms, no hip pieces, shins at their own size leaning into the body, the right
leg mirrored onto the left, the upper body facing straight ahead, body and fists bigger, 0.98 of the tamer.
"""
import json
import math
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

SID = 244
SOURCE_SKELETON = ROOT / 'content/species/244-superstarmon.json'
TAMER = 334.0
OLD_FACTOR = 0.556              # the size row of the model replaced: its record numbers are before this factor
OLD_RADIUS = 161                # and its in-game radius
# the arms' idle rotations, as on the Starmon of before
ARMS = {2: (694, -274, 107), 3: (-1069, 0, -463), 4: (-2048, -911, -1571),
        5: (0, 0, 352), 6: (-631, 0, 216), 7: (0, 773, -557)}
DISK = (2.0, -195.0, -10.0)      # where the shins enter the body: x centre, lower edge, z
HIPS = {8: 9, 12: 13}            # no mesh; each stays as the joint at the top of its shin
LEGS = {8, 9, 10, 11, 12, 13, 14, 15}
MIRRORED = {9: 13, 10: 14, 11: 15}          # left leg: mesh of the right one, mirrored
ARM_BONES = {2, 3, 4, 5, 6, 7}               # their motion is taken from each clip's own first frame
M = np.diag((-1.0, 1.0, 1.0))
CORNERS = ((0, 1, 2), (1, 3, 2))


class Shape:
    """Every bone's idle transform (rotation, origin, size of its mesh), edited like the agreed pictures."""

    def __init__(self, model, skeleton, local, rot, pos):
        self.model, self.skeleton, self.local = model, skeleton, local
        self.R, self.t = rot, pos
        self.k = {b: 1.0 for b in local}

    def verts(self, b):
        return (self.k[b] * self.local[b]) @ self.R[b].T + self.t[b]

    def corners(self, b):
        """The triangle corners, repeated as the faces use them."""
        v, out = self.verts(b), []
        for prim in self.model.tmd.objects[self.skeleton[b][0]].prims:
            ids = prim.decode()['verts']
            out += [v[ids[i]] for c in CORNERS[:2 if len(ids) == 4 else 1] for i in c]
        return np.array(out)

    def box(self, b):
        p = self.corners(b)
        return p.min(0), p.max(0)

    def mid(self, b):
        lo, hi = self.box(b)
        return (lo + hi) / 2

    def meshed(self):
        return [b for b in self.local if b not in HIPS]

    def lowest(self):
        return max(self.verts(b)[:, 1].max() for b in self.meshed())

    def ground(self):
        g = self.lowest()
        for b in self.t:
            self.t[b] = self.t[b] - (0, g, 0)


def design(s):
    """The edits, in the order they were agreed."""
    for shin, ankle in ((9, 10), (13, 14)):
        (lo, hi), a, c = s.box(shin), s.mid(ankle), s.mid(shin)
        s.t[shin] = s.t[shin] + (a[0] - c[0], s.box(ankle)[0][1] + 10 - hi[1], a[2] - c[2])
    tops = []
    for shin, ankle, boot, side in ((9, 10, 11, 1), (13, 14, 15, -1)):
        p = s.corners(shin)
        c = p.mean(0)
        axis = np.linalg.svd(p - c, full_matrices=False)[2][0]
        if axis[1] > 0:
            axis = -axis
        q = (p - c) @ axis
        length, low = float(np.ptp(q)), c + axis * q.min()
        a = s.mid(ankle)
        end = np.array((a[0], s.box(ankle)[0][1] + 24, a[2]))          # lower end, in the cuff
        lean = np.array((DISK[0] + side * 22 - end[0], DISK[2] - end[2]))
        n = float(np.linalg.norm(lean))
        use = min(n, 0.5 * length)                                     # at most 30 degrees
        extra, lean = lean * (1 - use / n), lean * (use / n)
        d = np.array((lean[0], -(length ** 2 - use ** 2) ** 0.5, lean[1]))
        d /= np.linalg.norm(d)
        v = np.cross(axis, d)
        K = np.array(((0, -v[2], v[1]), (v[2], 0, -v[0]), (-v[1], v[0], 0)))
        R = np.eye(3) + K + K @ K / (1 + float(axis @ d))
        move = np.array((extra[0], 0, extra[1]))                       # a leg too far out moves in
        s.R[shin], s.t[shin] = R @ s.R[shin], R @ (s.t[shin] - low) + end + move
        s.t[ankle], s.t[boot] = s.t[ankle] + move, s.t[boot] + move
        tops.append(float(end[1] + d[1] * length))
    down = max(tops) + 6 - DISK[1]
    for b in s.t:
        if b not in LEGS:
            s.t[b] = s.t[b] + (0, down, 0)
    s.ground()
    cx = s.mid(1)[0]
    for left, right in MIRRORED.items():
        s.R[left], s.k[left] = M @ s.R[right] @ M, s.k[right]
        s.t[left] = M @ s.t[right] + (2 * cx, 0, 0)
        s.local[left] = s.local[right] @ M
    s.ground()
    # the upper body faces straight ahead
    p = np.unique(s.corners(1).round(1), axis=0)
    wide = np.linalg.svd(p - p.mean(0), full_matrices=False)[2][0]
    if wide[0] < 0:
        wide = -wide
    yaw = math.atan2(wide[2], wide[0])
    co, si = math.cos(yaw), math.sin(yaw)
    Y = np.array(((co, 0, si), (0, 1, 0), (-si, 0, co)))
    centre = s.mid(1) * (1, 0, 1)
    for b in s.t:
        if b not in LEGS:
            s.R[b], s.t[b] = Y @ s.R[b], centre + Y @ (s.t[b] - centre)
    s.ground()
    # body and fists a tenth bigger; arms and ribbons keep their size and follow the body
    pivot = np.array((s.mid(1)[0], min(s.box(9)[0][1], s.box(13)[0][1]) + 6, s.mid(1)[2]))
    root = {**dict.fromkeys((2, 3, 4, 20, 21, 22), 2), **dict.fromkeys((5, 6, 7, 23, 24, 25), 5),
            16: 16, 17: 16, 18: 18, 19: 18}
    follow = {r: 0.1 * (s.mid(r) - pivot) for r in set(root.values())}
    fist = {b: s.mid(b) for b in (4, 7)}
    for b in s.t:
        if b in LEGS or b == 0:
            continue
        if b in (1, 26):
            s.t[b], s.k[b] = pivot + 1.1 * (s.t[b] - pivot), s.k[b] * 1.1
            continue
        if b in fist:
            s.t[b], s.k[b] = fist[b] + 1.1 * (s.t[b] - fist[b]), s.k[b] * 1.1
        s.t[b] = s.t[b] + follow[root[b]]
    s.ground()
    for b in s.t:
        s.t[b], s.k[b] = 1.1 * s.t[b], 1.1 * s.k[b]
    s.ground()
    for hip, shin in HIPS.items():
        v = s.verts(shin)
        s.t[hip] = v[np.argsort(v[:, 1])[:6]].mean(0)


def bake(source, out_path):
    record = json.loads(SOURCE_SKELETON.read_text())
    skeleton = record['model']['skeleton']
    nb = len(skeleton)
    parent = [p for _, p in skeleton]
    mmd.exe().skeleton[SID] = skeleton
    mmd.exe().bone_count[SID] = nb
    old = mmd.MMD.parse(Path(source).read_bytes(), nb)
    old.type = SID
    tmd = old.tmd
    local = {b: np.array([v[:3] for v in tmd.obj_verts(skeleton[b][0])], float) for b in range(1, nb)}

    idle = mmd.AnimPlayer(old.anims.anims[old.anims.table[0]], nb, 0)
    idle.tick(stop_at_infinite_loop=True)
    ref = [list(v) for v in idle.pose]
    ref[0] = [4096] * 3 + [0] * 6

    def world(pose):
        W = mmd.bone_matrices(old, pose)
        return {b: np.array(W[b], float)[:3, :3] for b in range(nb)}, {b: np.array(W[b], float)[:3, 3]
                                                                       for b in range(nb)}
    R0, t0 = world(ref)
    ys = np.concatenate([(local[b] @ R0[b].T + t0[b])[:, 1] for b in local])
    height = float(ys.max() - ys.min())
    K = 1.05 * TAMER / height
    overall = K * 1.1
    armed = [list(v) for v in ref]
    for b, r in ARMS.items():
        armed[b][3:6] = r
    R, t = world(armed)
    shape = Shape(old, skeleton, dict(local), {b: R[b] for b in range(1, nb)}, {b: K * t[b] for b in range(1, nb)})
    for b, extra in ((1, 1.05), (4, 0.9 / 1.05), (7, 0.9 / 1.05), (11, 0.81 / 1.05), (15, 0.81 / 1.05)):
        shape.k[b] = extra
    shape.k = {b: K * v for b, v in shape.k.items()}
    design(shape)

    R1 = {0: np.eye(3), **shape.R}
    t1 = {0: np.zeros(3), **shape.t}
    L1 = {b: R1[parent[b]].T @ R1[b] for b in range(1, nb)}
    l1 = {b: R1[parent[b]].T @ (t1[b] - t1[parent[b]]) for b in range(1, nb)}

    # the new mesh
    verts, norms, objects = [], [], {}
    for b in range(1, nb):
        obj = tmd.objects[skeleton[b][0]]
        src = MIRRORED.get(b, b)
        flip = b in MIRRORED
        source_obj = tmd.objects[skeleton[src][0]]
        pts = shape.k[b] * shape.local[b]
        vlist, nlist, prims = {}, {}, []

        def index(table, value):
            return table.setdefault(value, len(table))
        normals = np.array([n[:3] for n in tmd.obj_norms(skeleton[src][0])], float)
        if b in HIPS:
            d = tmd.objects[skeleton[1][0]].prims[0].decode()
            d['verts'] = [index(vlist, (0, 0, 0))] * len(d['verts'])
            d['norms'] = [index(nlist, (0, -4096, 0))] * len(d['norms'])
            prims.append(mmd.Prim.encode(d))
        else:
            for prim in source_obj.prims:
                d = prim.decode()
                n = len(d['verts'])
                vs = [tuple(int(v) for v in np.round(pts[i])) for i in d['verts']]
                ns = [tuple(int(v) for v in np.round(normals[i] @ M if flip else normals[i])) for i in d['norms']]
                if flip:                    # a mirrored face winds the other way: swap corners 1 and 2
                    order = [0, 2, 1, 3][:n]
                    vs = [vs[i] for i in order]
                    d['uv'] = [d['uv'][i] for i in order]
                    if len(ns) == n:
                        ns = [ns[i] for i in order]
                    if d['colors'] and len(d['colors']) == n:
                        d['colors'] = [d['colors'][i] for i in order]
                d['verts'] = [index(vlist, v) for v in vs]
                d['norms'] = [index(nlist, v) for v in ns]
                prims.append(mmd.Prim.encode(d))
        new = mmd.TMDObject()
        new.prims, new.scale = prims, obj.scale
        new.vert_start, new.nvert = len(verts), len(vlist)
        new.norm_start, new.nnorm = len(norms), len(nlist)
        verts += [(*v, 0) for v in vlist]
        norms += [(*v, 0) for v in nlist]
        objects[skeleton[b][0]] = new

    def lowest_new(frame):
        W = {0: (mmd_rot(frame[0]), np.array(frame[0][6:9], float))}
        for b in range(1, nb):
            Rp, tp = W[parent[b]]
            W[b] = (Rp @ mmd_rot(frame[b]), Rp @ np.array(frame[b][6:9], float) + tp)
        return max(((shape.k[b] * shape.local[b]) @ W[b][0].T + W[b][1])[:, 1].max() for b in shape.meshed())

    def mmd_rot(v):
        return np.array(mmd.rot_matrix(*v[3:6]), float)[:3, :3]

    def retarget(frame, first, history):
        out = [list(frame[0][:6]) + [int(round(overall * v)) for v in frame[0][6:9]]]
        for b in range(1, nb):
            base = first[b] if b in ARM_BONES else ref[b]
            Rp0, Rp1 = R0[parent[b]], R1[parent[b]]
            turn = Rp0 @ (mmd_rot(frame[b]) @ mmd_rot(base).T) @ Rp0.T
            Rl = Rp1.T @ turn @ Rp1 @ L1[b]
            e = mmd.matrix_euler(Rl.tolist(), history.get(b))
            history[b] = e
            slide = Rp0 @ (np.array(frame[b][6:9], float) - np.array(ref[b][6:9], float)) * overall
            tl = l1[b] + Rp1.T @ slide
            out.append(list(frame[b][:3]) + [int(round(v)) for v in e] + [int(round(v)) for v in tl])
        # keep the clip's own height over the floor (jumps stay jumps)
        full = [list(v) for v in frame]
        W = mmd.bone_matrices(old, full)
        was = max((local[b] @ np.array(W[b], float)[:3, :3].T + np.array(W[b], float)[:3, 3])[:, 1].max()
                  for b in local)
        out[0][7] += int(round(overall * was - lowest_new(out)))
        return out

    anims, table, done = [], [None] * len(old.anims.table), {}
    for slot, clip_id in enumerate(old.anims.table):
        if clip_id is None:
            continue
        if clip_id not in done:
            frames, loop, events = animsheet.slot_frames(old, nb, slot)
            history = {}
            samples = [retarget(f, frames[0], history) for f in frames]
            clip = mmd.encode_anim(samples, nb, loop, [e for e in events if e[1] in ('sound', 'tex')],
                                   tol=7, repeats=False)
            done[clip_id] = len(anims)
            anims.append(clip)
        table[slot] = done[clip_id]

    tmd.objects = [objects[i] for i in range(len(objects))]
    tmd.verts, tmd.norms = verts, norms
    for a in anims:
        a.tail = b''
    old.anims.anims, old.anims.table = motioncyclelayer.share_identical_streams(anims, table)
    data = old.build()
    mmd.MMD.parse(data, nb)
    Path(out_path).write_bytes(data)

    # the record's numbers for the new shape: points ride their bone and grow with it
    def point(v, bone):
        return [int(round(shape.k[bone] * OLD_FACTOR * x)) for x in (-v[0] if bone in MIRRORED else v[0], v[1], v[2])]
    all_pts = np.concatenate([shape.verts(b) for b in shape.meshed()])
    was_pts = np.concatenate([local[b] @ R0[b].T + t0[b] for b in local])

    def reach(p):
        return float(np.hypot(p[:, 0], p[:, 2]).max())
    print(json.dumps({'height': round(float(-all_pts[:, 1].min())),
                      'radius': round(OLD_RADIUS * reach(all_pts) / reach(was_pts)),
                      'tamer': round(float(-all_pts[:, 1].min()) / TAMER, 3),
                      'effect_origins': [e[:5] + point(e[5:], e[4]) for e in record['effect_origins']],
                      'condition_bubble': point(record['condition_bubble'][:3], record['condition_bubble'][3])
                      + record['condition_bubble'][3:],
                      'bytes': len(data)}))
    print(json.dumps(motionstorage.audit(data, nb)))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    bake(sys.argv[1], sys.argv[2])
