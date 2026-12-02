"""DarkTyrannomon's care clips and condition idle (slots 1, 5, 7-9, 11-18), planted on its feet, and its fire techniques.

The import took these clips from its donor's rig (HerculesKabuterimon, a flyer): in each of them the pelvis rises up to
about 200 units while the big outer limbs (bones 12-15 and 16-19, the arms with the long claws) hang down to the floor,
so the short centre limbs that are its feet (bones 6-8 and 9-11) leave the ground. In play the Digimon floats in its
poor-condition idle, hops up as it eats or is praised, and sleeps propped on its claws above the floor.

What changes, per slot:

  1, 14-19  the condition idles (poor condition, sick, hungry, toilet, sleepy, tired, unhappy; one shared program):
            authored like the field idle (`darktyrannomon_idle.py`: the same rig, feet planted bit for bit, arms swinging
            free on springs), but weary: slower and shallower breaths, the head and neck hung low, the tail dragged low,
            the arms hanging heavier and swinging less, a slow sigh in place of the roar.
  5, 7, 8, 10-13, 0x16, 0x1B, 0x22
            the gestures, eat, toilet, praise and joy, scold, refusal, the two training clips and the tired battle
            idle keep the import's timing, loops, events and upper body; the pelvis stays at the field idle's height and the feet are solved back onto their planted spots on every tick;
            where a claw would then go under the floor, the shoulder lifts the arm just enough (the lift is the
            per-tick need, widened and smoothed, so it eases in and out).
  9         asleep (one-shot, its last pose is held while it sleeps): the same planting for the first ticks, then the
            body settles down onto the floor (pelvis lowered, the feet folding under it by the same leg solve) with the
            head and arms resting, held to the end.

  0x2E-0x33, 0x38
            the fire techniques (Spit Fire, Prominence Beam, Heat Laser, Fire Tower, Red Inferno, Magma Bomb, Nightmare
            Syndromer) played the donor's flying dive: the body leapt and tipped head first. The breaths now play the
            model's roar with the jaw thrown open (the program of 0x37), Fire Tower and Magma Bomb its rise with the
            claws raised (the program of 0x35). Effect launch and hit do not depend on the clip.

Slots 0, 2-4 (field idle and gaits) and the other battle slots keep their programs. `--source` is the model with the
reviewed field idle and none of these changes (`SOURCE`).
"""
import copy
import hashlib
import math

import animsheet
import mmd
import motionstorage
import numeric as np
from tools.models.field_animations import darktyrannomon_idle as idle
from tools.models.field_animations.war_greymon import rotation, set_rotation

SPECIES = idle.SPECIES
NB = idle.NB
SOURCE = 'b961e6eb7938a4b1f43f7661435489637dd2313c65cd375d996470c437921fce'   # edit.py get 265 before this change
CONDITION = (1, 14, 15, 16, 17, 18, 19)
PLANTED = (5, 7, 8, 10, 11, 12, 13, 0x16, 0x1B, 0x22)
ASLEEP = 9
ARMS = ((12, (12, 13, 14, 15)), (16, (16, 17, 18, 19)))
CLEAR = 4.0                          # units a claw keeps above the floor
# Techniques that played the donor's flying dive (one 47-tick program): the breaths take the roar with the jaw thrown
# open (the clip 0x37 plays), the fire pillar and the bomb the rise with the claws raised (the clip 0x35 plays).
BREATH = (0x2E, 0x2F, 0x30, 0x32, 0x38)    # Spit Fire, Prominence Beam, Heat Laser, Red Inferno, Nightmare Syndromer
RAISE = (0x31, 0x33)                       # Fire Tower, Magma Bomb
ROAR, RISE = 0x37, 0x35


def arm_low(rig, f, bones):
    """Height of the lowest vertex of the given bones above the floor (positive = above)."""
    return rig.body.lowest(f, bones)


def plant(rig, f, hist, pelvis_y=None):
    """The pelvis at the stance height (or pelvis_y) and the feet solved onto their planted goals."""
    f[idle.PELVIS][7] = rig.rest[idle.PELVIS][7] if pelvis_y is None else round(pelvis_y)
    idle.solve_chains(rig, f, {}, {}, hist, idle.FEET)


def lift_need(rig, f, shoulder, bones):
    """Degrees of shoulder pitch (sign chosen so the claws rise) that keep the arm CLEAR above the floor."""
    if arm_low(rig, f, bones) >= CLEAR:
        return 0.0, 1
    base = list(f[shoulder][3:6])
    best = None
    for sign in (1, -1):
        for deg in range(1, 121):
            g = copy.deepcopy(f)
            set_rotation(g, shoulder, rotation([sign*deg, 0, 0]) @ np.array(mmd.rot_matrix(*base)), {})
            if arm_low(rig, g, bones) >= CLEAR:
                if best is None or deg < best[0]:
                    best = (deg, sign)
                break
    if best is None:
        raise ValueError(('arm cannot clear the floor', shoulder))
    return float(best[0]), best[1]


