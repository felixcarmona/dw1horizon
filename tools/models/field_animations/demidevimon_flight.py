"""DemiDevimon's own flight: a bat's wing beat in its field clips, a happy flutter for praise and a proper sleep.

DemiDevimon (236) is bound onto Birdramon's rig (`native-bindings.json`), so its field idle, walks and run played
Birdramon's stroke: the wings swung straight up over the head and back behind it, and the body bobbed 80 units. Its
own game flaps the other way (its battle idle, slot 0x21): the wings stay out at the sides, beat down and forward, and
come back up, with the sheet facing forward. These clips are written again on the bound rig in that manner, as the binding's `gait` stage (after
`demidevimon_wings.py` has held the seams, before the source game's battle clips are added):

- The wing beat: each wing turns at the shoulder (bones 6 and 9), down and a little forward on a quick power stroke,
  up and slightly back on a slower recovery, the whole sheet stood up at the shoulder (`PITCH`); the middle and tip pieces (7, 8 and 10, 11) hinge on their seams a little
  later than the shoulder, so the wing bends like a sheet of skin, and they cup down at the bottom of the stroke. The
  body rises with each downstroke and settles on the recovery, leans into the flight and rolls a little; the legs hang
  and trail, the feet a beat later than the thighs.
- Idle (0): a hover in place, two beats in 40 ticks, the second a little bigger, with a slow look around.
- Poor-condition idle (1, also 14 and 15 that share it): a weary hover, lower, one slow beat with the wings drooping.
- Walk (2), condition walk (3) and run (4): one, one and two beats per loop, leaning 10, 4 and 20 degrees; the tick
  counts and root travel (the field speed) are the bound clips'. A flap sound on every downstroke.
- Praise (11, one-shot; it also plays for favourite food and at the end of an evolution): a dip, then a hop up on three
  quick flaps with a happy wiggle, and back down to the idle's first pose. Its sounds (a flap and two cries) are kept.
- Asleep (9, one-shot; its last pose is held all night): two slowing beats while it sinks to the ground, it lands on its
  tucked feet with a small bounce, the wings fold down and forward around the body and the head bows.

Every clip keeps the wings' seams closed (`demidevimon_wings.hold`), and starts (and the loops and praise end) on the
idle's first pose. The other slots are not changed.
"""
import copy
import math

import animsheet
import mmd
import motioncyclelayer
from motiondiscidentity import changed_programs
from tools.models.field_animations import demidevimon_wings as W
from tools.models.field_animations.lillymon_flight import Rig

SPECIES = 236
BODY_ROOT, BODY = 1, 2
WINGS = ((1, (6, 7, 8)), (-1, (9, 10, 11)))     # (side: +1 is x > 0, shoulder / middle / tip)
LEGS = ((16, 18), (20, 22))                      # (thigh piece, foot piece)
SLOTS = (0, 1, 2, 3, 4, 9, 11)
TOLERANCE = 1                                    # encoding tolerance (1/4096 turn, units)
# The bound rest holds the wing sheet flat like a bird's, which shows edge-on in game (the wings looked bent); the source's
# own wings face forward. PITCH stands the sheet up at the shoulder; the elevation is remapped so the tips keep to the
# source's range instead of meeting over the head.
PITCH, UP_GAIN, UP_OFFSET = 65, .65, -38

# Field clips. n: ticks (None: the bound clip's), beats per loop, down: share of the beat the downstroke takes,
# up / amp: wing elevation centre and swing (degrees, + raises the wing), fwd: forward sweep at the bottom of the stroke,
# back: the wing's sweep forward from the bound rest (degrees, - is back), bend / cup: lag and cup of the outer pieces,
# bob / sink / lean / roll / glance: body (units, degrees), trail / dangle: legs (degrees), boost: the second beat's
# extra size, sound: a flap sound at each downstroke
FIELD = {
    0: dict(n=40, beats=2, down=.42, up=-4, amp=40, fwd=32, back=28, bend=18, cup=10, bob=7, sink=0, lean=3, roll=2,
            glance=10, trail=6, dangle=7, boost=.25, sound=False),
    1: dict(n=32, beats=1, down=.5, up=-6, amp=18, fwd=16, back=56, bend=12, cup=12, bob=5, sink=18, lean=7, roll=1.5,
            glance=3, trail=3, dangle=4, boost=0, sound=False),
    2: dict(n=None, beats=1, down=.42, up=-6, amp=42, fwd=32, back=28, bend=18, cup=10, bob=7, sink=0, lean=10, roll=2,
            glance=0, trail=14, dangle=8, boost=0, sound=True),
    3: dict(n=None, beats=1, down=.5, up=-8, amp=20, fwd=16, back=54, bend=12, cup=12, bob=5, sink=16, lean=4, roll=2.5,
            glance=0, trail=6, dangle=5, boost=0, sound=True),
    4: dict(n=None, beats=2, down=.42, up=-4, amp=36, fwd=26, back=28, bend=16, cup=8, bob=5, sink=0, lean=20, roll=1.5,
            glance=0, trail=26, dangle=6, boost=0, sound=True),
}
FLAP_SOUND = dict(op='sound', bank=1, note=15)


