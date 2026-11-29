"""VenomMyotismon's acting clips: the two hits, the victory, eating, and a cast for Black Gate and Magma Bomb.

The imported clips were retargeted from Tyrannomon: slow hits that end off balance, a victory that starts crouched and
ends in a wide pose, and the eat that bows the head to the ground. These are authored on the field rest pose (slot 0's
first frame, the battle idle's too) as offset keys per bone, in the parent's frame, through eased curves: each bone
samples its curve a little later than its parent (overlapping action), the wings and the tail later still, and the lag
fades at both ends so every clip starts and ends on the rest pose exactly. The legs keep their feet where they stand in
the rest pose (two-bone IK, the native knee plane) while the pelvis dips or leans.
"""
import copy
import math

import numeric as np
import mmd
import animsheet
import motionsecondary
import motioncyclelayer
import motionstorage
from motiondiscidentity import changed_programs
from tools.models.field_animations.war_greymon import rotation, set_rotation

N = 28
LEGS = [(21, 22, 23), (24, 25, 26)]
# ticks each bone samples its curve behind the clip's time (overlap and follow-through)
LAG = {1: 0, 2: 1.0, 3: 0.5, 4: 1.5, 5: 2.5, 6: 0.5, 7: 1.5, 8: 2.5,
       9: 1.5, 10: 2.5, 11: 3.5, 12: 2.0, 13: 1.5, 14: 2.5, 15: 3.5, 16: 2.0,
       17: 0, 18: 1.0, 19: 2.0, 20: 3.0, 27: 4.0}
# slots this module writes: eat, hit front, knocked back, victory, Black Gate (technique 7, Magma Bomb aliases it)
SLOTS = [8, 0x28, 0x29, 0x2A, 0x35]
# encoding tolerance (1/4096 turn, 0.35 degrees): the clips keep the resident motion well under its limit
TOL = 4


def _curve(keys, t):
    """Value at tick t of keys [(tick, vector)]: a cubic through every key, slopes from the neighbours (Catmull-Rom
    on uneven spacing), flat at the first and last key; held outside them."""
    if t <= keys[0][0]:
        return list(keys[0][1])
    if t >= keys[-1][0]:
        return list(keys[-1][1])
    i = max(j for j in range(len(keys) - 1) if keys[j][0] <= t)
    (t0, a), (t1, b) = keys[i], keys[i + 1]
    h = t1 - t0
    u = (t - t0) / h

    def slope(j):
        if j == 0 or j == len(keys) - 1:
            return [0.0] * len(keys[j][1])
        (ta, va), (tb, vb) = keys[j - 1], keys[j + 1]
        return [(y - x) / (tb - ta) for x, y in zip(va, vb)]
    ma, mb = slope(i), slope(i + 1)
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    return [h00 * x + h10 * h * p + h01 * y + h11 * h * q for x, y, p, q in zip(a, b, ma, mb)]