def ease(values, radius=5, circular=False):
    """Widen each need over +-radius ticks, then average over the same window: never under the need, eased in and out."""
    n = len(values)
    idx = (lambda i: i % n) if circular else (lambda i: min(max(i, 0), n - 1))
    wide = [max(values[idx(i + d)] for d in range(-radius, radius + 1)) for i in range(n)]
    w = [.5 + .5*math.cos(math.pi*d/(radius + 1)) for d in range(-radius, radius + 1)]
    return [sum(wide[idx(i + d)]*w[d + radius] for d in range(-radius, radius + 1))/sum(w) for i in range(n)]


def lift_arms(rig, frames, circular=False):
    """Lift each arm at the shoulder where its claws would go under the floor, eased; repeated until every tick clears."""
    for _ in range(10):
        done = True
        for shoulder, bones in ARMS:
            needs = [lift_need(rig, f, shoulder, bones) for f in frames]
            if not any(a for a, _ in needs):
                continue
            done = False
            sign = max(needs, key=lambda x: x[0])[1]
            amount = ease([a if s == sign else 0. for a, s in needs], circular=circular)
            for f, a in zip(frames, amount):
                if a > 0:
                    set_rotation(f, shoulder, rotation([sign*a, 0, 0]) @ np.array(mmd.rot_matrix(*f[shoulder][3:6])), {})
        if done:
            return frames
    raise ValueError(('arms still under the floor', [(sh, min(arm_low(rig, f, b) for f in frames)) for sh, b in ARMS]))


def replant(rig, frames, pelvis=None, circular=False):
    out = []
    hist = {}
    for t, f in enumerate(frames):
        g = copy.deepcopy(f)
        plant(rig, g, hist, None if pelvis is None else pelvis[t])
        out.append(g)
    return lift_arms(rig, out, circular)


def weary_signals(n):
    """The field idle's motions, tired: one slow breath a loop with a long sigh out, slow small glances."""
    T = range(n)
    th = [2*math.pi*t/n for t in T]
    breath = [math.sin(x - .4) + .25*math.sin(2*x - 1.0) for x in th]
    sigh = [idle.pulse(t, n, 70, 36) for t in T]
    glance = [.5*idle.pulse(t, n, 30, 50) - .35*idle.pulse(t, n, 86, 30) for t in T]
    shift = [.6*math.sin(x + .6) for x in th]
    F = idle.follow
    return dict(breath=breath, sigh=sigh, glance=glance, shift=shift,
                head_yaw=F([22*g for g in glance], 2.4, .55), neck_yaw=F([10*g for g in glance], 2.0, .6),
                head_nod=F([5*s - 2*b for s, b in zip(sigh, breath)], 2.2, .6),
                mouth=F([9*s for s in sigh], 2.2, .7),
                armR=F([math.sin(x) for x in th], 1.6, .6), armL=F([math.sin(x + 2.2) for x in th], 1.6, .6),
                handR=F([math.sin(x + 2.0) for x in th], 1.4, .5), handL=F([math.sin(x + 4.6) for x in th], 1.4, .5),
                tail=F([math.sin(x + 1.0) for x in th], 1.6, .6))


WEARY_TICKS = 120
HANG = 30            # degrees the head (bone 20) hangs lower than in the field idle
TAIL_DROOP = 6       # degrees the tail base hangs lower
ARM_DROP = 8         # degrees the shoulders hang lower (down and back) than in the field idle