def stroke(p, down, lag=0.):
    """The wing beat at phase p (beats): 1 at the top, -1 at the bottom; a quick downstroke taking `down` of the beat
    and a slower recovery, both eased."""
    f = (p - lag) % 1.0
    u = .5 * f / down if f < down else .5 + .5 * (f - down) / (1 - down)
    return math.cos(2 * math.pi * u)


def swing(p, lag=0.):
    return math.sin(2 * math.pi * (p - lag))


def smooth(x):
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


def keyed(keys, t):
    """A channel eased between (tick, value) keys."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * smooth((t - t0) / (t1 - t0))
    return keys[-1][1]


def wing(rig, pose, side, bones, up, fwd, bend, tip):
    """Turn one wing: the middle and tip pieces `bend` and `tip` degrees about the front-back axis (the seams lie close
    to it; `hold` keeps them on the seam), then the whole wing from the shoulder: the sheet stood up to face forward,
    `up` degrees (elevation) and `fwd` forward."""
    shoulder, middle, end = bones
    rig.turn(pose, middle, z=-side * bend)
    rig.turn(pose, end, z=-side * tip)
    rig.turn(pose, shoulder, x=PITCH)
    rig.turn(pose, shoulder, z=-side * (UP_GAIN * up + UP_OFFSET))
    rig.turn(pose, shoulder, y=side * fwd)


class Pose:
    """Builds poses on the idle's first pose with the world-axis turns of `Rig` (x across, y down, z back)."""

    def __init__(self, model, sk, rest):
        self.rig, self.rest, self.sk = Rig(model, sk), rest, sk

    def make(self, root, lift, lean, roll, yaw, wings, legs, bow=0.):
        """wings: per side (up, fwd, bend, tip); legs: per leg (thigh x, foot x)."""
        pose = copy.deepcopy(self.rest)
        if root is not None:
            pose[0] = list(root)
        pose[BODY_ROOT][7] = round(self.rest[BODY_ROOT][7] - lift)
        self.rig.turn(pose, BODY_ROOT, x=lean, y=yaw, z=roll)
        if bow:
            self.rig.turn(pose, BODY, x=bow)
        for (side, bones), w in zip(WINGS, wings):
            wing(self.rig, pose, side, bones, *w)
        for (thigh, foot), (a, b) in zip(LEGS, legs):
            self.rig.turn(pose, thigh, x=a)
            self.rig.turn(pose, foot, x=b)
        return pose


def flight(c, p, u, gain=1.):
    """The channels of a flight clip at beat phase p and loop fraction u: wings [(up, fwd, bend, tip)] per side, body
    lift / lean / roll / yaw and legs [(thigh, foot)]. `gain` scales the stroke (1 at the top of the beat for any gain)."""
    d = c['down']
    S = lambda lag=0.: stroke(p, d, lag)  # noqa: E731
    size = gain * (1 + c['boost'] * max(0., -math.cos(2 * math.pi * u)))   # the idle's second beat a little bigger
    wings = []
    for k, (side, _) in enumerate(WINGS):
        lag = .015 * k                                   # the left wing a hair behind the right
        s0, s1, s2 = S(lag), S(lag + .07), S(lag + .13)
        up = c['up'] + c['amp'] + c['amp'] * size * (s0 - 1)
        fwd = c['back'] + c['fwd'] * size * (1 - S(lag + .04)) / 2
        bend = size * (c['bend'] * (s1 - s0) - c['cup'] * (1 - s1) / 2)
        tip = size * (c['bend'] * (s2 - s1) - c['cup'] * (1 - s2) / 2)
        wings.append((up, fwd, bend, tip))
    return dict(
        wings=wings,
        lift=-c['sink'] - c['bob'] * gain * S(.12),      # rises after each downstroke
        lean=c['lean'] - 2.5 * gain * S(.06),            # pitches into the downstroke
        roll=c['roll'] * swing(u, .1),
        yaw=c['glance'] * (.7 * swing(u, .2) + .3 * swing(2 * u, .1)),
        legs=[(c['trail'] + c['dangle'] * swing(p, .18 + .05 * k), .6 * c['trail'] + c['dangle'] * swing(p, .30 + .05 * k))
              for k in range(2)])


