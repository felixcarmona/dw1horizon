"""The two clean-up passes over WarGreymon's retargeted clips (wargreymon_picks.py). Both only read the rig's own
geometry; their parameters are in content/models/imports/wargreymon-picks.json ("polish").

- shins: thigh and shin of each leg are solved again, tick by tick, with the knee as a hinge, so that the shin plate
  faces along the leg instead of being turned sideways. The ankle and the foot's direction in the world stay.
- waist: the loincloth and the side plates are turned out of the thighs, the shins and the pelvis by the smallest
  turns that stay smooth over the cycle (a shortest path over a grid of turns), keeping their spring motion.

Both work on a list of poses (one per tick, the cycle without its closing tick) and change it in place. No numpy: the
web patcher runs this too.
"""
import itertools
import math

import mmd
from retarget import m3mul, m3t

PELVIS = 1
WAIST = (16, 17, 18)
LEGS = ((10, 11, 12), (13, 14, 15))
HULLS = (10, 11, 13, 14, PELVIS)
TAG = (0.0, 1.0, -0.01)                             # the loincloth's long axis


def _sub(a, b): return [x - y for x, y in zip(a, b)]
def _add(a, b): return [x + y for x, y in zip(a, b)]
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _norm(a): return math.sqrt(_dot(a, a))
def _unit(a): n = _norm(a); return [x / n for x in a]
def _apply(R, v): return [_dot(R[0], v), _dot(R[1], v), _dot(R[2], v)]
def _cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _rot(axis, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    if axis == 0:
        return [[1, 0, 0], [0, c, -s], [0, s, c]]
    if axis == 1:
        return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def _around(n, degrees):
    n = _unit(n)
    K = [[0, -n[2], n[1]], [n[2], 0, -n[0]], [-n[1], n[0], 0]]
    K2 = m3mul(K, K)
    t = math.radians(degrees)
    return [[(i == j) + math.sin(t) * K[i][j] + (1 - math.cos(t)) * K2[i][j] for j in range(3)] for i in range(3)]


def _between(a, b):
    a, b = _unit(a), _unit(b)
    v = _cross(a, b)
    if _norm(v) < 1e-9:
        return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    return _around(v, math.degrees(math.atan2(_norm(v), _dot(a, b))))


def _world(rig, pose, bone):
    """(rotation, position) of a bone with the entity at the origin."""
    m = rig.matrices(pose)[bone]
    return [list(row[:3]) for row in m[:3]], [m[0][3], m[1][3], m[2][3]]


def _solve(A, b):
    """Gaussian elimination with pivoting; None when singular."""
    n = len(b)
    M = [list(row) + [x] for row, x in zip(A, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    out = [0.0] * n
    for r in range(n - 1, -1, -1):
        out[r] = (M[r][n] - sum(M[r][k] * out[k] for k in range(r + 1, n))) / M[r][r]
    return out


# ------------------------------------------------------------------ shins
def shins(rig, frames, rest, par):
    relation = {}
    base = _world(rig, rest, PELVIS)[0]
    for leg in LEGS:
        (Rt, H), (Rs, K), (Rf, A) = (_world(rig, rest, b) for b in leg)
        relation[leg] = dict(foot=m3mul(m3t(Rt), Rf), shin=m3mul(m3t(Rt), Rs), thigh=_apply(m3t(Rt), _sub(K, H)),
                             lower=_apply(m3t(Rs), _sub(A, K)), hip=m3mul(m3t(base), Rt))
    previous = {}
    for t in range(len(frames)):
        R1 = _world(rig, frames[t], PELVIS)[0]
        for leg in LEGS:
            rel = relation[leg]
            (_Rt, H), (_Rs, Kc), (Rf, At) = (_world(rig, frames[t], b) for b in leg)
            reference = m3mul(R1, rel['hip'])
            axis = _unit(_sub(At, H))
            xp = [reference[i][0] for i in range(3)]
            foot = m3mul(Rf, m3t(rel['foot']))
            xf = [foot[i][0] for i in range(3)]
            sign = 1.0 if _dot(xf, xp) > 0 else (-1.0 if _dot(xf, xp) < 0 else 0.0)
            w = par['foot_axis']
            hinge = [(1 - w) * p + w * f * sign for p, f in zip(xp, xf)]
            hinge = _unit(_sub(hinge, [a * _dot(hinge, axis) for a in axis]))
            based = m3mul(_between(xp, hinge), reference)

            def chain(v, R1=R1, H=H, hinge=hinge, based=based, rel=rel):
                p, y, c, a = v
                turn = m3mul(m3mul(R1, m3mul(_rot(1, y), _rot(2, c))), m3t(R1))
                Rt = m3mul(turn, m3mul(_around(hinge, p), based))
                K = _add(H, _apply(Rt, rel['thigh']))
                Rs = m3mul(Rt, m3mul(_rot(0, a), rel['shin']))
                return Rt, Rs, K, _add(K, _apply(Rs, rel['lower']))

            def residual(v, At=At, Kc=Kc, chain=chain):
                _Rt, _Rs, K, A = chain(v)
                wy, wk = math.sqrt(par['turn_weight']), math.sqrt(par['knee_weight'])
                return _sub(A, At) + [wy * v[1], wy * v[2]] + [wk * x for x in _sub(K, Kc)]

            guess = previous.get(leg)
            starts = [(guess[0], guess[3])] if guess else \
                [(p, a) for p in range(-100, 61, 20) for a in range(-20, 171, 25)]
            best = None
            for p0, a0 in starts:
                v, lam = [float(p0), 0.0, 0.0, float(a0)], 1.0
                for _ in range(60):
                    r0 = residual(v)
                    cost = sum(x * x for x in r0)
                    columns = []
                    for j in range(4):
                        moved = list(v)
                        moved[j] += 0.5
                        columns.append([(x - y) / 0.5 for x, y in zip(residual(moved), r0)])
                    JtJ = [[sum(x * y for x, y in zip(ci, cj)) for cj in columns] for ci in columns]
                    Jtr = [-sum(x * y for x, y in zip(ci, r0)) for ci in columns]
                    while True:
                        step = _solve([[JtJ[i][j] + (lam if i == j else 0) for j in range(4)] for i in range(4)], Jtr)
                        step = step or [0.0] * 4
                        new = [x + d for x, d in zip(v, step)]
                        if sum(x * x for x in residual(new)) < cost:
                            v, lam = new, max(lam / 3, 1e-3)
                            break
                        lam *= 4
                        if lam > 1e6:
                            break
                    if lam > 1e6 or max(map(abs, step)) < 1e-3:
                        break
                score = sum(x * x for x in residual(v))
                if best is None or score < best[0]:
                    best = (score, v)
            previous[leg] = best[1]
            Rt, Rs, _K, _A = chain(best[1])
            for bone, local in zip(leg, (m3mul(m3t(R1), Rt), m3mul(m3t(Rt), Rs), m3mul(m3t(Rs), Rf))):
                hint = frames[t - 1][bone][3:6] if t else frames[t][bone][3:6]
                frames[t][bone][3:6] = list(mmd.matrix_euler(local, hint))


# ------------------------------------------------------------------ waist
def _planes(points):
    """The faces of the convex hull of `points` as (normal, offset), inside where n.p <= offset."""
    out = []
    for i, j, k in itertools.combinations(range(len(points)), 3):
        n = _cross(_sub(points[j], points[i]), _sub(points[k], points[i]))
        length = _norm(n)
        if length < 1e-6:
            continue
        n = [x / length for x in n]
        base = _dot(n, points[i])
        side = [_dot(n, p) - base for p in points]
        if all(d <= 1e-6 for d in side):
            face = (n, base)
        elif all(d >= -1e-6 for d in side):
            face = ([-x for x in n], -base)
        else:
            continue
        if not any(abs(face[1] - c) < 1e-3 and max(map(abs, _sub(face[0], m))) < 1e-4 for m, c in out):
            out.append(face)
    return out


def _samples(rig, bone):
    """Vertices, edge middles and face middles of a bone's mesh."""
    verts = rig.verts(bone)
    out = [list(v) for v in verts]
    for prim in rig.model.tmd.objects[rig.skeleton[bone][0]].prims:
        ids = list(prim.decode()['verts'])
        out += [[(x + y) / 2 for x, y in zip(verts[a], verts[b])] for a, b in itertools.combinations(ids, 2)]
        out.append([sum(verts[i][k] for i in ids) / len(ids) for k in range(3)])
    return [list(p) for p in dict.fromkeys(tuple(p) for p in out)]


class _Body:
    def __init__(self, rig):
        self.hulls = []
        for bone in HULLS:
            points = [list(p) for p in dict.fromkeys(tuple(v) for v in rig.verts(bone))]
            centre = [sum(p[i] for p in points) / len(points) for i in range(3)]
            radius = 1.2 * max(_norm(_sub(p, centre)) for p in points) + 5
            self.hulls.append((_planes(points), centre, radius))
        self.samples = {bone: _samples(rig, bone) for bone in WAIST}

    def posed(self, rig, pose):
        return [_world(rig, pose, bone) for bone in HULLS]

    def depth(self, hull, posed, bone, R, origin, floor):
        """How deep (model units) `bone`, turned R at `origin`, reaches into one hull; `floor` when not beyond it."""
        planes, centre, radius = self.hulls[hull]
        Rh, th = posed[hull]
        inverse = m3t(Rh)
        M = m3mul(inverse, R)
        o = _apply(inverse, _sub(origin, th))
        best = floor
        for s in self.samples[bone]:
            x = M[0][0] * s[0] + M[0][1] * s[1] + M[0][2] * s[2] + o[0]
            y = M[1][0] * s[0] + M[1][1] * s[1] + M[1][2] * s[2] + o[1]
            z = M[2][0] * s[0] + M[2][1] * s[1] + M[2][2] * s[2] + o[2]
            if (x - centre[0]) ** 2 + (y - centre[1]) ** 2 + (z - centre[2]) ** 2 > radius * radius:
                continue
            least = 1e9
            for n, c in planes:
                d = c - (n[0] * x + n[1] * y + n[2] * z)
                if d < least:
                    least = d
                    if least <= best:
                        break
            if least > best:
                best = least
        return best


def _smooth_loop(values, sigma):
    n, k = len(values), int(math.ceil(3 * sigma))
    weights = [math.exp(-0.5 * (i / sigma) ** 2) for i in range(-k, k + 1)]
    total = sum(weights)
    return [sum(weights[j] / total * values[(i + j - k) % n] for j in range(2 * k + 1)) for i in range(n)]


def _grid(span, step):
    n = int(round(span / step))
    return [i * step for i in range(-n, n + 1)]


def _turned(frames, bone, offsets):
    out = []
    for pose, (pitch, roll) in zip(frames, offsets):
        local = m3mul(m3mul(_rot(2, roll), _rot(0, pitch)), mmd.rot_matrix(*pose[bone][3:6]))
        out.append(list(mmd.matrix_euler(local, pose[bone][3:6])))
    return out


def waist(rig, frames, rest, par, only=WAIST):
    body = _Body(rig)
    ticks = len(frames)
    posed = [body.posed(rig, pose) for pose in frames]
    pelvis = [_world(rig, pose, PELVIS)[0] for pose in frames]
    at_rest, R1 = body.posed(rig, rest), _world(rig, rest, PELVIS)[0]
    for bone in only:
        own = dict(par, **par.get('bones', {}).get(str(bone), {}))     # (each plate hangs its own way)
        for _ in range(own.get('passes', 1)):
            _plate(rig, frames, rest, own, bone, body, posed, pelvis, at_rest, R1)


def _plate(rig, frames, rest, par, bone, body, posed, pelvis, at_rest, R1):
    ticks, tolerance = len(frames), par['tolerance']
    R = m3mul(R1, mmd.rot_matrix(*rest[bone][3:6]))
    origin = _world(rig, rest, bone)[1]
    allowed = [max(body.depth(h, at_rest, bone, R, origin, -99.0), tolerance) for h in range(len(HULLS))]
    margins = par['margins']
    pitches = _grid(par['flap_pitch'] if bone == 16 else par['plate_turn'], par['step'])
    rolls = _grid(par['flap_roll'] if bone == 16 else par['plate_turn'], par['step'])
    turns = [[m3mul(_rot(2, c), _rot(0, a)) for c in rolls] for a in pitches]
    # per tick and turn: how far beyond what is allowed it reaches, and how far the loincloth swings forward
    excess, forward = [], []
    for t in range(ticks):
        local = mmd.rot_matrix(*frames[t][bone][3:6])
        origin = _world(rig, frames[t], bone)[1]
        excess.append([])
        forward.append([])
        for row in turns:
            for turn in row:
                R = m3mul(pelvis[t], m3mul(turn, local))
                worst = -max(margins)
                for h in range(len(HULLS)):
                    floor = allowed[h] + worst
                    worst = max(worst, body.depth(h, posed[t], bone, R, origin, floor) - allowed[h])
                excess[t].append(worst)
                v = _apply(R, TAG)
                swing = 180 - math.degrees(math.atan2(-v[2], -v[1]))
                forward[t].append(max(0.0, swing - par['flap_forward']) if bone == 16 else 0.0)
    roll_cost = 25 if bone == 16 else 1
    effort = [par['effort'] * (a * a + roll_cost * c * c) for a in pitches for c in rolls]
    width = len(rolls)
    step_a = [[par['smoothness'] * (a - b) ** 2 for b in pitches] for a in pitches]
    step_c = [[par['smoothness'] * (a - b) ** 2 for b in rolls] for a in rolls]
    for margin in margins:
        cost = [[e + 1e4 * max(0.0, x + margin) + 2e3 * f for e, x, f in zip(effort, excess[t], forward[t])]
                for t in range(ticks)]
        total, back = cost[0], []
        for i in range(1, 3 * ticks):
            # the cheapest way into every turn: along the rolls first, then along the pitches
            half, arg_c = [], []
            for a in range(len(pitches)):
                row = total[a * width:(a + 1) * width]
                for c in range(width):
                    values = [x + y for x, y in zip(row, step_c[c])]
                    low = min(values)
                    half.append(low)
                    arg_c.append(values.index(low))
            columns = [half[c::width] for c in range(width)]
            new, came = [], []
            for a in range(len(pitches)):
                for c in range(width):
                    values = [x + y for x, y in zip(columns[c], step_a[a])]
                    low = min(values)
                    pa = values.index(low)
                    new.append(low + cost[i % ticks][a * width + c])
                    came.append(pa * width + arg_c[pa * width + c])
            total = new
            back.append(came)
        state = total.index(min(total))
        path = [state]
        for came in reversed(back):
            state = came[state]
            path.append(state)
        path = path[::-1][ticks:2 * ticks]
        pitch = _smooth_loop([pitches[s // width] for s in path], par['sigma'])
        roll = _smooth_loop([rolls[s % width] for s in path], par['sigma'])
        turned = _turned(frames, bone, list(zip(pitch, roll)))
        worst = -99.0
        for t in range(ticks):
            R = m3mul(pelvis[t], mmd.rot_matrix(*turned[t]))
            origin = _world(rig, frames[t], bone)[1]
            for h in range(len(HULLS)):
                worst = max(worst, body.depth(h, posed[t], bone, R, origin, allowed[h] + worst) - allowed[h])
        if worst <= 0.3:
            break
    for pose, angles in zip(frames, turned):
        pose[bone][3:6] = angles


def polish(rig, frames, rest, par):
    """The shins, then the waist plates around them: in place. A plate marked `before_shins` is also turned first, so
    that the shins make room for it."""
    plates = par['waist']
    first = [b for b in WAIST if dict(plates, **plates.get('bones', {}).get(str(b), {})).get('before_shins')]
    waist(rig, frames, rest, plates, first)
    shins(rig, frames, rest, par['shins'])
    waist(rig, frames, rest, par['waist'])