class Rig:
    def __init__(self, model, sk):
        self.m = model
        self.sk = sk
        self.rest = copy.deepcopy(animsheet.slot_frames(model, N, 0)[0][0])
        self.rest[0] = [4096] * 3 + [0] * 6
        self.verts = {b: np.array(model.tmd.obj_verts(o))[:, :3] for b, (o, _) in enumerate(sk) if o >= 0}
        w = self.world(self.rest)
        self.rest_world = w
        self.feet = {foot: (w[foot, :3, 3].copy(), w[foot, :3, :3].copy()) for _, _, foot in LEGS}
        self.floor = self.lowest(self.rest)

    def world(self, pose):
        g = copy.deepcopy(pose)
        g[0] = [4096] * 3 + [0] * 6
        return np.array(mmd.bone_matrices(self.m, g))

    def lowest(self, pose, bones=None):
        w = self.world(pose)
        return max(float((self.verts[b] @ w[b, :3, :3].T + w[b, :3, 3])[:, 1].max()) for b in (bones or self.verts))

    def point(self, pose, bone, local):
        w = self.world(pose)
        return w[bone, :3, :3] @ np.array(local, float) + w[bone, :3, 3]

    def plant(self, pose, hist):
        """Both feet back on their rest positions and orientations (relative to the root)."""
        worst = 0.0
        for hip, knee, foot in LEGS:
            w = self.world(pose)
            h = w[hip, :3, 3]
            goal, rf = self.feet[foot]
            a = float(np.linalg.norm(np.array(pose[knee][6:9], float)))
            b = float(np.linalg.norm(np.array(pose[foot][6:9], float)))
            d = goal - h
            dist = float(np.linalg.norm(d))
            assert dist < a + b - 0.5, ('leg cannot reach', hip, dist, a + b)
            dire = d / dist
            ref = self.rest_world
            pole = ref[knee, :3, 3] - (ref[hip, :3, 3] + ref[foot, :3, 3]) / 2
            pp = pole - dire * float(pole @ dire)
            pp = pp / float(np.linalg.norm(pp))
            along = (a * a - b * b + dist * dist) / (2 * dist)
            joint = h + dire * along + pp * math.sqrt(max(0.0, a * a - along * along))
            rh, rs = map(np.array, motionsecondary.native_plane_rotations(
                [ref[v, :3, 3].tolist() for v in (hip, knee, foot)], [h.tolist(), joint.tolist(), goal.tolist()],
                [ref[v, :3, :3].tolist() for v in (hip, knee)]))
            set_rotation(pose, hip, w[self.sk[hip][1], :3, :3].T @ rh, hist)
            w = self.world(pose)
            set_rotation(pose, knee, w[hip, :3, :3].T @ rs, hist)
            w = self.world(pose)
            set_rotation(pose, foot, w[knee, :3, :3].T @ rf, hist)
            w = self.world(pose)
            worst = max(worst, float(np.linalg.norm(w[foot, :3, 3] - goal)))
        return worst

    def clear(self, pose, hist):
        """The wings and the tail tip swing up just enough to stay off the floor (the overlay's own rule); degrees."""
        most = {}
        for hinge, bones, axis, limits in [(9, [9, 10, 11], [0, 0, 1], [-35, 0]), (13, [13, 14, 15], [0, 0, 1], [0, 35]),
                                           (20, [20, 27], [1, 0, 0], [0, 65])]:
            w = self.world(pose)
            pts = np.concatenate([self.verts[b] @ w[b, :3, :3].T + w[b, :3, 3] for b in bones])
            try:
                r = np.array(motionsecondary.clearance_rotation(pts.tolist(), w[hinge, :3, 3].tolist(), axis, limits,
                                                                self.floor - 12))
            except ValueError:
                most[hinge] = 999.0
                continue
            most[hinge] = (math.degrees(math.acos(max(-1.0, min(1.0, (float(r[0][0] + r[1][1] + r[2][2]) - 1) / 2)))))
            set_rotation(pose, hinge, w[self.sk[hinge][1], :3, :3].T @ r @ w[hinge, :3, :3], hist)
        return most

    def static(self, offsets, pelvis=(0, 0, 0)):
        """The rest pose with fixed offsets {bone: degrees} and a pelvis shift, feet planted."""
        p = copy.deepcopy(self.rest)
        hist = {b: list(self.rest[b][3:6]) for b in range(N)}
        for b in sorted(offsets):
            set_rotation(p, b, rotation(offsets[b]) @ np.array(mmd.rot_matrix(*p[b][3:6])), hist)
        p[17][6:9] = [round(v + e) for v, e in zip(p[17][6:9], pelvis)]
        self.plant(p, hist)
        return p

    def claws(self, pose, bone=5):
        """Centre of the gauntlet's far end (its claws) and the gauntlet's lowest point."""
        v = self.verts[bone]
        far = v[np.argsort(-np.linalg.norm(v, axis=1))[:max(4, len(v) // 6)]]
        w = self.world(pose)
        return (far @ w[bone, :3, :3].T + w[bone, :3, 3]).mean(0), float((v @ w[bone, :3, :3].T + w[bone, :3, 3])[:, 1].max())

    def reach(self, offsets, pelvis, target, start, clearance=8.0):
        """Right arm offsets (shoulder x, y, z; elbow x; hand x) from `start` that bring the claws to `target`
        (world, root at the origin) while the gauntlet stays `clearance` above the floor: coordinate descent."""
        target = np.array(target, float)

        def cost(x):
            o = dict(offsets)
            o[3], o[4], o[5] = (x[0], x[1], x[2]), (x[3], 0, 0), (x[4], 0, 0)
            pose = self.static(o, pelvis)
            tip, low = self.claws(pose)
            under = max(0.0, low - (self.floor - clearance))
            return float(np.linalg.norm(tip - target)) + 4 * under + 0.02 * sum(abs(v) for v in x)
        x = list(start)
        best = cost(x)
        for step in (16, 8, 4, 2, 1):
            improved = True
            while improved:
                improved = False
                for i in range(5):
                    for d in (step, -step):
                        y = list(x)
                        y[i] += d
                        c = cost(y)
                        if c < best - 1e-6:
                            x, best, improved = y, c, True
        return x, best

    def clip(self, n, tracks, root=None, pelvis=None, breathe=0.0, plant=True):
        """n+1 poses (ticks 0..n): tracks {bone: [(tick, (rx, ry, rz) degrees)]} offsets in the parent's frame;
        root [(tick, (z,))] the root's travel; pelvis [(tick, (x, y, z))] added to the pelvis translation;
        breathe: degrees of chest swell, faded in and out with the clip."""
        frames, report = [], dict(foot_error=0.0, sink=0.0, sink_bone=-1, sink_tick=-1)
        hist = {b: list(self.rest[b][3:6]) for b in range(N)}
        for t in range(n + 1):
            u = t / n
            fade = math.sin(math.pi * u)
            p = copy.deepcopy(self.rest)
            for b in sorted(tracks):
                off = _curve(tracks[b], t - LAG.get(b, 0) * fade)
                R = rotation(off) @ np.array(mmd.rot_matrix(*p[b][3:6]))
                set_rotation(p, b, R, hist)
            if breathe:
                swell = breathe * fade ** 2 * math.sin(2 * math.pi * t / 22)
                for b, k in ((1, 1.0), (2, -0.6), (3, 0.5), (6, 0.5)):
                    R = rotation([swell * k, 0, 0]) @ np.array(mmd.rot_matrix(*p[b][3:6]))
                    set_rotation(p, b, R, hist)
            if pelvis:
                d = _curve(pelvis, t)
                p[17][6:9] = [round(v + e) for v, e in zip(p[17][6:9], d)]
            if plant and (pelvis or 17 in tracks):
                report['foot_error'] = max(report['foot_error'], self.plant(p, hist))
            for hinge, deg in self.clear(p, hist).items():
                key = f'clear{hinge}'
                report[key] = round(max(report.get(key, 0.0), deg), 1)
                if deg == 999.0:
                    report.setdefault('unclear', []).append((hinge, t))
            for b in self.verts:
                low = self.lowest(p, [b]) - self.floor
                if low > report['sink']:
                    report['sink'], report['sink_bone'], report['sink_tick'] = low, b, t
            if root:
                p[0][8] = round(_curve(root, t)[0])
            frames.append(p)
        for b in range(1, N):
            frames[-1][b] = copy.deepcopy(self.rest[b])
            frames[0][b] = copy.deepcopy(self.rest[b])
        return frames, report


# ------------------------------------------------------------------ the clips

def hit(rig, total, heavy):
    """Struck: the chest snaps back in two ticks, the head and the arms fling after it, the wings flare and the tail
    whips; the feet slide back with the blow (the clip's own travel, front-loaded as the natives'), a stagger, a
    small overshoot forward and the settle to the rest pose, about 38 ticks."""
    n = 38
    k = 1.35 if heavy else 1.0
    s = 1 if heavy else -1          # the heavy hit twists the other way
    tracks = {
        17: [(0, (0, 0, 0)), (2, (-7 * k, 4 * s, 0)), (7, (-10 * k, 5 * s, 2 * s)), (15, (-4 * k, 2 * s, 0)), (23, (2, 0, 0)), (31, (0, 0, 0))],
        1: [(0, (0, 0, 0)), (2, (-12 * k, 8 * s, 3 * s)), (6, (-17 * k, 10 * s, 4 * s)), (13, (-7 * k, 4 * s, 1)), (21, (4, -1 * s, 0)), (30, (0, 0, 0))],
        2: [(0, (0, 0, 0)), (3, (-16 * k, 6 * s, -4 * s)), (8, (-20 * k, 8 * s, -6 * s)), (15, (-5, 3 * s, 0)), (22, (5, 0, 0)), (31, (0, 0, 0))],
        3: [(0, (0, 0, 0)), (3, (-21 * k, 0, -18)), (8, (-27 * k, 6, -24)), (16, (-8, 0, -6)), (24, (4, 0, 0)), (32, (0, 0, 0))],
        4: [(0, (0, 0, 0)), (4, (24, 0, 0)), (9, (30, 0, 0)), (17, (9, 0, 0)), (25, (-4, 0, 0)), (32, (0, 0, 0))],
        5: [(0, (0, 0, 0)), (4, (-18, 0, 0)), (10, (-24, 0, 0)), (18, (-6, 0, 0)), (26, (4, 0, 0)), (32, (0, 0, 0))],
        6: [(0, (0, 0, 0)), (3, (-21 * k, 0, 18)), (8, (-27 * k, -6, 24)), (16, (-8, 0, 6)), (24, (4, 0, 0)), (32, (0, 0, 0))],
        7: [(0, (0, 0, 0)), (4, (24, 0, 0)), (9, (30, 0, 0)), (17, (9, 0, 0)), (25, (-4, 0, 0)), (32, (0, 0, 0))],
        8: [(0, (0, 0, 0)), (4, (-18, 0, 0)), (10, (-24, 0, 0)), (18, (-6, 0, 0)), (26, (4, 0, 0)), (32, (0, 0, 0))],
        9: [(0, (0, 0, 0)), (4, (0, 20 * k, -6)), (10, (0, 24 * k, -6)), (18, (0, -5, 2)), (26, (0, 2, 0)), (33, (0, 0, 0))],
        13: [(0, (0, 0, 0)), (4, (0, -20 * k, 6)), (10, (0, -24 * k, 6)), (18, (0, 5, -2)), (26, (0, -2, 0)), (33, (0, 0, 0))],
        11: [(0, (0, 0, 0)), (5, (0, 12, 0)), (12, (0, -8, 0)), (20, (0, 4, 0)), (28, (0, 0, 0))],
        15: [(0, (0, 0, 0)), (5, (0, -12, 0)), (12, (0, 8, 0)), (20, (0, -4, 0)), (28, (0, 0, 0))],
        18: [(0, (0, 0, 0)), (3, (8, 6 * s, 0)), (9, (-4, -4 * s, 0)), (17, (3, 2 * s, 0)), (26, (0, 0, 0))],
        19: [(0, (0, 0, 0)), (4, (10, 8 * s, 0)), (10, (-6, -6 * s, 0)), (18, (4, 3 * s, 0)), (27, (0, 0, 0))],
        20: [(0, (0, 0, 0)), (5, (12, 10 * s, 0)), (11, (-7, -8 * s, 0)), (19, (5, 4 * s, 0)), (28, (0, 0, 0))],
    }
    pelvis = [(0, (0, 0, 0)), (2, (0, 5 * k, 10 * k)), (7, (0, 10 * k, 14 * k)), (16, (0, 4, 4)), (24, (0, -1, -2)), (32, (0, 0, 0))]
    root = [(0, (0,)), (3, (0.62 * total,)), (8, (1.08 * total,)), (15, (1.1 * total,)), (26, (total,)), (n, (total,))]
    return rig.clip(n, tracks, root=root, pelvis=pelvis)


def _mirror(keys):
    return [(t, (x, -y, -z)) for t, (x, y, z) in keys]


def victory(rig):
    """A beat of anticipation (he sinks, the chest folds, the fists draw in), then he rears up and throws both
    gauntlets high and wide with a roar, the wings flaring open after the arms; he holds it, breathing, wings beating
    slowly, the tail swinging; then the arms come down ahead of the wings and he settles into the rest pose, 54 ticks."""
    n = 54
    arm = [(0, (0, 0, 0)), (6, (14, 0, 4)), (13, (-100, 0, -38)), (20, (-92, 0, -34)), (27, (-98, 0, -36)),
           (35, (-92, 0, -33)), (45, (6, 0, 2)), (54, (0, 0, 0))]
    elbow = [(0, (0, 0, 0)), (6, (-12, 0, 0)), (13, (28, 0, 0)), (20, (20, 0, 0)), (27, (26, 0, 0)), (35, (20, 0, 0)),
             (45, (-4, 0, 0)), (54, (0, 0, 0))]
    hand = [(0, (0, 0, 0)), (6, (-8, 0, 0)), (14, (-24, 0, 0)), (35, (-18, 0, 0)), (46, (3, 0, 0)), (54, (0, 0, 0))]
    # the wing's y rotation opens the right wing (9) out to the sides, a negative z swings it out and down
    wing = [(0, (0, 0, 0)), (7, (0, -10, 3)), (14, (0, 28, -10)), (20, (0, 16, -6)), (26, (0, 28, -10)),
            (32, (0, 16, -6)), (37, (0, 24, -8)), (47, (0, -3, 1)), (54, (0, 0, 0))]
    tip = [(0, (0, 0, 0)), (8, (0, -6, 0)), (15, (0, 14, 0)), (22, (0, 4, 0)), (28, (0, 14, 0)), (34, (0, 4, 0)),
           (40, (0, 10, 0)), (49, (0, -2, 0)), (54, (0, 0, 0))]
    tail = [(0, (0, 0, 0)), (6, (-4, 0, 0)), (14, (12, 6, 0)), (22, (10, -8, 0)), (30, (12, 8, 0)), (38, (9, -6, 0)),
            (47, (-2, 0, 0)), (54, (0, 0, 0))]
    tracks = {
        17: [(0, (0, 0, 0)), (6, (7, 0, 0)), (13, (-6, 0, 0)), (36, (-5, 0, 0)), (46, (1, 0, 0)), (54, (0, 0, 0))],
        1: [(0, (0, 0, 0)), (6, (12, 0, 0)), (13, (-16, 0, 0)), (22, (-13, 0, 0)), (36, (-14, 0, 0)), (46, (3, 0, 0)), (54, (0, 0, 0))],
        2: [(0, (0, 0, 0)), (6, (14, 0, 0)), (12, (-24, 0, 0)), (20, (-16, 0, 0)), (36, (-14, 0, 0)), (46, (4, 0, 0)), (54, (0, 0, 0))],
        3: arm, 4: elbow, 5: hand, 6: _mirror(arm), 7: _mirror(elbow), 8: _mirror(hand),
        9: wing, 13: _mirror(wing), 11: tip, 15: _mirror(tip),
        18: tail, 19: [(t, (x * 1.2, y * 1.3, z)) for t, (x, y, z) in tail], 20: [(t, (x * 1.3, y * 1.6, z)) for t, (x, y, z) in tail],
    }
    pelvis = [(0, (0, 0, 0)), (6, (0, 22, 2)), (13, (0, -3, -2)), (36, (0, -3, -1)), (46, (0, 3, 0)), (54, (0, 0, 0))]
    return rig.clip(n, tracks, pelvis=pelvis, breathe=2.5)


# the right arm's offsets (shoulder, elbow, hand) that put the claws on the food in front of the right foot in the
# stoop, and at the mouth (Rig.reach on the stoop's and the upright bite's body offsets)
EAT_GROUND = ((-22, 26, 0), (20, 0, 0), (2, 0, 0))
EAT_MOUTH = ((-17, 50, 0), (-5, 0, 0), (-87, 0, 0))


def eat(rig):
    """He stoops, reaches the right gauntlet down to the food in front of him and scoops it up, straightens, brings it
    to his mouth and bites three times (the clip's own three sounds), the head dipping to meet the hand, then lowers
    the arm, the hand trailing, and settles. 50 ticks, as the clip it replaces."""
    n = 50
    G, M = EAT_GROUND, EAT_MOUTH
    chew = (M[0][0] + 6, M[0][1], M[0][2])     # between bites the hand eases off the mouth
    tracks = {
        17: [(0, (0, 0, 0)), (8, (12, 0, 0)), (12, (10, 0, 0)), (17, (-2, 0, 0)), (36, (-2, 0, 0)), (44, (0, 0, 0))],
        1: [(0, (0, 0, 0)), (8, (22, -8, 0)), (12, (18, -6, 0)), (17, (-4, 6, 0)), (36, (-3, 5, 0)), (44, (1, 0, 0)), (50, (0, 0, 0))],
        2: [(0, (0, 0, 0)), (8, (14, -6, 0)), (13, (8, 0, 0)), (17, (16, 4, 0)), (20, (6, 4, 0)), (26, (16, 4, 0)), (29, (6, 4, 0)),
            (32, (16, 4, 0)), (36, (6, 2, 0)), (44, (-3, 0, 0)), (50, (0, 0, 0))],
        3: [(0, (0, 0, 0)), (8, G[0]), (11, G[0]), (17, M[0]), (21, chew), (26, M[0]), (29, chew), (32, M[0]), (37, M[0]), (45, (3, 0, 0)), (50, (0, 0, 0))],
        4: [(0, (0, 0, 0)), (8, G[1]), (11, G[1]), (17, M[1]), (32, M[1]), (37, M[1]), (45, (4, 0, 0)), (50, (0, 0, 0))],
        5: [(0, (0, 0, 0)), (8, G[2]), (11, (G[2][0] - 25, 0, 0)), (17, M[2]), (32, M[2]), (38, M[2]), (46, (4, 0, 0)), (50, (0, 0, 0))],
        6: [(0, (0, 0, 0)), (8, (-22, 0, -6)), (12, (-18, 0, -6)), (17, (6, 0, -2)), (36, (6, 0, -2)), (45, (-1, 0, 0)), (50, (0, 0, 0))],
        7: [(0, (0, 0, 0)), (8, (-12, 0, 0)), (12, (-10, 0, 0)), (17, (-6, 0, 0)), (36, (-6, 0, 0)), (46, (1, 0, 0)), (50, (0, 0, 0))],
        8: [(0, (0, 0, 0)), (8, (-10, 0, 0)), (17, (-4, 0, 0)), (36, (-4, 0, 0)), (46, (1, 0, 0)), (50, (0, 0, 0))],
        9: [(0, (0, 0, 0)), (9, (0, -8, 0)), (18, (0, 4, 0)), (30, (0, 6, 0)), (44, (0, -1, 0)), (50, (0, 0, 0))],
        13: [(0, (0, 0, 0)), (9, (0, 8, 0)), (18, (0, -4, 0)), (30, (0, -6, 0)), (44, (0, 1, 0)), (50, (0, 0, 0))],
        18: [(0, (0, 0, 0)), (9, (6, 4, 0)), (20, (2, -4, 0)), (32, (2, 4, 0)), (44, (0, -1, 0)), (50, (0, 0, 0))],
        20: [(0, (0, 0, 0)), (10, (8, 8, 0)), (21, (2, -8, 0)), (33, (2, 8, 0)), (45, (0, -2, 0)), (50, (0, 0, 0))],
    }
    pelvis = [(0, (0, 0, 0)), (8, (0, 34, 6)), (12, (0, 30, 6)), (18, (0, 4, 0)), (36, (0, 4, 0)), (44, (0, -1, 0)), (50, (0, 0, 0))]
    return rig.clip(n, tracks, pelvis=pelvis, breathe=1.0)


def cast(rig):
    """Black Gate and Magma Bomb: he gathers both gauntlets to his chest, winds the right one up over his shoulder
    leaning back, then hurls it forward over the top and thrusts both gauntlets at the enemy (tick 24) with the wings
    snapping open after them; he holds the cast, breathing, and settles. 52 ticks, as the clip it replaces."""
    n = 52
    tracks = {
        17: [(0, (0, 0, 0)), (8, (4, -6, 0)), (19, (-6, -6, 0)), (24, (10, 4, 0)), (36, (8, 4, 0)), (46, (-1, 0, 0)), (52, (0, 0, 0))],
        1: [(0, (0, 0, 0)), (8, (8, -10, 0)), (19, (-14, -12, 0)), (24, (16, 8, 0)), (36, (12, 8, 0)), (46, (-2, 0, 0)), (52, (0, 0, 0))],
        2: [(0, (0, 0, 0)), (8, (6, 6, 0)), (19, (-8, 18, 0)), (24, (-10, -6, 0)), (36, (-8, -4, 0)), (46, (2, 0, 0)), (52, (0, 0, 0))],
        3: [(0, (0, 0, 0)), (8, (10, 20, 0)), (19, (-125, -10, -20)), (24, (-62, 0, -6)), (36, (-58, 0, -6)), (46, (4, 0, 0)), (52, (0, 0, 0))],
        4: [(0, (0, 0, 0)), (8, (-25, 0, 0)), (19, (-35, 0, 0)), (24, (40, 0, 0)), (36, (36, 0, 0)), (46, (-3, 0, 0)), (52, (0, 0, 0))],
        5: [(0, (0, 0, 0)), (8, (-10, 0, 0)), (19, (-25, 0, 0)), (25, (10, 0, 0)), (36, (8, 0, 0)), (47, (-2, 0, 0)), (52, (0, 0, 0))],
        6: [(0, (0, 0, 0)), (8, (10, -20, 0)), (19, (-30, -10, 0)), (24, (-58, 0, 6)), (36, (-54, 0, 6)), (46, (4, 0, 0)), (52, (0, 0, 0))],
        7: [(0, (0, 0, 0)), (8, (-25, 0, 0)), (19, (-10, 0, 0)), (24, (36, 0, 0)), (36, (32, 0, 0)), (46, (-3, 0, 0)), (52, (0, 0, 0))],
        8: [(0, (0, 0, 0)), (8, (-10, 0, 0)), (19, (-5, 0, 0)), (25, (10, 0, 0)), (36, (8, 0, 0)), (47, (-2, 0, 0)), (52, (0, 0, 0))],
        9: [(0, (0, 0, 0)), (8, (0, -4, -6)), (19, (0, -2, -16)), (25, (0, 18, -16)), (30, (0, 10, -12)), (36, (0, 16, -14)), (47, (0, -2, 0)), (52, (0, 0, 0))],
        13: [(0, (0, 0, 0)), (8, (0, 4, 6)), (19, (0, 2, 16)), (25, (0, -18, 16)), (30, (0, -10, 12)), (36, (0, -16, 14)), (47, (0, 2, 0)), (52, (0, 0, 0))],
        11: [(0, (0, 0, 0)), (9, (0, -6, 0)), (20, (0, -8, 0)), (26, (0, 14, 0)), (32, (0, 4, 0)), (38, (0, 10, 0)), (49, (0, 0, 0))],
        15: [(0, (0, 0, 0)), (9, (0, 6, 0)), (20, (0, 8, 0)), (26, (0, -14, 0)), (32, (0, -4, 0)), (38, (0, -10, 0)), (49, (0, 0, 0))],
        18: [(0, (0, 0, 0)), (9, (-4, 8, 0)), (20, (6, 10, 0)), (26, (8, -10, 0)), (36, (4, -4, 0)), (47, (0, 1, 0)), (52, (0, 0, 0))],
        19: [(0, (0, 0, 0)), (10, (-4, 10, 0)), (21, (8, 12, 0)), (27, (10, -12, 0)), (37, (5, -5, 0)), (48, (0, 1, 0)), (52, (0, 0, 0))],
        20: [(0, (0, 0, 0)), (11, (-5, 12, 0)), (22, (10, 14, 0)), (28, (12, -14, 0)), (38, (6, -6, 0)), (49, (0, 1, 0)), (52, (0, 0, 0))],
    }
    pelvis = [(0, (0, 0, 0)), (8, (0, 10, 4)), (19, (0, 6, 10)), (24, (0, 12, -14)), (36, (0, 10, -10)), (46, (0, -1, 1)), (52, (0, 0, 0))]
    return rig.clip(n, tracks, pelvis=pelvis, breathe=1.5)


# each clip's sound ticks: eat and the cast keep the original instructions at their ticks (same lengths), the hits'
# grunt lands with the blow's peak, the victory roar with the arms going up
SOUND_TICKS = {8: None, 0x28: [7], 0x29: [7], 0x2A: [13], 0x35: None}


def apply(data, sk):
    """Replaces the five clips in the overlay-stage model (bytes) and returns (bytes, report)."""
    model = mmd.MMD.parse(data, N)
    model.type = 212
    rig = Rig(model, sk)
    authored = {8: eat(rig), 0x28: hit(rig, 131, False), 0x29: hit(rig, -105, True), 0x2A: victory(rig), 0x35: cast(rig)}
    result = mmd.MMD.parse(data, N)
    report = {}
    for slot, (frames, checks) in authored.items():
        old = mmd.anim_events(model.anims.anims[model.anims.table[slot]], N, slot, ('sound',))
        ticks = SOUND_TICKS[slot]
        events = old if ticks is None else [(t, k, c) for t, (_, k, c) in zip(ticks, old)]
        assert not checks.get('unclear') and checks['sink'] < 1.5 and checks['foot_error'] < 1, (slot, checks)
        result.anims.table[slot] = len(result.anims.anims)
        result.anims.anims.append(mmd.encode_anim(frames, N, None, events, tol=TOL, repeats=False))
        report[hex(slot)] = dict(ticks=len(frames) - 1, sounds=[t for t, _, _ in events],
                                 **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in checks.items()})
    for anim in result.anims.anims:
        anim.tail = b''
    result.anims.anims, result.anims.table = motioncyclelayer.share_identical_streams(result.anims.anims,
                                                                                    result.anims.table)
    output = result.build()
    effective = mmd.MMD.parse(output, N)
    assert effective.tmd.build() == model.tmd.build()
    changed = changed_programs(model, effective)
    assert changed == SLOTS, changed
    return output, report