def make(P, root, f, bow=0.):
    return P.make(root, f['lift'], f['lean'], f['roll'], f['yaw'], f['wings'], f['legs'], bow=bow)


def field_pose(P, c, t, n, root):
    return make(P, root, flight(c, c['beats'] * t / n, t / n))


def flap_ticks(c, n):
    """The tick each downstroke begins (the stroke's top), for the flap sound."""
    return [round(b * n / c['beats']) for b in range(c['beats'])]


PRAISE_TICKS = 31


def praise(P, t):
    """Praise: a dip with the wings raised high, a hop up on three quick, bigger flaps with a happy wiggle, and down
    again onto the idle's first pose."""
    n = PRAISE_TICKS
    beat = keyed([(0, 0), (5, 0), (23, 3), (n, 3)], t)           # three flaps between ticks 5 and 23
    energy = keyed([(0, 0), (4, 1), (23, 1), (28, 0), (n, 0)], t)
    f = flight(FIELD[0], beat, 0., gain=1 + .35 * energy)
    raised = keyed([(0, 0), (4, 22), (7, 4), (n, 0)], t)
    f['wings'] = [(up + raised, fwd, bend, tip) for up, fwd, bend, tip in f['wings']]
    f['lift'] += keyed([(0, 0), (4, -10), (10, 34), (16, 48), (22, 40), (27, 4), (29, -3), (n, 0)], t)
    wiggle = keyed([(0, 0), (9, 0), (12, 1), (23, 1), (28, 0), (n, 0)], t)
    f['roll'] += 12 * wiggle * swing((t - 9) / 7)
    f['yaw'] += 9 * wiggle * swing((t - 9) / 14)
    f['lean'] += keyed([(0, 0), (4, 8), (10, -10), (22, -7), (28, 2), (n, 0)], t)
    kick = keyed([(0, 0), (4, -10), (9, 16), (14, -12), (19, 12), (24, -6), (28, 0), (n, 0)], t)
    f['legs'] = [(a + kick, b + .6 * kick) if k == 0 else (a - kick, b - .6 * kick) for k, (a, b) in enumerate(f['legs'])]
    return make(P, None, f)


SLEEP_TICKS = 44
FOLDED = (-50, 74, -34, -40)      # the wing wrapped down and forward around the body: (up, fwd, bend, tip)
TUCKED = (-58, 40)                # the legs folded under the body: (thigh, foot)


def sleep(P, t, drop):
    """Asleep, one-shot: two slowing beats while it sinks `drop` units to the floor, a landing on tucked feet with a
    small bounce, the wings folding down and forward around the body, the head bowing."""
    n = SLEEP_TICKS
    beat = keyed([(0, 0), (24, 2), (n, 2)], t)               # two beats, slowing (eased)
    f = flight(FIELD[0], beat, 0., gain=keyed([(0, 1), (14, .8), (24, .3), (n, .3)], t))
    fold = keyed([(0, 0), (20, 0), (33, 1.06), (38, .98), (42, 1), (n, 1)], t)
    f['wings'] = [tuple((1 - fold) * a + fold * b for a, b in zip(w, FOLDED)) for w in f['wings']]
    tuck = keyed([(0, 0), (14, 0), (26, 1), (n, 1)], t)
    f['legs'] = [tuple((1 - tuck) * a + tuck * b for a, b in zip(leg, TUCKED)) for leg in f['legs']]
    sink = keyed([(0, 0), (10, .2), (22, .9), (26, 1.03), (30, .98), (34, 1), (n, 1)], t)
    f['lift'] = (1 - sink) * f['lift'] - sink * drop
    f['lean'] = keyed([(0, f['lean']), (18, 4), (26, 0), (n, 0)], t)
    bow = keyed([(0, 0), (24, 0), (33, 14), (39, 11), (n, 12)], t)
    return make(P, None, f, bow=bow)


