"""WarGreymon's poor-condition idle (slots 1, 14 and 18), run (slot 4) and battle walk (slot 35), made while the
game is built from the clips of three native Digimon on the player's disc; ChaosGreymon (478) wears the same rig and
takes them too. The repository holds only the parameters (content/models/imports/wargreymon-picks.json), no
poses.

- The poor-condition idle is Leomon's, retargeted onto this rig: chest and head turn in the world as Leomon's do, the
  pelvis moves as his (scaled to this rig's height), the arms hang where his hang and both feet stay planted (two-bone
  IK). The overlay writes it before the size pass (wargreymon_gait.build).
- The run and the battle walk are Myotismon's gait on this rig's longer legs: its upper body turns as his, each foot
  is planted on its own stance ticks and swings on his foot's path in between. They are written after the size pass
  (sizes.json "clips"), which would otherwise retime them.
- The run and the idle are then cleaned up on this rig's own geometry (wargreymon_polish.py): the shin plates turned to face
  along the legs, and the loincloth and side plates kept out of them.
- In the run the feet then take the pitch curve of Agumon's run, the claws may dip below the ground line as his do.
"""
import copy
import functools
import json
import math
from pathlib import Path

import animsheet
import legik
import mmd
import motionstorage
import retarget
from tools.models.field_animations import wargreymon_polish

ROOT = Path(__file__).resolve().parents[3]
RECIPE = ROOT / 'content/models/imports/wargreymon-picks.json'

# WarGreymon's bones
PELVIS, CHEST, NECK, HEAD, HELMET = 1, 2, 3, 4, 5
CLOTH, TASSET_L, TASSET_R, PLATES = 16, 17, 18, (19, 20)
LEGS = ((13, 14, 15), (10, 11, 12))                 # (thigh, shin, foot), in the order of the donor's legs below
FEET = (12, 15)
POOR_SLOTS = (1, 14, 18)
RUN = 4


@functools.lru_cache(maxsize=None)
def recipe():
    return json.loads(RECIPE.read_text())