def author_weary(rig, ticks=WEARY_TICKS):
    n = ticks
    sg = weary_signals(n)
    hist = {}
    stand = copy.deepcopy(rig.rest)
    idle.solve_chains(rig, stand, {}, {}, hist, idle.FEET)
    frames = []
    for t in range(n):
        f = copy.deepcopy(rig.rest)
        b, s, g, sh = sg['breath'][t], sg['sigh'][t], sg['glance'][t], sg['shift'][t]
        cx, cy, cz = rig.base[idle.CHEST]
        f[idle.CHEST][6:9] = [round(cx), round(cy - 1.0*b + 3*s), round(cz + .6*b)]
        idle.local_delta(rig, f, idle.CHEST, [-2.6*b + 5*s + 6, 1.4*g, 1.2*sh], hist)
        # the tail (bones 3, 4, 5: base, middle, tip) hangs lower and sways slowly, the tip trailing
        idle.set_world(rig, f, idle.NECK, rotation([TAIL_DROOP + 1.5*sg['tail'][t], 3*sg['tail'][t] + sg['neck_yaw'][t], 0])
                       @ rig.w0[idle.NECK, :3, :3], hist)
        idle.set_world(rig, f, idle.HEAD, rotation([TAIL_DROOP*1.4 + 2*sg['tail'][t], 5*sg['tail'][t], 0])
                       @ rig.w0[idle.HEAD, :3, :3], hist)
        idle.local_delta(rig, f, idle.JAW, [3*sg['tail'][t], 0, 0], hist)
        # the head (bone 20) hangs low, nods with the sigh and glances a little
        idle.local_delta(rig, f, idle.HEAD_TOP, [HANG + sg['head_nod'][t] - .8*b, sg['head_yaw'][t], 1.2*sh], hist)
        idle.local_delta(rig, f, idle.LOWER_JAW, [sg['mouth'][t], 0, 0], hist)
        for bone in idle.FEET_BONES:
            f[bone][3:9] = stand[bone][3:9]
        a = .55*idle.AMP
        for shb, el, hand, claw, arm, hnd, out in ((12, 13, 14, 15, sg['armL'][t], sg['handL'][t], 1),
                                                   (16, 17, 18, 19, sg['armR'][t], sg['handR'][t], -1)):
            idle.local_delta(rig, f, shb, [ARM_DROP + a*(-9 - 9*arm) + 2*s, out*a*3, 0], hist)
            idle.local_delta(rig, f, el, [a*(-10 - 8*hnd) + 3*s, 0, 0], hist)
            idle.local_delta(rig, f, hand, [a*10*hnd + 4, 0, 0], hist)
            idle.local_delta(rig, f, claw, [a*8*hnd + 3, 0, 0], hist)
        frames.append(f)
    frames.append(copy.deepcopy(frames[0]))
    return lift_arms(rig, frames, circular=True)


SETTLE = (14, 34)     # asleep: the ticks over which the body settles onto the floor
SINK = 100            # units the pelvis comes down when it lies


def asleep(rig, frames):
    n = len(frames)
    a, b = SETTLE
    pelvis = []
    y0 = rig.rest[idle.PELVIS][7]
    for t in range(n):
        u = min(max((t - a)/(b - a), 0), 1)
        u = u*u*(3 - 2*u)
        pelvis.append(y0 + SINK*u)
    return replant(rig, frames, pelvis)


def build(data, skeleton):
    if hashlib.sha256(data).hexdigest() != SOURCE or [s[1] for s in skeleton] != idle.PARENTS:
        raise ValueError("DarkTyrannomon's care clips are written over the model with the reviewed field idle")
    model, body, rig, _ = idle.make_model(data, skeleton)
    table = list(model.anims.table)
    added = {}

    def add(slots, anim):
        index = len(model.anims.anims)
        model.anims.anims.append(anim)
        for s in slots:
            model.anims.table[s] = index
        added[tuple(slots)] = index

    old = {s: animsheet.slot_frames(model, NB, s) for s in PLANTED + (ASLEEP, 1)}
    tex = [e for e in old[1][2] if e[1] == 'tex']
    add(CONDITION, idle.pack(author_weary(rig), [(0, 'tex', dict(tex[0][2]))]))
    for s in PLANTED:
        frames, loop, events = old[s]
        add((s,), mmd.encode_anim([[[int(round(x)) for x in bone] for bone in p]
                                   for p in replant(rig, frames, circular=loop == 0)], NB, loop_sample=loop,
                                  events=[(t, k, dict(v)) for t, k, v in events], tol=idle.TOLERANCE))
    frames, loop, events = old[ASLEEP]
    add((ASLEEP,), mmd.encode_anim([[[int(round(x)) for x in bone] for bone in p] for p in asleep(rig, frames)], NB,
                                   events=[(t, k, dict(v)) for t, k, v in events], tol=idle.TOLERANCE))
    for slots, leader in ((BREATH, ROAR), (RAISE, RISE)):
        for s in slots:
            model.anims.table[s] = table[leader]
    used = sorted({i for i in model.anims.table if i is not None})
    renumber = {o: i for i, o in enumerate(used)}
    model.anims.anims = [model.anims.anims[i] for i in used]
    model.anims.table = [None if i is None else renumber[i] for i in model.anims.table]
    result = model.build()
    changed = sorted(s for s in range(len(table)) if s in CONDITION + PLANTED + (ASLEEP,) + BREATH + RAISE)
    return result, dict(species=SPECIES, source_sha256=SOURCE, changed_slots=changed,
                        storage=motionstorage.require(result, NB))


def main():
    import argparse
    import json
    from pathlib import Path
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    rig = json.loads(Path('content/species/265-darktyrannomon.json').read_text())['model']['skeleton']
    data, report = build(Path(args.source).read_bytes(), rig)
    Path(args.out).write_bytes(data)
    print(args.out, len(data), 'B', report)


if __name__ == '__main__':
    main()
