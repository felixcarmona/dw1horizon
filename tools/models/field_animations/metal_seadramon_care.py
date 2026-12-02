#!/usr/bin/env python3
"""MetalSeadramon's sleep, and the techniques and training that played bird or backbend clips.

Runs on the import before the swim overlay (`metal_seadramon.py`), whose source pin is this tool's output:

- Sleep (slot 9, 76 ticks, one-shot: the last pose is held). The import's clip was the bird donor's: the head folded
  back into the body. Authored on MetalSeadramon's own skeleton after native Seadramon's sleep: it stretches up and
  yawns (the jaw opens, the head lifts), then lowers itself, the neck bending forward bone after bone until the head
  rests level on the floor in front, the tail settling a beat later with a slight curl, and it breathes slowly before
  it stills. The lowest point comes down from the idle's hover to the floor and never goes under it. The import's
  cue stays at tick 14 (the yawn).
- Giga Freeze (0x2F), Ice Statue (0x30), Hydro Cannon (0x32, the slot Ice Needle had) and Ocean Fury (0x3D, also the
  offense training clip) play the source game's low breath (the clip of Aurora Freeze, 0x2E: head forward, mouth
  open, tail raised) with their own sound cues, scaled to its length. They played the rear-up strike, whose head bends
  far back over the body (Giga Freeze, Ice Statue and Hydro Cannon), and the bird donor's take-off, which flew out of
  frame and flipped over (Ocean Fury and training).

Mesh, slots 0-4 and every other program stay exact.

  PYTHONPATH=tools python3 -m tools.models.field_animations.metal_seadramon_care BEFORE.MMD AFTER.MMD
"""
import copy
import glob
import hashlib
import json
import math
import os
import sys

import animsheet
import mmd
import motioncyclelayer
import motionstorage
import numeric as np
import retarget
from tools.models.field_animations.lillymon_flight import Rig

SOURCE = '9362cbe5a2750a711021fe5142ac5881943e4e505756ada908ecef34f2a60ac5'
TYPE, BONES = 211, 18
HIPS, HEAD, JAW = 1, 6, 7
NECK = [2, 3, 4, 5]                 # from the hips up
TAIL = [8, 9, 10, 11]
SLEEP = 9
BREATH = 0x2E                       # the source's low breath
TO_BREATH = (0x2F, 0x30, 0x32)
TRAINING = 0x3D                     # Ocean Fury and the offense training clip (partner.training)
DIP_END, DIP_TICKS = 18, 23         # the breath's first dip, and the clip's length (native Seadramon's training clip)
HIT_TICK = 9                        # the head lowest and furthest forward (partner.training.hit_tick)
# sleep: ticks; forward bend of each neck bone lying down (world x, degrees; the head counter-turns to stay level);
# tail pitch and side curl lying down; the yawn's neck and head lift and jaw opening
TICKS = 76
LIE_NECK = [30, 28, 22, 15]
LIE_TAIL = [4, 0, 0, 0]
CURL = 6
YAWN_NECK = [-4, -6, -6, -6]
YAWN_HEAD = -12
YAWN_JAW = 30
YAWN_RISE = 12                      # units the body rises with the stretch
BREATH_TICKS, BREATH_DEG, BREATH_UNITS = 24, 1.2, 2.0
CUE_TICK = 14
UNIT = 4096 / 360


def _parse(data, skeleton):
    mmd.exe().skeleton[TYPE] = skeleton
    mmd.exe().bone_count[TYPE] = len(skeleton)
    model = mmd.MMD.parse(data, len(skeleton))
    model.type = TYPE
    return model


def _ease(x):
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


def _env(t, a, b):
    """0 before tick a, eased up to 1 at tick b."""
    return _ease((t - a) / (b - a))


