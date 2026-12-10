#!/usr/bin/env python3
"""Write the agreed animations (animations.json) into the DW2 Apemon model.

Offline authoring tool: the build only replays the stored model delta. Inputs are the automatic conversion of Digimon
World 2's M207HANU and the Apemon it replaces (the Card Battle one, taken from a finished build). The staff, part of
the body mesh in the DW2 model, becomes a part of its own (bone 16) so that the sword techniques can swing it.

  python3 tools/models/apemon-dw2/bake.py BASE.MMD OLD_BUILD_DIR OUT.MMD
"""
import copy
import itertools
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'tools/models'), str(ROOT / 'tools'), str(ROOT)]
import numpy as np

import animsheet
import mmd
import motioncyclelayer
import motionstorage
import preview as P

SID = 227
FACTOR = 0.83               # the in-game size row (sizes.json): root motion is authored before it
SKELETON = [[-1, -1], [0, 0], [1, 1], [2, 1], [3, 3], [4, 4], [5, 1], [6, 6], [7, 7], [8, 1], [9, 9], [10, 10],
            [11, 11], [12, 9], [13, 13], [14, 14], [15, 1]]
NB, NEW_NB, STAFF_VERTS = 16, 17, 24
CHILD = {3: 4, 4: 5, 6: 7, 7: 8, 10: 11, 11: 12, 13: 14, 14: 15}
FROM_DW2 = {42: (54, 1), 46: (51, 1), 47: (50, 1), 48: (54, 1), 49: (54, 1), 50: (51, 1.25), 51: (55, 1),
            52: (51, 1.25), 60: (54, 1)}
FROM_OLD = {33: (33, 'body', None), 40: (40, 'legs', None), 43: (43, 'none', None), 53: (55, 'body', None),
            54: (60, 'body', 47)}      # slot: (old slot, alignment, ticks)
SWORD = (57, 58, 59, 61)
VICTORY_STEP, SWORD_SPEED = 3.6, 2.25
MIN_TECH = 20               # a technique's effect starts at clip frame 17: no shorter clip
# The size row retimes the field cycles (resize.resize_with_pace): 25 authored frames play as the old run's 21
RUN_FRAMES = 25


def rot_of(M):
    u, _, vt = np.linalg.svd(M[:3, :3])
    return u @ vt


def align(a, b):
    v, c = np.cross(a, b), float(a @ b)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def exp(v):
    th = np.linalg.norm(v)
    if th < 1e-9:
        return np.eye(3)
    k = v / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def slerp(A, B, u):
    D = A.T @ B
    th = math.acos(max(-1, min(1, (np.trace(D) - 1) / 2)))
    if th < 1e-6:
        return B if u > .5 else A
    axis = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    if np.linalg.norm(axis) < 1e-6:          # half turn
        w, v = np.linalg.eigh((D + D.T) / 2)
        axis = v[:, np.argmax(w)]
    return A @ exp(axis / np.linalg.norm(axis) * th * u)


def split_staff(m):
    """The first STAFF_VERTS vertices of the body object and their faces become a last object (shared pools)."""
    body = m.tmd.objects[SKELETON[1][0]]
    staff = copy.copy(body)
    keep, moved = [], []
    for p in body.prims:
        d = p.decode()
        low = [i < STAFF_VERTS for i in d['verts']]
        if all(low):
            moved.append(p)
        elif any(low):
            raise SystemExit('a face joins the staff to the body')
        else:
            d['verts'] = [i - STAFF_VERTS for i in d['verts']]
            keep.append(mmd.Prim.encode(d))
    if not moved:
        raise SystemExit('no staff faces')
    staff.prims, staff.nvert = moved, STAFF_VERTS
    body.prims = keep
    body.vert_start += STAFF_VERTS
    body.nvert -= STAFF_VERTS
    m.tmd.objects.append(staff)
    for a in m.anims.anims:
        a.pose.append(([4096] * 3 if a.has_scale else []) + [0] * 6)