def lowest(model, sk, pose):
    p = [list(v) for v in pose]
    p[0] = [4096] * 3 + [0] * 6
    Ws = mmd.bone_matrices(model, p)
    low = None
    for b, (obj, _) in enumerate(sk):
        if obj < 0:
            continue
        M = Ws[b]
        for v in model.tmd.obj_verts(obj):
            y = M[1][0] * v[0] + M[1][1] * v[1] + M[1][2] * v[2] + M[1][3]
            low = y if low is None else max(low, y)
    return low                                           # y is down: the largest y is the lowest point


def author(model, sk):
    """[(slot, frames, loop, events)] for SLOTS, on `model` (parsed, type set) whose wings `hold` keeps on their seams."""
    nb = len(sk)
    rest = [list(v) for v in animsheet.slot_frames(model, nb, 0)[0][0]]
    rest[0] = [4096] * 3 + [0] * 6
    joints = W.seams(model, sk)
    additions = []

    def held(frames):
        history = {}
        for pose in frames:
            W.hold(sk, pose, joints, history)
        return frames

    for slot, c in FIELD.items():
        old, loop, _ = animsheet.slot_frames(model, nb, slot)
        n = c['n'] or len(old) - 1
        moving = c['n'] is None
        P = Pose(model, sk, rest)
        frames = [field_pose(P, c, t, n, old[t][0] if moving else rest[0]) for t in range(n + 1)]
        events = [(k, 'sound', dict(FLAP_SOUND, frame=k + 1)) for k in flap_ticks(c, n)] if c['sound'] else []
        additions.append((slot, held(frames), 0, events))
        if slot == 1:   # the sick and hungry idles share the poor-condition idle
            additions += [(s, copy.deepcopy(frames), 0, events) for s in (14, 15)]
    P = Pose(model, sk, rest)
    old_events = animsheet.slot_frames(model, nb, 11)[2]
    frames = [praise(P, t) for t in range(PRAISE_TICKS + 1)]
    additions.append((11, held(frames), None, [e for e in old_events if e[0] <= PRAISE_TICKS]))
    # the idle's lowest point over the floor (y is down, the floor is y = 0); tucked, the body's own bottom is the lowest
    P = Pose(model, sk, rest)
    landed = held([sleep(P, SLEEP_TICKS, 0)])[0]        # measured held: the seams move the wing parts
    drop = -lowest(model, sk, landed) - 2
    P = Pose(model, sk, rest)
    frames = [sleep(P, t, drop) for t in range(SLEEP_TICKS + 1)]
    additions.append((9, held(frames), None, [(26, 'sound', dict(op='sound', frame=27, bank=1, note=4))]))
    return additions


def build(data, sk):
    """`data` with SLOTS written again -> (bytes, report)."""
    mmd.exe().add_type(SPECIES, sk)
    model = mmd.MMD.parse(data, len(sk))
    model.type = SPECIES
    additions = author(model, sk)
    report = {str(slot): dict(ticks=len(frames) - 1, seams=round(W.worst_opening(sk, frames, W.seams(model, sk)), 1))
              for slot, frames, _, _ in additions}
    result = copy.deepcopy(model)
    for slot, frames, loop, events in additions:
        if loop is not None:
            mmd.close_loop(frames, loop)
        frames = [[[round(v) for v in bone] for bone in pose] for pose in frames]
        result.anims.table[slot] = len(result.anims.anims)
        result.anims.anims.append(mmd.encode_anim(frames, len(sk), loop, events, tol=TOLERANCE))
    for animation in result.anims.anims:
        animation.tail = b''
    result.anims.anims, result.anims.table = motioncyclelayer.share_identical_streams(result.anims.anims,
                                                                                    result.anims.table)
    output = result.build()
    assert result.tmd.build() == model.tmd.build()
    effective = mmd.MMD.parse(output, len(sk))
    effective.type = SPECIES
    assert sorted(set(changed_programs(model, effective))) == sorted(SLOTS + (14, 15)), changed_programs(model, effective)
    return output, report