class _Floor:
    def __init__(self, model, skeleton):
        self.model = model
        self.verts = {b: np.array(model.tmd.obj_verts(o))[:, :3] for b, (o, _) in enumerate(skeleton) if o >= 0}

    def low(self, pose):
        """The lowest mesh point (largest y: y points down, the floor is 0)."""
        p = copy.deepcopy(pose)
        p[0] = [4096] * 3 + [0] * 6
        w = mmd.bone_matrices(self.model, p)
        best = -1e9
        for b, v in self.verts.items():
            m = w[b]
            r = np.array([[m[i][j] for j in range(3)] for i in range(3)])
            best = max(best, float((v @ r.T + np.array([m[i][3] for i in range(3)]))[:, 1].max()))
        return best


def sleep_samples(model, skeleton):
    rest = retarget.rest_pose(model, BONES, 0)
    floor = _Floor(model, skeleton)
    hover = floor.low(rest)
    samples = []
    for t in range(TICKS):
        pose = copy.deepcopy(rest)
        rig = Rig(model, skeleton)
        yawn = _env(t, 2, 16) * (1 - _env(t, 22, 34))
        jaw = _env(t, 6, 14) * (1 - _env(t, 20, 28))
        down = _env(t, 24, 52)
        breath = math.sin(2 * math.pi * max(0, t - 52) / BREATH_TICKS) * _env(t, 52, 60) * (1 - _env(t, 70, TICKS))
        rig.turn(pose, HIPS, x=-3 * yawn)
        bent = 0.
        for i, bone in enumerate(NECK):
            a = YAWN_NECK[i] * yawn + LIE_NECK[i] * _env(t, 24 + 2 * i, 50 + 2 * i) + BREATH_DEG * breath
            bent += a - YAWN_NECK[i] * yawn
            rig.turn(pose, bone, x=a)
        rig.turn(pose, HEAD, x=YAWN_HEAD * yawn - bent * _env(t, 26, 54))
        for i, bone in enumerate(TAIL):
            lag = _env(t, 28 + 3 * i, 56 + 3 * i)
            rig.turn(pose, bone, x=LIE_TAIL[i] * lag, y=CURL * lag * (i + 1) / len(TAIL))
        pose[JAW][3] += round(YAWN_JAW * jaw * UNIT)
        pose[HIPS][7] = rest[HIPS][7] - round(YAWN_RISE * yawn)
        if down > 0:   # the lowest point comes down from the idle's hover to the floor
            pose[HIPS][7] += round(hover * (1 - down) - floor.low(pose))
        pose[HIPS][7] -= round(BREATH_UNITS * max(0., breath))    # the chest rises off the floor, never into it
        samples.append(pose)
    return samples, hover, [floor.low(p) for p in samples]


def _with_cues(breath, own, length, own_length):
    """The breath program with the sound cues of `own` (a program of own_length ticks) scaled to its length."""
    anim = copy.deepcopy(breath)
    anim.instrs = [i for i in anim.instrs if i['op'] != 'sound']
    for cue in own.instrs:
        if cue['op'] != 'sound':
            continue
        event = dict(cue, frame=1 + round((cue['frame'] - 1) * length / max(1, own_length)))
        at = next((j for j, i in enumerate(anim.instrs) if i.get('frame', 0) > event['frame']), len(anim.instrs) - 1)
        anim.instrs.insert(at, event)
    return anim


def dip_samples(model):
    """The breath's first dip (ticks 0..DIP_END: the head goes down and forward and comes up), then an eased return
    to its first pose: DIP_TICKS in all, the native family's length for the training clip."""
    frames = animsheet.slot_frames(model, BONES, BREATH)[0]
    assert all(f[0][6:9] == frames[0][0][6:9] for f in frames[:DIP_END + 1]), 'the breath moves its root'
    samples = [copy.deepcopy(f) for f in frames[:DIP_END + 1]]
    first, last = frames[0], frames[DIP_END]
    back = DIP_TICKS - 1 - DIP_END
    for k in range(1, back + 1):
        u = _ease(k / back)
        pose = copy.deepcopy(last)
        for b in range(1, BONES):
            for ch in range(9):
                a, z = last[b][ch], first[b][ch]
                if 3 <= ch < 6:       # the short way round
                    z = a + ((z - a + 2048) % 4096 - 2048)
                pose[b][ch] = round(a + (z - a) * u)
        samples.append(pose)
    return samples