class Rig:
    """Retargets the old Apemon's poses onto the DW2 skeleton."""

    def __init__(self, base, old, old_sk):
        self.m, self.om, self.osk = base, old, old_sk
        self.sk = SKELETON[:NB]
        self.ci = self.world(old, old_sk, self.pose(old, old_sk, 0))
        self.pi = self.pose(base, self.sk, 0)
        self.di = self.world(base, self.sk, self.pi)
        seg = lambda b: align(self.seg(base, self.sk, self.di, b), self.seg(old, old_sk, self.ci, b))
        pick = {'arms': range(3, 9), 'legs': range(10, 16), 'body': [b for b in range(3, 16) if b != 9], 'none': ()}
        self.align = {k: {b: seg(b) if b in v else np.eye(3) for b in range(1, NB)} for k, v in pick.items()}
        cs = np.array([v[:3] for v in old.tmd.obj_verts(old_sk[16][0])], float)
        ds = np.array([v[:3] for v in base.tmd.obj_verts(self.sk[1][0])], float)[:STAFF_VERTS]
        axes = lambda x: np.linalg.svd(x - x.mean(0))[2].T
        best = None
        for sign in itertools.product((1, -1), repeat=3):
            fit = axes(cs) @ np.diag(sign) @ axes(ds).T
            if np.linalg.det(fit) < 0:
                continue
            x = (ds - ds.mean(0)) @ fit.T + cs.mean(0)
            dist = np.linalg.norm(x[:, None] - cs[None], axis=2)
            err = dist.min(1).mean() + dist.min(0).mean()
            if best is None or err < best[0]:
                best = (err, fit)
        self.fit, self.staff_mid, self.old_mid = best[1], ds.mean(0), cs.mean(0)

    @staticmethod
    def world(mm, sk, pose):
        W = [None] * len(sk)

        def get(b):
            if W[b] is None:
                v = pose[b]
                R = np.array(mmd.rot_matrix(*v[3:6]), float)
                if abs(R).max() > 2:
                    R /= 4096
                L = np.eye(4)
                L[:3, :3] = R * np.array(v[:3]) / 4096
                L[:3, 3] = v[6:9]
                W[b] = get(sk[b][1]) @ L if sk[b][1] >= 0 else L
            return W[b]
        return [get(b) for b in range(len(sk))]

    @staticmethod
    def rest(pose):
        p = [list(v) for v in pose]
        p[0] = [4096] * 3 + [0] * 6
        return p

    def pose(self, mm, sk, slot, k=0):
        return self.rest(mmd.simulate(mm.anims.anims[mm.anims.table[slot]], len(sk))[0][k])

    @staticmethod
    def verts(mm, sk, b, M):
        return np.array([v[:3] for v in mm.tmd.obj_verts(sk[b][0])], float) @ M[:3, :3].T + M[:3, 3]

    def seg(self, mm, sk, W, b):
        end = W[CHILD[b]][:3, 3] if b in CHILD else self.verts(mm, sk, b, W[b]).mean(0)
        v = end - W[b][:3, 3]
        return v / (np.linalg.norm(v) or 1)

    def low(self, mm, sk, W):
        return max(self.verts(mm, sk, b, W[b])[:, 1].max() for b in range(len(sk)) if sk[b][0] >= 0)

    def adapted(self, cw, alignment):
        A, di, ci, sk, pi = self.align[alignment], self.di, self.ci, self.sk, self.pi
        R = {b: rot_of(cw[b]) @ rot_of(ci[b]).T @ A[b] @ rot_of(di[b]) for b in range(1, NB)}
        W = [None] * NB
        W[0] = np.eye(4)

        def get(b):
            if W[b] is None:
                M = np.eye(4)
                M[:3, :3] = R[b]
                par = sk[b][1]
                if par > 0:
                    up = get(par)
                    M[:3, 3] = up[:3, 3] + up[:3, :3] @ np.array(pi[b][6:9], float)
                else:
                    M[:3, 3] = di[9][:3, 3] + (cw[9][:3, 3] - ci[9][:3, 3]) - R[1] @ np.array(pi[9][6:9], float)
                W[b] = M
            return W[b]
        for b in range(1, NB):
            get(b)
        dy = self.low(self.om, self.osk, cw) - self.low(self.m, sk, W)
        for b in range(1, NB):
            W[b][1, 3] += dy
        return W

    def held(self, cw, W, u):
        """World (rotation, translation) of the staff: u = 0 on the back, 1 where the old model holds its sword."""
        old = rot_of(cw[16])
        hand = self.verts(self.m, self.sk, 5, W[5]).mean(0) - self.verts(self.om, self.osk, 5, cw[5]).mean(0)
        R = old @ self.fit
        mid = old @ self.old_mid + cw[16][:3, 3] + hand
        body_R, body_t = W[1][:3, :3], W[1][:3, 3]
        u = max(0, min(1, u))
        u = u * u * (3 - 2 * u)
        R_u = slerp(body_R, R, u)
        mid_u = (1 - u) * (body_R @ self.staff_mid + body_t) + u * mid
        return R_u, mid_u - R_u @ self.staff_mid

    def locals(self, W, staff, root, history):
        """17-bone pose (9 values a bone) from DW2 world matrices; staff None = resting on the back."""
        out = [[4096] * 3 + [0, 0, 0] + [round(v / FACTOR) for v in root]]

        def angles(b, R):
            e = mmd.matrix_euler(R.tolist(), history.get(b))
            history[b] = e
            return [round(v) for v in e]
        for b in range(1, NB):
            par = self.sk[b][1]
            R = W[par][:3, :3].T @ W[b][:3, :3] if par > 0 else W[b][:3, :3]
            t = self.pi[b][6:9] if par > 0 else [round(v) for v in W[b][:3, 3]]
            out.append(list(self.pi[b][:3]) + angles(b, R) + list(t))
        if staff is None:
            R, t = np.eye(3), np.zeros(3)
        else:
            R = W[1][:3, :3].T @ staff[0]
            t = W[1][:3, :3].T @ (staff[1] - W[1][:3, 3])
        out.append([4096] * 3 + angles(16, R) + [round(v) for v in t])
        return out


