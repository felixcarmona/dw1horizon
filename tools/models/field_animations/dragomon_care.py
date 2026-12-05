"""Dragomon's care, condition and training clips, the tired battle idle and the battle run, planted on its feet.

Offline only (player builds replay the pinned delta): `tools/models/edit.py get 291` on the commit before this change,
then `python3 -m tools.models.field_animations.dragomon_care --source THAT.MMD --out AFTER.MMD --report R.json` and
`edit.py put 291 AFTER.MMD`.

What was wrong. These clips were made for a donor's rig and moved onto Dragomon's, whose bone 1 is the skull and the
parent of everything (the chest, bone 2, and the pelvis, bone 3, are its two children; the legs hang from the pelvis). The
donor's pelvis turned and rose by tens of degrees and units, so with the soles solved onto nothing the legs went wherever
the pelvis took them: the whole body floated 90 to 120 units over the floor in the poor-condition idle, the tired battle
idle and the second training clip, and in the battle run (the soles 120 units up on average); the eating hop held the soles
up to 170 units in the air; and in the praise, the scold and the two techniques whose clips pose the torso over the legs
(Megaton Punch, Tremar) the pelvis swung to the front of the chest, so the lower body looked split from the rest.

What the clips are now. Every tick keeps the import's own channels for the skull, the chest, the wings, the jaw, the
crest and the arms, the clip's length, its loop and its events. Only the pelvis and the legs are solved again, on every
tick:
- the pelvis hangs from the chest the way it does at rest (its offset from the chest and its turn, the chest's own turn
  from the field idle taken only in part, `follow`), so the lower body stays under the torso it belongs to;
- the feet go back to where the field idle plants them, flat, and the thighs and shins are solved by the two-bone solve
  of the gait (`dragomon_gait.leg_pose`); the pelvis may rise or sink under the chest by at most `gap` units to keep both
  legs in reach, and if that is still not enough the feet leave the floor by the rest (a real jump, never a stretched leg);
- the pelvis' shift and the feet's lift are eased over a few ticks, so nothing pops.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import animsheet  # noqa: E402
import mmd  # noqa: E402
import motionstorage  # noqa: E402
from tools.models.field_animations import dragomon_gait as gait  # noqa: E402

SPECIES, NB = gait.SPECIES, gait.NB
PARENTS = gait.PARENTS
FLOOR = 0.0
TOLERANCE = 1

# slot: (follow, gap). follow is the share of the chest's turn (from the field idle's) the pelvis takes, gap how far
# (units) the pelvis may sink or rise under the chest to keep the legs in reach; `max_up` how high a foot may be lifted off
# the floor when the legs still cannot reach (jumps), None for no limit.
CONDITION = (1, 14, 15, 16, 17, 18)
ROWS = {
    'condition': dict(slots=CONDITION + (0x22,), follow=.5, gap=40),
    'eat': dict(slots=(8,), follow=.5, gap=60),
    'train': dict(slots=(0x16,), follow=.5, gap=60),
    'jump': dict(slots=(0x1B, 0x24), drop=True),
    'praise': dict(slots=(0x0B,), follow=.5, gap=40),
    'scold': dict(slots=(0x0C,), follow=.5, gap=40),
    'tech': dict(slots=(0x36, 0x3A), follow=.5, gap=40),
}


def rot(f):
    return np.array(mmd.rot_matrix(*f[3:6]))


def world(frame):
    """Rotation and origin of every bone of one tick (the clips keep every scale at 4096)."""
    R, P = {}, {}
    for b in range(NB):
        f = frame[b]
        p = PARENTS[b] if b else -1
        Rl = rot(f)
        t = np.array(f[6:9], float)
        if p < 0:
            R[b], P[b] = Rl, t
        else:
            R[b] = R[p] @ Rl
            P[b] = P[p] + R[p] @ t
    return R, P


def scaled(D, k):
    """The rotation D turned only `k` of the way (about its own axis)."""
    c = (np.trace(D) - 1) / 2
    ang = math.acos(max(-1.0, min(1.0, c)))
    if ang < 1e-9:
        return np.eye(3)
    axis = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    if np.linalg.norm(axis) < 1e-9:
        return D if k >= 1 else np.eye(3)
    axis /= np.linalg.norm(axis)
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    a = ang * k
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def ease(values, radius, circular):
    n = len(values)
    idx = (lambda i: i % n) if circular else (lambda i: min(max(i, 0), n - 1))
    w = [.5 + .5 * math.cos(math.pi * d / (radius + 1)) for d in range(-radius, radius + 1)]
    return [sum(values[idx(i + d)] * w[d + radius] for d in range(-radius, radius + 1)) / sum(w) for i in range(n)]


def pelvis_targets(rig, frames, follow):
    """Per tick the pelvis' world turn and origin that hang it from the chest as at rest."""
    R2r, P2r, R3r, P3r = rig.R[2], rig.P[2], rig.R[3], rig.P[3]
    out = []
    for f in frames:
        R, P = world(f)
        D = scaled(R[2] @ R2r.T, follow)
        out.append((D @ R3r, P[2] + D @ (P3r - P2r), R, P))
    return out


