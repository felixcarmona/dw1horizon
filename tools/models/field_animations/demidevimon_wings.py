"""DemiDevimon's wings held together on the donor's (Birdramon's) clips.

DemiDevimon's wing is three flat pieces in a chain (shoulder, middle, tip on bones 6-7-8 and 9-10-11) that share the
vertices of their seams. Birdramon turns its wing bones about axes that are not those seams, so in the field and care
clips the pieces opened away from each other by up to about 80 units (the wing looked torn and bent at odd angles).
This stage keeps the donor's motion but turns each joint only about its own seam line: the smallest turn that lays the
seam of the child piece back on the seam of its parent, and the offset that puts it on the same spot.

`build(data, rig)` runs as the binding's "gait" stage (after the clips are bound, before the battle originals and the
authored victory, which come from the source game's own clips and keep their seams). It then hands the model to
demidevimon_flight, which replaces the donor's idles, walks, praise and sleep with DemiDevimon's own flight.
"""
import copy
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tools' / 'models')]

import mmd  # noqa: E402
import animsheet  # noqa: E402
import retarget as R  # noqa: E402
from tools.models.field_animations import animal_refine as A  # noqa: E402

# (parent bone, child bone): the seam's three points, as (child piece vertex, parent piece vertex) in each piece's own
# coordinates (measured where the source game's battle clips hold the wing together)
SEAMS = {
    (6, 7): [((-27, -24, 82), (-19, -12, 101)), ((-10, -9, 32), (-7, -34, 52)), ((8, 7, -26), (6, -58, -4))],
    (7, 8): [((-33, 14, 82), (-27, -87, 64)), ((-13, 5, 32), (-10, -73, 13)), ((10, -4, -26), (8, -56, -44))],
    (9, 10): [((24, -24, 83), (20, -12, 101)), ((9, -9, 32), (8, -34, 51)), ((-8, 7, -26), (-6, -58, -4))],
    (10, 11): [((32, 11, 83), (24, -87, 65)), ((12, 4, 32), (9, -73, 14)), ((-10, -4, -26), (-8, -56, -44))],
}
TOLERANCE = 3     # units: worst seam opening accepted after the stage (the source clips open 2.3)


def _world(sk, pose):
    """Bone matrices (3x4, scale included) of a pose with the entity at the origin."""
    pose = copy.deepcopy(pose)
    pose[0] = [4096] * 3 + [0] * 6
    W = [None] * len(sk)

    def get(b):
        if W[b] is None:
            v = pose[b]
            Rm = mmd.rot_matrix(*v[3:6])
            L = [[Rm[i][j] * v[j] / 4096 for j in range(3)] + [v[6 + i]] for i in range(3)] + [[0, 0, 0, 1]]
            W[b] = mmd.mat_mul(get(sk[b][1]), L) if sk[b][1] >= 0 else L
        return W[b]
    return [get(b) for b in range(len(sk))]


def _apply(M, p):
    return [M[r][0] * p[0] + M[r][1] * p[1] + M[r][2] * p[2] + M[r][3] for r in range(3)]


def seams(model, sk):
    """SEAMS, checked against the model: every point must be a vertex of its piece (another mesh fails loudly)."""
    for (a, b), pairs in SEAMS.items():
        for bone, points in ((b, [p for p, _ in pairs]), (a, [q for _, q in pairs])):
            verts = [v[:3] for v in model.tmd.obj_verts(sk[bone][0])]
            for p in points:
                assert min(math.dist(p, v) for v in verts) < 1, f'DemiDevimon wing seam point {p} not on bone {bone}'
    return SEAMS


def _line(points):
    """Unit direction between the two points of a seam farthest apart (as indices)."""
    i, j = max(((i, j) for i in range(len(points)) for j in range(len(points))),
               key=lambda ij: math.dist(points[ij[0]], points[ij[1]]))
    return i, j


def _unit(a, b):
    d = [b[k] - a[k] for k in range(3)]
    n = math.sqrt(sum(x * x for x in d)) or 1
    return [x / n for x in d]


def hold(sk, pose, joints, history):
    """Turn each child bone of `joints` about its seam only (in place)."""
    for (a, b), pairs in joints.items():
        child, parent = [p for p, _ in pairs], [q for _, q in pairs]
        i, j = _line(child)
        dc, dp = _unit(child[i], child[j]), _unit(parent[i], parent[j])
        cc = [sum(p[k] for p in child) / len(child) for k in range(3)]
        cp = [sum(q[k] for q in parent) / len(parent) for k in range(3)]
        v = pose[b]
        S = [v[0] / 4096, v[1] / 4096, v[2] / 4096]
        Rm = mmd.rot_matrix(*v[3:6])
        now = [sum(Rm[r][k] * S[k] * dc[k] for k in range(3)) for r in range(3)]
        angles = mmd.matrix_euler(R.m3mul(R.swing(now, dp), Rm), history.get(b))
        history[b] = angles
        v[3:6] = [round(x) for x in angles]
        Rq = mmd.rot_matrix(*v[3:6])
        moved = [sum(Rq[r][k] * S[k] * cc[k] for k in range(3)) for r in range(3)]
        v[6:9] = [round(cp[r] - moved[r]) for r in range(3)]


def worst_opening(sk, frames, joints):
    worst = 0
    for pose in frames:
        W = _world(sk, pose)
        for (a, b), pairs in joints.items():
            for p, q in pairs:
                worst = max(worst, math.dist(_apply(W[b], p), _apply(W[a], q)))
    return worst


def run(model, sk, slots):
    """`model` with the wing joints of `slots` held on their seams; returns (bytes, {slot: (before, after)})."""
    n = len(sk)
    joints = seams(model, sk)
    additions, report = [], {}
    for slot in slots:
        if slot >= len(model.anims.table) or model.anims.table[slot] is None:
            continue
        frames, loop, events = animsheet.slot_frames(model, n, slot)
        frames = copy.deepcopy(frames)
        before = worst_opening(sk, frames, joints)
        history = {}
        for pose in frames:
            hold(sk, pose, joints, history)
        report[slot] = (round(before, 1), round(worst_opening(sk, frames, joints), 1))
        additions.append((slot, frames, loop, events))
    return A.finish(model, additions, n, charts=False), report


def build(data, rig):
    model = mmd.MMD.parse(data, len(rig))
    slots = [s for s, i in enumerate(model.anims.table) if i is not None]
    output, report = run(model, rig, slots)
    worst = max(after for _, after in report.values())
    assert worst <= TOLERANCE, f'DemiDevimon wing seams still open by {worst} units'
    from tools.models.field_animations import demidevimon_flight   # its own flight, sleep and praise, over the held donor clips
    output, flight = demidevimon_flight.build(output, rig)
    return output, dict(checks=dict(wing_seams={str(s): v for s, v in report.items()}, worst=worst, flight=flight))