def knuckle_poses(rig, count, pitch=0.5, reach=115, head=1.5, head_off=(0, -30, -25)):
    """The gorilla run: the old run's legs, body leaning forward, hands planted ahead of the opposite foot."""
    m, sk, pi = rig.m, rig.sk, rig.pi
    arms, feet = {'L': (3, 4, 5), 'R': (6, 7, 8)}, {'L': 15, 'R': 12}
    off = [np.array(pi[b][6:9], float) for b in range(NB)]
    idle = rig.adapted(rig.world(rig.om, rig.osk, rig.pose(rig.om, rig.osk, 0)), 'arms')
    patch = {}
    for k, (_, _, c) in arms.items():
        V = np.array([v[:3] for v in m.tmd.obj_verts(sk[c][0])], float)
        Wv = V @ idle[c][:3, :3].T + idle[c][:3, 3]
        patch[k] = (V[Wv[:, 1] > Wv[:, 1].max() - 22].mean(0), V.mean(0))
    tilt = lambda a: np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])

    def solve(R, T, k, target):
        a, b, c = arms[k]
        point, centre = patch[k]

        def pose(x):
            Ra = exp(x[:3])
            Re = exp(x[3:]) @ Ra
            R3, p3 = Ra @ R[a], T[a]
            R4, p4 = Re @ R[b], p3 + R3 @ off[b]
            R5, p5 = Re @ R[c], p4 + R4 @ off[c]
            return R3, p3, R4, p4, R5, p5

        def res(x):
            *_, R5, p5 = pose(x)
            tip = R5 @ point + p5
            down = tip - (R5 @ centre + p5)
            down = down / np.linalg.norm(down)
            return np.concatenate([tip - target, (down - np.array([0, 1., 0])) * 60, x * 8])
        x, lam = np.zeros(6), 1.0
        for _ in range(40):
            r = res(x)
            J = np.zeros((len(r), 6))
            for j in range(6):
                dx = np.zeros(6)
                dx[j] = 1e-3
                J[:, j] = (res(x + dx) - r) / 1e-3
            step = np.linalg.solve(J.T @ J + lam * np.eye(6), -J.T @ r)
            if np.linalg.norm(res(x + step)) < np.linalg.norm(r):
                x, lam = x + step, lam * 0.6
            else:
                lam *= 3
        R3, p3, R4, p4, R5, p5 = pose(x)
        R, T = list(R), list(T)
        R[a], T[a], R[b], T[b], R[c], T[c] = R3, p3, R4, p4, R5, p5
        return R, T

    out = []
    for i in range(count):
        aw = rig.adapted(rig.world(rig.om, rig.osk, rig.pose(rig.om, rig.osk, 4, i)), 'arms')
        R = [aw[b][:3, :3].copy() for b in range(NB)]
        T = [aw[b][:3, 3].copy() for b in range(NB)]
        pivot, lean = aw[9][:3, 3].copy(), tilt(pitch)
        T[1] = pivot + lean @ (T[1] - pivot)
        R[1] = lean @ R[1]
        for b in range(2, 9):
            par = sk[b][1]
            local = aw[par][:3, :3].T @ aw[b][:3, :3]
            R[b] = R[par] @ local
            T[b] = T[par] + R[par] @ off[b]
        R[2] = tilt(-pitch * head) @ R[2]
        T[2] = T[2] + np.array(head_off, float)
        for k in arms:
            sole = rig.verts(m, sk, feet[k], aw[feet[k]])
            sole = sole[sole[:, 1] > sole[:, 1].max() - 12].mean(0)
            target = np.array([aw[arms[k][0]][0, 3], sole[1] - 4, sole[2] - reach])
            R, T = solve(R, T, k, target)
        W = [w.copy() for w in aw]
        for b in range(1, 9):
            W[b] = np.eye(4)
            W[b][:3, :3], W[b][:3, 3] = R[b], T[b]
        out.append(W)
    return out


def install(model, slot, frames, loop, events):
    events = [e for e in events if e[1] in ('sound', 'tex')]
    clip = mmd.encode_anim(frames, NEW_NB, loop, events, tol=3, repeats=False)
    table = model.anims.table
    table.extend([None] * (slot + 1 - len(table)))
    table[slot] = len(model.anims.anims)
    model.anims.anims.append(clip)