# ------------------------------------------------------------------ small vector helpers
def _sub(a, b): return [x - y for x, y in zip(a, b)]
def _add(a, b): return [x + y for x, y in zip(a, b)]
def _scale(a, k): return [x * k for x in a]
def _dot(a, b): return sum(x * y for x, y in zip(a, b))
def _length(a): return math.sqrt(_dot(a, a))
def _unit(a): return _scale(a, 1 / _length(a))
def _apply(R, v): return [_dot(R[i], v) for i in range(3)]
def _smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def _pitch(degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def _roll(degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def _axis(n, degrees):
    return retarget.from_axis_angle(_unit(n), math.radians(degrees))


def _slerp(Ra, Rb, u):
    qa, qb = mmd.quat(*mmd.matrix_euler(Ra)), mmd.quat(*mmd.matrix_euler(Rb))
    if _dot(qa, qb) < 0:
        qb = [-x for x in qb]
    return mmd.quat_matrix(mmd._slerp(qa, qb, u))


class Rig:
    """A species' model with its skeleton: clips and posed geometry."""

    def __init__(self, data, skeleton, sid):
        if sid > 255:                                   # an imported species is not in the executable
            mmd.exe().add_type(sid, skeleton)
        self.data = data
        self.skeleton, self.nb = skeleton, len(skeleton)
        self.model = mmd.MMD.parse(data, self.nb)
        self.model.type = sid

    def clip(self, slot):
        return animsheet.slot_frames(self.model, self.nb, slot)[0]

    def verts(self, bone):
        return [list(v[:3]) for v in self.model.tmd.obj_verts(self.skeleton[bone][0])]

    def matrices(self, pose):
        """World matrix of every bone with the entity at the origin."""
        still = [list(v) for v in pose]
        still[0] = [4096] * 3 + [0] * 6
        return mmd.bone_matrices(self.model, still)

    def rots(self, pose):
        return retarget.world_rots(self.skeleton, pose)

    def positions(self, pose):
        return retarget.world_pos(self.skeleton, pose)


def donor(name):
    """A native Digimon of the player's disc."""
    import species
    sid = recipe()['donors'][name]
    originals = species.originals()
    skeleton = mmd.exe().skeleton[sid]
    return Rig(Path(originals.model_path(sid)).read_bytes(), skeleton, sid)


class Poser:
    """One pose of the target rig, set bone by bone in world rotations."""

    def __init__(self, rig, idle, pose, hints):
        self.rig, self.idle, self.pose, self.hints, self.cache = rig, idle, pose, hints, {}

    def world(self, bone):
        if bone not in self.cache:
            parent = self.rig.skeleton[bone][1]
            local = mmd.rot_matrix(*self.pose[bone][3:6])
            self.cache[bone] = retarget.m3mul(self.world(parent), local) if parent >= 0 else local
        return self.cache[bone]

    def set(self, bone, world):
        parent = self.rig.skeleton[bone][1]
        local = retarget.m3mul(retarget.m3t(self.world(parent)), world)
        euler = mmd.matrix_euler(local, self.hints.get(bone, self.idle[bone][3:6]))
        self.hints[bone] = euler
        self.pose[bone][3:6] = list(euler)
        self.cache.clear()

    def leg(self, leg, rest, ankle, pole, bases):
        """Thigh and shin solved so that the foot's joint is at `ankle`, each swung from its base rotation."""
        thigh, shin, foot = leg
        hip = self.rig.positions(self.pose)[thigh]
        upper, lower = _length(rest[shin][6:9]), _length(rest[foot][6:9])
        knee, end = legik.solve(hip, ankle, upper, lower, pole)
        for bone, child, base, chord in ((thigh, shin, bases[0], _sub(knee, hip)),
                                         (shin, foot, bases[1], _sub(end, knee))):
            self.set(bone, retarget.m3mul(retarget.swing(_apply(base, rest[child][6:9]), chord), base))


def springs(poses, rest, travel, par):
    """The loincloth and the side plates follow the thighs through a damped spring shaken by the pelvis."""
    ticks = len(poses)
    pivots, pelvis = [], []
    for t, ps in enumerate(poses):
        positions = ps.rig.positions(ps.pose)
        pelvis.append(ps.world(PELVIS))
        pivots.append({b: _add(positions[b], [0, 0, travel * t]) for b in (CLOTH, TASSET_L, TASSET_R)})

    def swing(pose, thigh):
        d = _apply(mmd.rot_matrix(*pose[thigh][3:6]), [0, 1, 0])
        return math.degrees(math.atan2(-d[2], d[1]))
    lift = {plate: [swing(ps.pose, thigh) - swing(rest, thigh) for ps in poses]
            for plate, thigh in ((TASSET_L, 10), (TASSET_R, 13))}
    lift[CLOTH] = [max(0.0, lift[TASSET_L][t], lift[TASSET_R][t]) for t in range(ticks)]
    w, z, steps = par['rate'], par['damping'], 8
    angles = {}
    for plate in (CLOTH, TASSET_L, TASSET_R):
        accel = []
        for t in range(ticks):
            a = _sub(_add(pivots[(t + 1) % ticks][plate], pivots[(t - 1) % ticks][plate]), _scale(pivots[t][plate], 2))
            accel.append(_apply(retarget.m3t(pelvis[t]), a))
        th = ph = vth = vph = 0.0
        for _ in range(par['cycles']):
            out = []
            for t in range(ticks):
                target = (-par['cloth'] * lift[plate][t] - par['cloth_rest']) if plate == CLOTH else \
                    -par['plate'] * lift[plate][t]
                ax, _ay, az = accel[t]
                for _ in range(steps):
                    dt = 1.0 / steps
                    fth = -w * w * (th - target) - 2 * z * w * vth - par['push'] * az * 57.3
                    fph = -w * w * ph - 2 * z * w * vph + par['sway'] * ax * 57.3
                    vth += fth * dt
                    vph += fph * dt
                    th += vth * dt
                    ph += vph * dt
                out.append((th, ph))
        angles[plate] = out
    for t, ps in enumerate(poses):
        for plate in (CLOTH, TASSET_L, TASSET_R):
            th, ph = angles[plate][t]
            turn = retarget.m3mul(_roll(ph), retarget.m3mul(_pitch(th), mmd.rot_matrix(*rest[plate][3:6])))
            ps.set(plate, retarget.m3mul(pelvis[t], turn))


# ------------------------------------------------------------------ poor-condition idle
def _principal(rig, pose, bone):
    """The long axis of a bone's mesh in the given pose, pointing down."""
    m = rig.matrices(pose)[bone]
    points = [[_dot(m[i][:3], v) + m[i][3] for i in range(3)] for v in rig.verts(bone)]
    mean = [sum(p[i] for p in points) / len(points) for i in range(3)]
    cov = [[sum((p[i] - mean[i]) * (p[j] - mean[j]) for p in points) for j in range(3)] for i in range(3)]
    axis = [0.3, 1.0, 0.2]
    for _ in range(200):
        axis = _unit(_apply(cov, axis))
    return axis if axis[1] >= 0 else _scale(axis, -1)


def poor_idle(rig):
    """[pose of every bone per tick] of the poor-condition idle, retargeted from Leomon."""
    cfg = recipe()['poor_idle']
    source = donor(cfg['donor'])
    clip, reference = source.clip(cfg['slot']), source.clip(0)[0]
    ticks = len(clip) - 1 if not cfg.get('ticks') else cfg['ticks']
    frames = resample(clip, ticks)[:ticks]
    rest = rig.clip(0)[0]
    rest[0] = [4096] * 3 + [0] * 6
    rest_rots, rest_pos = rig.rots(rest), rig.positions(rest)
    source_rots, reference_rots = [source.rots(f) for f in frames], source.rots(reference)

    def delta(t, bone):
        return retarget.m3mul(source_rots[t][bone], retarget.m3t(reference_rots[bone]))

    def direction(pose, a, b):
        positions = source.positions(pose)
        return _unit(_sub(positions[b], positions[a]))
    positions = rest_pos
    axes = {6: _unit(_sub(positions[7], positions[6])), 8: _unit(_sub(positions[9], positions[8])),
            7: _principal(rig, rest, 7), 9: _principal(rig, rest, 9)}
    # WarGreymon's arm bone <- the donor's bone, and the donor's segment whose direction it copies
    arms = {6: (8, 9), 7: (9, 10), 8: (5, 6), 9: (6, 7)}
    ratio = rest[PELVIS][7] / reference[1][7]
    hints, poses = {}, []
    for t in range(ticks):
        pose = [list(v) for v in rest]
        for k in range(3):
            pose[PELVIS][6 + k] = rest[PELVIS][6 + k] + ratio * (frames[t][1][6 + k] - reference[1][6 + k])
        pose[PELVIS][7] -= cfg.get('raise', 0)
        ps = Poser(rig, rest, pose, hints)
        for bone, source_bone, weight in ((CHEST, 2, 1.0), (NECK, 3, 1.0), (HEAD, 4, 0.5), (HELMET, 4, 1.0)):
            turn = delta(t, source_bone)
            if weight != 1:
                turn = retarget.scale_rot(turn, weight)
            ps.set(bone, retarget.m3mul(turn, rest_rots[bone]))
        for bone, (a, b) in arms.items():
            axis = axes[bone]
            z = axis[2] + direction(frames[t], a, b)[2] - direction(reference, a, b)[2]
            x = axis[0] * cfg.get('arm_splay', 1)
            goal = [x, math.sqrt(max(1e-6, 1 - x * x - z * z)), z]
            ps.set(bone, retarget.m3mul(retarget.swing(axis, goal), rest_rots[bone]))
        for bone in PLATES:
            turn = retarget.scale_rot(delta(t, 2), cfg['back_plates'])
            ps.set(bone, retarget.m3mul(turn, rest_rots[bone]))
        for leg in LEGS[::-1]:
            thigh, shin, foot = leg
            ankle = _sub(rest_pos[foot], [0, 0, cfg.get('foot_forward', 0)])
            ps.leg(leg, rest, ankle, _sub(rest_pos[shin], rest_pos[thigh]),
                   (rest_rots[thigh], rest_rots[shin]))
            ps.set(foot, rest_rots[foot])
        poses.append(ps)
    springs(poses, rest, 0.0, cfg['springs'])
    return [ps.pose for ps in poses]


def resample(frames, ticks):
    """A closed loop (first tick again at the end) at another length."""
    length = len(frames) - 1
    if ticks == length:
        return [[list(v) for v in f] for f in frames]
    out = []
    for t in range(ticks + 1):
        x = t * length / ticks
        i = min(int(x), length - 1)
        u = x - i
        pose = []
        for b, (a, c) in enumerate(zip(frames[i], frames[i + 1])):
            v = [a[k] + (c[k] - a[k]) * u for k in range(9)]
            if b > 0:
                Ra, Rb = mmd.rot_matrix(*a[3:6]), mmd.rot_matrix(*c[3:6])
                v[3:6] = list(mmd.matrix_euler(_slerp(Ra, Rb, u), a[3:6]))
            pose.append(v)
        out.append(pose)
    return out


# ------------------------------------------------------------------ run and battle walk
def gait(rig, name):
    """[pose of every bone per tick] of a gait retargeted from the donor's clip of the same slot."""
    cfg = recipe()[name]
    par = dict(recipe()['gait'], **cfg.get('gait', {}))
    source = donor(par['donor'])
    original = source.clip(cfg['slot'])[:cfg['donor_ticks'] + 1]
    donor_ticks, ticks = cfg['donor_ticks'], cfg['ticks']
    clip = resample(original, ticks)[:ticks]
    rest = rig.clip(0)[0]
    travel = cfg['travel'] / ticks                                          # this rig's ground per tick
    donor_travel = -(original[donor_ticks][0][8] - original[0][0][8]) / ticks
    k = travel / donor_travel
    rots = [source.rots(f) for f in clip]
    positions = [source.positions(f) for f in clip]
    matrices = [mmd.bone_matrices(source.model, f) for f in clip]
    sole, ankle_to_sole, toe = par['donor_sole'], par['sole'], par['toe_tip']
    pelvis = par['donor_pelvis']

    legs = []
    for leg, legcfg in zip(LEGS, cfg['legs']):
        stance, middle = legcfg['stance'], legcfg['middle']
        if ticks != donor_ticks:
            stance = [t for t in range(ticks)
                      if min(min(abs(t * donor_ticks / ticks - q), donor_ticks - abs(t * donor_ticks / ticks - q))
                             for q in stance) <= 0.5]
            # the block starts at its first tick
            first = next(i for i, t in enumerate(stance) if (t - 1) % ticks not in stance)
            stance = stance[first:] + stance[:first]
            middle = round(middle * ticks / donor_ticks) % ticks
        chain = legcfg['donor']
        foot = chain[2]

        def unwrap(t, stance=stance):
            return t + ticks if stance[0] > stance[-1] and t <= stance[-1] else t
        path = []
        for t in range(ticks):
            m = matrices[t][foot]
            point = [m[r][0] * sole[0] + m[r][1] * sole[1] + m[r][2] * sole[2] + m[r][3] for r in range(3)]
            path.append([point[0] - positions[t][chain[0]][0], 0, k * (point[2] + donor_travel * t)])
        legs.append(dict(w=leg, m=chain, stance=stance, unwrap=unwrap, mid_rot=rots[middle][foot],
                         z=sum(-travel * unwrap(u) + path[u][2] for u in stance) / len(stance),
                         x=sum(path[u][0] for u in stance) / len(stance)))

    height = sum(positions[t][pelvis][1] for t in range(ticks)) / ticks
    advance = [positions[t][pelvis][2] + donor_travel * t for t in range(ticks)]
    centre = sum(advance) / ticks
    soles = {foot: rig.verts(foot) for foot in FEET}

    def lowest(R, ankle, foot):
        return max(_apply(R, v)[1] for v in soles[foot]) + ankle[1]

    hints, poses, planted = {}, [], {}
    for t in range(ticks):                                  # upper body, hips and the planted feet
        pose = [list(v) for v in rest]
        pose[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, -travel * t]
        pose[PELVIS][6] = rest[PELVIS][6] + positions[t][pelvis][0] * 0.9
        pose[PELVIS][7] = rest[PELVIS][7] + par['bounce'] * (positions[t][pelvis][1] - height)
        pose[PELVIS][8] = rest[PELVIS][8] + k * (advance[t] - centre)
        ps = Poser(rig, rest, pose, hints)
        R = rots[t]
        upper = {1: R[18], 2: R[2], 3: _slerp(R[2], R[3], 0.5), 4: R[3], 8: R[10], 9: R[11], 6: R[14], 7: R[15]}
        for bone in (1, 2, 3, 4, 6, 7, 8, 9):
            ps.set(bone, upper[bone])
        hips = rig.positions(ps.pose)
        for li, leg in enumerate(legs):
            if t not in leg['stance']:
                continue
            stance = leg['stance']
            i = stance.index(t)
            point = [hips[leg['w'][0]][0] + leg['x'], 0.0, leg['z'] + travel * leg['unwrap'](t) - travel * t]
            ankle = _sub(point, ankle_to_sole)
            tip = _add(ankle, toe)
            if cfg.get('roll_ticks'):                       # the heel lifts over the last ticks of the stance
                weights = cfg['roll_ticks']
                share = weights[i] if i < len(weights) else 0.0
            else:                                           # or over the last part of it
                share = max(0.0, min(1.0, (i - 0.55 * len(stance)) / (0.45 * len(stance) - 1)))
            turn = _pitch(par['toe_off'] * share)
            ankle = _sub(tip, _apply(turn, toe))
            low = lowest(turn, ankle, leg['w'][2])
            if low > 0:
                ankle[1] -= low
            planted[t, li] = (hips[leg['w'][0]], ankle, turn)
        poses.append(ps)

    for t in range(ticks):                                  # the swinging feet, and both legs solved
        ps = poses[t]
        R = rots[t]
        for li, leg in enumerate(legs):
            thigh, shin, foot = leg['w']
            mh, mk, ma = leg['m']
            hip = rig.positions(ps.pose)[thigh]
            reach = _length(rest[shin][6:9]) + _length(rest[foot][6:9])

            def polar(tt):
                chord = _sub(positions[tt][ma], positions[tt][mh])
                share = _length(chord) / par['donor_leg']
                return _scale(_unit(chord), min(1.0, share * par['extension']) * reach)
            if (t, li) in planted:
                _, ankle, turn = planted[t, li]
            else:
                lift, land = leg['stance'][-1], leg['stance'][0]
                u = ((t - lift) % ticks) / ((land - lift) % ticks)

                def offset(tt):
                    hip_tt, ankle_tt, _turn = planted[tt, li]
                    return _sub(_sub(ankle_tt, hip_tt), polar(tt))
                ease = _add(_scale(offset(lift), 1 - _smooth(u)), _scale(offset(land), _smooth(u)))
                ankle = _add(_add(hip, polar(t)), ease)
                turn = retarget.scale_rot(retarget.m3mul(R[ma], retarget.m3t(leg['mid_rot'])), par['foot_turn'])
                axis, angle = retarget.axis_angle(turn)
                limit = math.radians(par['foot_turn_max'])
                if abs(angle) > limit:
                    turn = retarget.from_axis_angle(axis, math.copysign(limit, angle))
                middle = (t - lift) % ticks > 1 and (land - t) % ticks > 1
                clear = par['clearance'] if middle else 0
                low = lowest(turn, ankle, foot)
                if low > -clear:
                    ankle[1] -= low + clear
            chord = _unit(_sub(positions[t][ma], positions[t][mh]))
            knee = _sub(positions[t][mk], positions[t][mh])
            pole = _add(_sub(knee, _scale(chord, _dot(knee, chord))),
                        _scale(_apply(ps.world(PELVIS), [0, 0, -1]), par['knee_forward']))
            ps.leg(leg['w'], rest, ankle, pole, (R[mh], R[mk]))
            ps.set(foot, turn)
        shield = sum(clip[q][8][3] for q in range(ticks)) / ticks
        lean = (clip[t][8][3] - shield) * par['back_plates'] * 360 / 4096
        for bone in PLATES:
            ps.set(bone, retarget.m3mul(ps.world(CHEST), retarget.m3mul(_pitch(lean), mmd.rot_matrix(*rest[bone][3:6]))))
    springs(poses, rest, travel, dict(par['springs'], **cfg.get('springs', {})))
    out = [ps.pose for ps in poses]
    out.append([list(v) for v in out[0]])
    out[-1][0][8] = -travel * ticks
    return out


# ------------------------------------------------------------------ clean-up passes
def polished(rig, frames, plates=None):
    """A cycle's ticks (no closing one) after wargreymon_polish, rounded. `plates`: what the clip's own waist plates
    change in the recipe's, by bone."""
    out = [[list(v) for v in f] for f in frames]
    rest = rig.clip(0)[0]
    rest[0] = [4096] * 3 + [0] * 6
    par = recipe()['polish']
    par = dict(par, waist=dict(par['waist'], bones=plates or {}))
    wargreymon_polish.polish(rig, out, rest, par)
    return [[[round(x) for x in v] if b else list(v) for b, v in enumerate(f)] for f in out]


# ------------------------------------------------------------------ the run's feet
def _runs(mask):
    """(first, last) tick of every block of true values of a cyclic mask."""
    n = len(mask)
    if all(mask):
        return [(0, n - 1)]
    start = next(i for i in range(n) if not mask[i])
    out, t = [], 0
    while t < n:
        if mask[(start + t) % n]:
            end = t
            while end + 1 < n and mask[(start + end + 1) % n]:
                end += 1
            out.append(((start + t) % n, (start + end) % n))
            t = end + 1
        else:
            t += 1
    return out


def _longest(mask):
    n = len(mask)
    return max(_runs(mask), key=lambda r: (r[1] - r[0]) % n + 1)


def _foot_curve(rig, frames, ticks, bone):
    """Per tick: the foot's pitch (degrees, toes up positive), the height of its lowest point and its world matrix."""
    verts = rig.verts(bone)
    forward = _unit([sum(v[i] for v in verts) / len(verts) for i in range(3)])
    pitch, low, mats = [], [], []
    for t in range(ticks):
        m = rig.matrices(frames[t])[bone]
        R = [row[:3] for row in m[:3]]
        f = _apply(R, forward)
        pitch.append(math.degrees(math.asin(-f[1] / _length(f))))
        low.append(-(max(_dot(R[1], v) for v in verts) + m[1][3]))
        mats.append(R)
    return pitch, low, mats, forward, verts


def _planted(low, threshold=4.0):
    n = len(low)
    mask = [x <= threshold for x in low]
    for t in range(n):
        if not mask[t] and low[t] <= 10.0 and mask[(t - 1) % n] and mask[(t + 1) % n]:
            mask[t] = True
    return mask


def _cycle(values, x):
    n = len(values)
    i = int(math.floor(x)) % n
    u = x - math.floor(x)
    return values[i] * (1 - u) + values[(i + 1) % n] * u


def _donor_flat(source, cfg):
    """The pitch at which the donor's soles rest: the most common one over its walks and run while on the floor."""
    values = []
    for slot in cfg['flat_slots']:
        frames = source.clip(slot)
        n = len(frames) - 1
        for bone in cfg['donor_feet']:
            pitch, low, *_ = _foot_curve(source, frames, n, bone)
            values += [pitch[t] for t in range(n) if -3.0 <= low[t] <= 2.0 and abs(pitch[(t + 1) % n] - pitch[t]) < 3
                       and abs(pitch[t] - pitch[(t - 1) % n]) < 3]
    edges = [-90 + 2 * i for i in range(91)]
    counts = [sum(1 for v in values if a <= v < b or (b == 90 and v == 90)) for a, b in zip(edges, edges[1:])]
    k = counts.index(max(counts))
    inside = [v for v in values if edges[k] <= v < edges[k + 1]]
    return sum(inside) / len(inside)


def feet(rig, frames):
    """The run's foot bones pitched along the donor's own run curve, its four landmarks (start and end of the flat
    plant, deepest toe-down, heel strike) warped onto this rig's planted ticks. No floor limit: like Agumon's, the claw tips dip below the ground
    line while the foot swings toe-down; only the flat-planted ticks keep the clip's own pitch."""
    cfg = recipe()['feet']
    source = donor(cfg['donor'])
    clip = source.clip(RUN)
    donor_ticks, ticks = len(clip) - 1, len(frames) - 1
    flat = _donor_flat(source, cfg)
    out = [[list(v) for v in f] for f in frames]
    for bone, donor_bone in zip(FEET, cfg['donor_feet']):
        curve = _foot_curve(source, clip, donor_ticks, donor_bone)[0]
        z = [source.matrices(clip[t])[donor_bone][2][3] + clip[t][0][8] for t in range(donor_ticks + 1)]
        still = [abs(z[t + 1] - z[t]) <= 0.55 * max(abs(clip[t + 1][0][8] - clip[t][0][8]), 1e-6)
                 for t in range(donor_ticks)]
        for t in range(donor_ticks):
            if not still[t] and still[(t - 1) % donor_ticks] and still[(t + 1) % donor_ticks]:
                still[t] = True
        a, b = _longest(still)
        n = donor_ticks
        swing = [(b + 1 + i) % n for i in range(n - ((b - a) % n + 1))]
        c = min(swing, key=lambda i: curve[i])
        d = max(swing, key=lambda i: curve[i])

        pitch, low, mats, forward, verts = _foot_curve(rig, frames, ticks, bone)
        resting = sorted(pitch[t] for t in range(ticks) if low[t] <= 2.0 and abs(pitch[(t + 1) % ticks] - pitch[t]) < 1
                         and abs(pitch[t] - pitch[(t - 1) % ticks]) < 1) or sorted(pitch)
        level = (resting[(len(resting) - 1) // 2] + resting[len(resting) // 2]) / 2
        lowest_tick = max(range(ticks), key=lambda t: rig.matrices(frames[t])[bone][1][3])
        lateral = _apply(retarget.m3t(mats[lowest_tick]), [1.0, 0, 0])

        def pitched(R):
            f = _apply(R, forward)
            return math.degrees(math.asin(-f[1] / _length(f)))
        sign = 1.0 if pitched(retarget.m3mul(mats[0], _axis(lateral, 5))) > pitched(mats[0]) else -1.0
        planted = _planted(low)

        def height(t, angle):
            R = retarget.m3mul(mats[t], _axis(lateral, sign * (angle - pitch[t])))
            origin = rig.matrices(frames[t])[bone][1][3]
            return -(max(_dot(R[1], v) for v in verts) + origin)
        on_floor = [planted[t] and -0.5 <= height(t, level) <= 3.0 for t in range(ticks)]
        if str(bone) in cfg['plant']:                                       # the ticks the sole lies flat, as set
            start, end = cfg['plant'][str(bone)]
            on_floor = [(t - start) % ticks <= (end - start) % ticks for t in range(ticks)]
        else:
            start, end = _longest(on_floor)
        span = (a - b) % n or n                                             # the donor's swing
        fc, fd = ((c - b) % n) / span, ((d - b) % n) / span
        air = (start - end) % ticks or ticks
        lift = start + (end - start) % ticks
        target_marks = [start, lift, lift + fc * air, lift + fd * air, start + ticks]
        first = a + (b - a) % n
        source_marks = [a, first, first + fc * span, first + fd * span, a + n]
        for t in range(ticks):
            tt = start + (t - start) % ticks
            for i in range(4):
                if tt <= target_marks[i + 1] + 1e-9:
                    u = (tt - target_marks[i]) / max(target_marks[i + 1] - target_marks[i], 1e-9)
                    position = (source_marks[i] + u * (source_marks[i + 1] - source_marks[i])) % n
                    break
            angle = level + (_cycle(curve, position) - flat)
            if on_floor[t]:
                angle = pitch[t]                                            # the sole lies on the floor: its own pitch
            turned = retarget.m3mul(mats[t], _axis(lateral, sign * (angle - pitch[t])))
            parent = rig.matrices(frames[t])[rig.skeleton[bone][1]]
            local = retarget.m3mul(retarget.m3t([row[:3] for row in parent[:3]]), turned)
            hint = frames[t - 1][bone][3:6] if t else frames[t][bone][3:6]
            out[t][bone][3:6] = [round(x) for x in mmd.matrix_euler(local, hint)]
    out[ticks] = [list(v) for v in out[0]]
    out[ticks][0] = list(frames[ticks][0])
    return out


def fitted(rig, closed, slot, tolerance):
    """A gait's ticks (closing one included) as the game stores them: encoded within `tolerance` and read back, which
    drops the tiny motions (a pelvis sway of a few units) and straightens what is nearly straight."""
    model = mmd.MMD.parse(rig.data, rig.nb)
    model.type = rig.model.type
    rest, loop, _events = animsheet.slot_frames(model, rig.nb, slot)
    frames = [[[round(x) for x in v] for v in f] for f in closed]
    mmd.close_loop(frames, 0)
    program = model.anims.table[slot]
    model.anims.anims[program] = mmd.encode_anim(frames, rig.nb, loop, [], tol=tolerance, repeats=False)
    out = animsheet.slot_frames(model, rig.nb, slot)[0]
    return [[list(v) for v in f] for f in out]


def authored(rig, name):
    """The finished ticks (without the closing one) of gait `name`."""
    closed = gait(rig, name)
    if recipe()[name].get('fit'):
        closed = fitted(rig, closed, recipe()[name]['slot'], recipe()[name]['fit'])
    frames = polished(rig, closed[:-1], recipe()[name].get('plates')) if recipe()[name]['clean'] else \
        [[[round(x) for x in v] if b else list(v) for b, v in enumerate(f)] for f in closed[:-1]]
    if name == 'run':                                   # the feet pass wants the closing tick, at its own root
        frames.append([list(v) for v in frames[0]])
        frames[-1][0] = list(closed[-1][0])
        return feet(rig, frames)[:-1]
    return frames


def apply(data, skeleton, sid):
    """The sized model with the run and the battle walk replaced; each keeps its slot's own footstep sound."""
    rig = Rig(data, skeleton, sid)
    nb = rig.nb
    clips = {name: authored(rig, name) for name in ('run', 'battle_walk')}
    model = mmd.MMD.parse(data, nb)
    model.type = sid
    for name, ticks in clips.items():
        cfg = recipe()[name]
        slot = cfg['slot']
        program = model.anims.table[slot]
        if [s for s, i in enumerate(model.anims.table) if i == program] != [slot]:
            raise ValueError(f'WarGreymon: slot {slot} shares its program')
        rest, loop, events = animsheet.slot_frames(model, nb, slot)
        cue = next((c for _, kind, c in events if kind == 'sound'), None)
        frames = []
        for t in range(len(ticks) + 1):
            pose = [list(v) for v in rest[0]]
            pose[0][8] = round(-cfg['travel'] / len(ticks) * t)
            for bone in range(1, nb):
                pose[bone][3:9] = [round(v) for v in ticks[t % len(ticks)][bone][3:9]]
            frames.append(pose)
        mmd.close_loop(frames, 0)
        steps = [(k, 'sound', dict(cue)) for k in cfg['sounds']] if cue else []
        model.anims.anims[program] = mmd.encode_anim(frames, nb, loop, steps, tol=0, repeats=False)
    result = model.build()
    motionstorage.require(result, nb)
    return result


def write_poor_idle(data, skeleton, sid):
    """Slots 1, 14 and 18 (poor condition, sick or injured, tired: one shared program) replaced by the retargeted
    poor-condition idle; the pose's other channels are the slot's own first tick."""
    rig = Rig(data, skeleton, sid)
    nb = rig.nb
    cfg = recipe()['poor_idle']
    ticks = polished(rig, poor_idle(rig))
    model = mmd.MMD.parse(data, nb)
    model.type = sid
    rest, loop, _events = animsheet.slot_frames(model, nb, POOR_SLOTS[0])
    frames = []
    for tick in ticks:
        pose = [list(v) for v in rest[0]]
        for bone in range(1, nb):
            pose[bone][3:6] = tick[bone][3:6]
        pose[PELVIS][6:9] = tick[PELVIS][6:9]
        frames.append(pose)
    frames.append(copy.deepcopy(frames[0]))
    program = model.anims.table[POOR_SLOTS[0]]
    if [s for s, i in enumerate(model.anims.table) if i == program] != list(POOR_SLOTS):
        raise ValueError('WarGreymon: the poor-condition idle does not have exactly slots 1, 14 and 18')
    # Fitted within 6/4096 of a turn: an exact clip takes resident room from the surface split of
    # tools/models/mesh_stability.py, and the reviewed surface repair (mesh-cleanup.json) needs that split unchanged.
    model.anims.anims[program] = mmd.encode_anim(frames, nb, loop, [], tol=cfg['tolerance'], repeats=True)
    return model.build()