def build(data, skeleton):
    if hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError('MetalSeadramon care requires its reviewed import')
    old = _parse(data, skeleton)
    new = copy.deepcopy(old)
    samples, hover, lows = sleep_samples(old, skeleton)
    cue = [e[2] for e in animsheet.slot_frames(old, BONES, SLEEP)[2] if e[1] == 'sound']
    events = [(CUE_TICK, 'sound', cue[0])] if cue else []
    new.anims.table[SLEEP] = len(new.anims.anims)
    new.anims.anims.append(mmd.encode_anim(samples, BONES, None, events, tol=0, repeats=False))
    breath = old.anims.anims[old.anims.table[BREATH]]
    length = len(animsheet.slot_frames(old, BONES, BREATH)[0]) - 1
    for slot in TO_BREATH:
        own = old.anims.anims[old.anims.table[slot]]
        own_length = len(animsheet.slot_frames(old, BONES, slot)[0]) - 1
        new.anims.table[slot] = len(new.anims.anims)
        new.anims.anims.append(_with_cues(breath, own, length, own_length))
    dip = dip_samples(old)
    _, _, own_events = animsheet.slot_frames(old, BONES, TRAINING)
    assert len(animsheet.slot_frames(old, BONES, TRAINING)[0]) == DIP_TICKS      # its cues keep their ticks
    new.anims.table[TRAINING] = len(new.anims.anims)
    new.anims.anims.append(mmd.encode_anim(dip, BONES, None, [e for e in own_events if e[1] == 'sound'],
                                           tol=0, repeats=False))
    for animation in new.anims.anims:
        animation.tail = b''
    new.anims.anims, new.anims.table = motioncyclelayer.share_identical_streams(new.anims.anims, new.anims.table)
    result = new.build()
    actual = _parse(result, skeleton)
    assert old.tmd.build() == actual.tmd.build()
    changed = [s for s, i in enumerate(old.anims.table) if i is not None and
               animsheet.slot_frames(old, BONES, s) != animsheet.slot_frames(actual, BONES, s)]
    assert changed == sorted((SLEEP, TRAINING) + TO_BREATH), changed
    poses = animsheet.slot_frames(actual, BONES, BREATH)[0]
    for slot in TO_BREATH:
        assert animsheet.slot_frames(actual, BONES, slot)[0] == poses, slot
    trained, _, cues = animsheet.slot_frames(actual, BONES, TRAINING)
    assert trained[:DIP_END + 1] == poses[:DIP_END + 1] and len(trained) == DIP_TICKS
    assert [c[0] for c in cues] == [e[0] for e in own_events], (cues, own_events)
    assert max(lows) <= 0.5, max(lows)                       # never under the floor
    assert abs(lows[-1]) <= 1.0, lows[-1]                     # lying on it at the end
    storage = motionstorage.audit(result, BONES)
    assert storage['fits'], storage
    return result, dict(species=TYPE, source_sha256=SOURCE, output_sha256=hashlib.sha256(result).hexdigest(),
                        changed_slots=changed, sleep_ticks=TICKS, hover=round(hover, 1),
                        lowest_point_end=round(lows[-1], 1), breath_slots=list(TO_BREATH), training=dict(slot=TRAINING, ticks=DIP_TICKS, hit_tick=HIT_TICK),
                        storage=storage)


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    skeleton = json.load(open(glob.glob(os.path.join(root, 'content', 'species', f'{TYPE}-*.json'))[0]))['model']['skeleton']
    result, report = build(open(sys.argv[1], 'rb').read(), skeleton)
    open(sys.argv[2], 'wb').write(result)
    print(json.dumps({k: v for k, v in report.items() if k != 'storage'}))


if __name__ == '__main__':
    main()