def bake(base_path, old_build, out_path):
    build = P.Build(str(old_build), None)
    sid = build.find('Apemon')
    _, om, osk, _ = build.load(sid)
    if sid != SID or len(osk) != NEW_NB:
        raise SystemExit('OLD_BUILD must hold the Card Battle Apemon')
    mmd.exe().add_type(SID, SKELETON)
    m = mmd.MMD.parse(Path(base_path).read_bytes(), NB)
    pristine = copy.deepcopy(m)
    rig = Rig(pristine, om, osk)
    split_staff(m)
    m.type = SID
    old = {s: animsheet.slot_frames(om, len(osk), s) for s in (4, 33, 40, 42, 43, 55, 57, 58, 59, 60, 61)}

    def retarget(frames, alignment, history, staff=None):
        out = []
        for i, frame in enumerate(frames):
            cw = rig.world(om, osk, rig.rest(frame))
            W = rig.adapted(cw, alignment)
            held = None if staff is None else rig.held(cw, W, (staff[i] - 4) / 10)
            out.append(rig.locals(W, held, frame[0][6:9], history))
        return out

    base_table = list(m.anims.table)
    for slot, (src, speed) in FROM_DW2.items():
        table = m.anims.table
        table.extend([None] * (slot + 1 - len(table)))
        if speed == 1:
            table[slot] = base_table[src]
            continue
        m.anims.table, keep = base_table, m.anims.table
        frames, loop, events = animsheet.slot_frames(m, NEW_NB, src)
        m.anims.table = keep
        n = round(len(frames) / speed)
        held = max(n, MIN_TECH) if slot >= 46 else n
        install(m, slot, [frames[min(int(min(k, n - 1) * speed), len(frames) - 1)] for k in range(held)],
                None if loop is None else int(loop / speed),
                [(int(k / speed), kind, c) for k, kind, c in events])
    for slot, (src, alignment, ticks) in FROM_OLD.items():
        frames, loop, events = old[src]
        if ticks:
            frames = [frames[k % len(frames)] for k in range(ticks)]
            loop, events = None, [e for e in events if e[0] < ticks]
        install(m, slot, retarget(frames, alignment, {}), loop, events)
    victory = old[42][0]
    for slot in SWORD:
        frames, _, events = old[slot]
        ticks = max(MIN_TECH, round(max(40, len(frames)) / SWORD_SPEED))
        pick = [min(int(k * VICTORY_STEP), len(victory) - 1) for k in range(ticks)]
        install(m, slot, retarget([victory[i] for i in pick], 'arms', {}, pick), None,
                [(min(ticks - 1, int(k * ticks / len(frames))), kind, c) for k, kind, c in events])
    frames, loop, events = old[4]
    history = {}
    run = knuckle_poses(rig, len(frames))
    step = (len(frames) - 1) / (RUN_FRAMES - 1)
    out = []
    for k in range(RUN_FRAMES):
        i = min(int(k * step), len(frames) - 2)
        u = k * step - i
        W = []
        for A, B in zip(run[i], run[i + 1]):
            M = np.eye(4)
            M[:3, :3] = slerp(A[:3, :3], B[:3, :3], u)
            M[:3, 3] = (1 - u) * A[:3, 3] + u * B[:3, 3]
            W.append(M)
        root = [(1 - u) * a + u * b for a, b in zip(frames[i][0][6:9], frames[i + 1][0][6:9])]
        out.append(rig.locals(W, None, root, history))
    install(m, 4, out, loop, [(round(e[0] / step), *e[1:]) for e in events])

    used = sorted({i for i in m.anims.table if i is not None})
    renumber = {i: k for k, i in enumerate(used)}
    m.anims.anims = [m.anims.anims[i] for i in used]
    m.anims.table = [None if i is None else renumber[i] for i in m.anims.table]
    for a in m.anims.anims:
        a.tail = b''
    m.anims.anims, m.anims.table = motioncyclelayer.share_identical_streams(m.anims.anims, m.anims.table)
    missing = [s for s, i in enumerate(om.anims.table) if i is not None and (s >= len(m.anims.table)
                                                                             or m.anims.table[s] is None)]
    if missing:
        raise SystemExit(f'slots without a clip: {missing}')
    data = m.build()
    check = mmd.MMD.parse(data, NEW_NB)
    ticks = {s: len(mmd.simulate(check.anims.anims[i], NEW_NB)[0]) for s, i in enumerate(check.anims.table)
             if i is not None}
    Path(out_path).write_bytes(data)
    print(f'{out_path}: {len(data)} B; ticks ' + json.dumps({s: ticks[s] for s in (2, 4, *range(33, 62))
                                                            if s in ticks}))
    print(json.dumps(motionstorage.require(data, NEW_NB)))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    bake(*sys.argv[1:])