def solve(rig, frames, follow, gap, circular, notes=None):
    n = len(frames)
    tg = pelvis_targets(rig, frames, follow)
    # pass 1: the vertical shift each tick needs (positive = the pelvis sinks) and the feet's lift
    shifts, lifts = [], []
    for R3, P3, R, P in tg:
        need, lift = [], 0.0
        for hip, shin, side in gait.LEGS:
            lg = rig.leg[hip]
            hp = P3 + R3 @ (rig.R[3].T @ (rig.P[hip] - rig.P[3]))
            S = np.array(lg['foot_ref'], float)
            # the pelvis height at which the foot's reach is exactly the usual one
            l = .94 * (lg['l1'] + lg['l2'])
            dh = math.hypot(hp[0] - S[0], hp[2] - S[2])
            if dh >= l:
                need.append(0.0)
                continue
            need.append(max(0.0, S[1] - math.sqrt(l * l - dh * dh) - hp[1]))
        shifts.append(max(need) if need else 0.0)
    # the pelvis tracks the chest, but at most `gap` away and eased; when it stays too high the feet lift
    raw = shifts
    shifts = ease([max(-gap, min(gap, s)) for s in raw], 3, circular)
    out = []
    hist = {}
    for t, (R3, P3, R, P) in enumerate(tg):
        P3 = P3 + np.array([0.0, shifts[t], 0.0])
        g = [list(map(float, b)) for b in frames[t]]
        # the pelvis' local pose under the skull
        Rl3 = R[1].T @ R3
        tl3 = R[1].T @ (P3 - P[1])
        ang = mmd.matrix_euler(Rl3, hist.get(3))
        hist[3] = ang
        g[3] = [4096, 4096, 4096] + [float(a) for a in ang] + [float(x) for x in tl3]
        Rw = {3: R3}
        Pw = {3: P3}
        for hip, shin, side in gait.LEGS:
            lg = rig.leg[hip]
            hp = P3 + R3 @ (rig.R[3].T @ (rig.P[hip] - rig.P[3]))
            S = np.array(lg['foot_ref'], float)
            lift = 0.0
            for _ in range(8):
                try:
                    knee, R4, R5 = gait.leg_pose(rig, hip, hp, R3, S - np.array([0, lift, 0]))
                    break
                except ValueError:
                    d = float(np.linalg.norm(S - np.array([0, lift, 0]) - hp))
                    reach = .985 * (lg['l1'] + lg['l2'])
                    lift += max(4.0, d - reach + 2) if d >= reach else -4.0
            else:
                raise ValueError(f'tick {t}: leg {hip} out of reach')
            Sx = S - np.array([0, lift, 0])
            for _ in range(8):                              # the sole's lowest vertex on the floor, as far as the leg reaches
                low = rig.lowest(shin, R5, knee) - FLOOR
                if abs(low) < .5:
                    break
                try:
                    k2, R4b, R5b = gait.leg_pose(rig, hip, hp, R3, Sx - np.array([0, low, 0]))
                except ValueError:
                    break
                Sx[1] -= low
                knee, R4, R5 = k2, R4b, R5b
            Rw[hip], Pw[hip] = R4, hp
            Rw[shin], Pw[shin] = R5, knee
        for b in (4, 6):
            sh = b + 1
            for c, par in ((b, 3), (sh, b)):
                Rl = Rw[par].T @ Rw[c]
                tl = Rw[par].T @ (Pw[c] - Pw[par])
                ang = mmd.matrix_euler(Rl, hist.get(c))
                hist[c] = ang
                g[c] = [4096, 4096, 4096] + [float(a) for a in ang] + [float(x) for x in tl]
        out.append([[int(round(x)) for x in b] for b in g])
        if notes is not None:
            notes.setdefault('shift', []).append(shifts[t])
    return out


def lowest_above(rig, frames):
    """Per tick, the height of the lowest vertex of the model above the floor (units)."""
    out = []
    for f in frames:
        R, P = world(f)
        out.append(FLOOR - max(rig.lowest(b, R[b], P[b]) for b in rig.verts))
    return out


def lowered(rig, frames):
    """The clip with the whole body let down (the skull's height) so that the clip's lowest tick touches the floor: the
    jump or the bound keeps its own flight, the floor is where it lands."""
    drop = min(lowest_above(rig, frames))
    out = [[list(b) for b in f] for f in frames]
    for f in out:
        f[1][7] += drop
    return [[[int(round(x)) for x in b] for b in f] for f in out], drop


def build(data, skeleton, rows=None):
    if [b[1] for b in skeleton] != PARENTS:
        raise ValueError('not the Dragomon rig')
    model = gait.parse(data, skeleton)
    rig = gait.Rig(model, skeleton)
    result = copy.deepcopy(model)
    done, report = {}, {}
    for name, row in (rows or ROWS).items():
        for slot in row['slots']:
            index = model.anims.table[slot]
            if index is None:
                continue
            if index in done:                                        # slots that share one program share the result
                continue
            frames, loop, events = animsheet.slot_frames(model, NB, slot)
            frames = [[list(map(float, b)) for b in f] for f in frames]
            circular = loop == 0 and slot in CONDITION + (0x22,)
            notes = {}
            if row.get('drop'):
                new, d = lowered(rig, frames)
                notes['shift'] = [d]
            else:
                new = solve(rig, frames, row['follow'], row['gap'], circular, notes)
            program = mmd.encode_anim(new, NB, loop_sample=loop, events=[(t, k, dict(v)) for t, k, v in events],
                                      tol=TOLERANCE)
            result.anims.anims[index] = program
            done[index] = slot
            report[hex(slot)] = dict(ticks=len(new), shift=[round(min(notes['shift']), 1), round(max(notes['shift']), 1)])
    for animation in result.anims.anims:
        animation.tail = b''
    return result, report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=ROOT / 'build/imported-model-edit/edit/291-Dragomon.MMD')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--report', type=Path)
    a = p.parse_args()
    sk = json.loads(next((ROOT / 'content/species').glob('291-*.json')).read_text())['model']['skeleton']
    result, report = build(a.source.read_bytes(), sk)
    data = result.build()
    a.out.write_bytes(data)
    if a.report:
        a.report.write_text(json.dumps(report, indent=1))
    print(motionstorage.audit(data, NB)['resident_bytes'], len(data), json.dumps(report))


if __name__ == '__main__':
    main()
