"""Gesomon's care clips with both long arms alike, and a sleep that lies on the floor.

The importer's care clips (eat 8, asleep 9, toilet 10, praise 11, after pooping 12) all start from one pose in which the
left arm is hooked up beside the head and the right one hangs bent, and keep it all the way through: each arm bent a
different way, one claw high and one low, while the idle that plays before and after them (gesomon_rest.py) lets both
arms hang. The asleep clip also raises the whole squid up to 147 units over the floor (its lowest tentacle tip is 18 to
147 units up) while the mantle turns over.

Here each of those clips keeps its own ticks, body, mantle, head and tentacles. In place of the two arms:

- one arm of the clip (the one whose claw stays lower, per slot in ARM) is played on both sides: the other arm takes its
  rotations mirrored left to right (`clip_repair.mirror`, the Euler y and z negated: the rig's two arms are exact mirror
  images, tested), so the hands do the same thing at the same time;
- in the eating clip both claws would meet at the mouth, so each arm's swing away from the idle's hanging pose is
  scaled by EAT_REACH, which keeps the claws beside the mouth and clear of each other;
- the asleep clip is lowered tick by tick (the pelvis, `grounded_idle`'s own rule) until the lowest tentacle tip is 1.5
  units over the floor, as the idle's is.

The happy, unhappy and refusing gestures (5, 7, 13) use the arms as the gesture, and stay as they are. Offline authoring:
`tools/models/edit.py get 240`, then `python3 -m tools.models.field_animations.gesomon_care --source THAT.MMD --out AFTER.MMD`
and `tools/models/edit.py put 240 AFTER.MMD`. The source is the model of gesomon_rest.py's output.
"""
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import animsheet  # noqa: E402
import mmd  # noqa: E402
import motionstorage  # noqa: E402
from motiondiscidentity import changed_programs  # noqa: E402
from tools.models import clip_repair  # noqa: E402
from tools.models.field_animations import gesomon_rest  # noqa: E402

SPECIES = 240
NB = 29
SOURCE = 'b57f9d750668c4d02f7b443c3d7e0c2c1ef81db0802cd4feeea9cc531416e3bf'
RIGHT, LEFT = (3, 4, 5, 6), (7, 8, 9, 10)
ARM = {8: 'right', 11: 'left'}                # the arm played on both sides
HANG = (9, 10, 12)                            # the clips whose arms are the idle's own, hanging
EAT_REACH = 0.4
PRAISE_REACH = 1.0
RAMP = 8
SLEEP = 9
PUNCH = 52                                   # Megaton Punch (technique 6, slot 0x2E + 6): its arms went out and stayed
PUNCH_SETTLE = 24                            # the tick the arms start coming back
VICTORY = 42
VICTORY_SEAM = 12                            # the last ticks that ease the whole body back to the first pose
UNHAPPY, IDLE_TIRED = 19, 18
FLOOR = 1.5
TOLERANCE = 2


def mirrored(frames, side):
    src, dst = (RIGHT, LEFT) if side == 'right' else (LEFT, RIGHT)
    for s, d in zip(src, dst):
        frames = clip_repair.mirror(frames, d, s, 0)
    return frames


def reach(frames, idle_frames, k, ramp=RAMP):
    """Both arms' rotations moved k of the way from the idle's hanging pose to the clip's own, easing in over the first
    `ramp` ticks and out over the last, so the clip starts and ends in the idle's pose."""
    out = copy.deepcopy(frames)
    n = len(idle_frames) - 1
    last = len(out) - 1
    for t, pose in enumerate(out):
        u = min(t, last - t) / ramp
        e = k * (3*min(u, 1)**2 - 2*min(u, 1)**3)
        for bone in RIGHT + LEFT:
            for c in (3, 4, 5):
                a, b = idle_frames[(t*2) % n][bone][c], pose[bone][c]
                d = (b - a + 2048) % 4096 - 2048
                pose[bone][c] = int(round(a + e*d))
    return out


def settle(frames, idle_frames, start):
    """Both arms eased from the clip's own pose at tick `start` to the idle's hanging pose by the last tick."""
    out = copy.deepcopy(frames)
    n = len(idle_frames) - 1
    last = len(out) - 1
    for t, pose in enumerate(out):
        if t <= start:
            continue
        u = (t - start) / (last - start)
        e = 3*u*u - 2*u**3
        for bone in RIGHT + LEFT:
            for c in (3, 4, 5):
                a, b = pose[bone][c], idle_frames[(t*2) % n][bone][c]
                d = (b - a + 2048) % 4096 - 2048
                pose[bone][c] = int(round(a + e*d))
    return out


def hang(frames, idle_frames):
    """Both arms as the idle holds them (hanging forward and out, swaying with the breath), whatever the clip did."""
    out = copy.deepcopy(frames)
    n = len(idle_frames) - 1
    for t, pose in enumerate(out):
        for bone in RIGHT + LEFT:
            pose[bone][3:6] = idle_frames[(t*2) % n][bone][3:6]
    return out


def ground(body, frames):
    out = copy.deepcopy(frames)
    bones = [b for b in gesomon_rest.TENTACLES]
    drop = [body.low(body.world(p), bones) - FLOOR for p in out]
    for p, d in zip(out, drop):
        p[1][7] += round(d)
    return out


def build(data, skeleton):
    if SOURCE and hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError("Gesomon's care clips need the reviewed grounded-idle model (gesomon_rest.py's output)")
    if len(skeleton) != NB:
        raise ValueError('Gesomon has 29 bones')
    mmd.exe().add_type(SPECIES, skeleton)
    old = mmd.MMD.parse(data, NB)
    old.type = SPECIES
    new = copy.deepcopy(old)
    body = gesomon_rest.Body(new, skeleton)
    idle_frames = animsheet.slot_frames(old, NB, 0)[0]
    report = []
    for slot in sorted(set(ARM) | set(HANG)):
        frames, loop, events = animsheet.slot_frames(old, NB, slot)
        side = ARM.get(slot, 'idle')
        frames = hang(frames, idle_frames) if slot in HANG else mirrored(frames, side)
        if slot in (8, 11):
            frames = reach(frames, idle_frames, EAT_REACH if slot == 8 else PRAISE_REACH)
        if slot == SLEEP:
            frames = ground(body, frames)
        frames = [[[int(round(x)) for x in v] for v in pose] for pose in frames]
        anim = mmd.encode_anim(frames, NB, loop, events, tol=TOLERANCE, repeats=False)
        new.anims.table[slot] = len(new.anims.anims)
        new.anims.anims.append(anim)
        report.append(dict(slot=slot, arm=side, ticks=len(frames) - 1))
    for slot in (PUNCH, VICTORY):
        frames, loop, events = animsheet.slot_frames(old, NB, slot)
        if slot == PUNCH:
            frames = settle(frames, idle_frames, PUNCH_SETTLE)
        else:
            frames = clip_repair.seam(frames, VICTORY_SEAM, None)
        frames = [[[int(round(x)) for x in v] for v in pose] for pose in frames]
        anim = mmd.encode_anim(frames, NB, loop, events, tol=TOLERANCE, repeats=False)
        new.anims.table[slot] = len(new.anims.anims)
        new.anims.anims.append(anim)
        report.append(dict(slot=slot, ticks=len(frames) - 1))
    new.anims.table[UNHAPPY] = new.anims.table[IDLE_TIRED]     # the unhappy idle plays the tired one, as the others do
    gesomon_rest.drop_unused(new)
    result = new.build()
    return result, dict(species=SPECIES, changed=report, storage=motionstorage.require(result, NB),
                        changed_slots=changed_programs(old, mmd.MMD.parse(result, NB)))


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    rig = json.loads((ROOT / 'content/species/240-gesomon.json').read_text())['model']['skeleton']
    data, report = build(Path(args.source).read_bytes(), rig)
    Path(args.out).write_bytes(data)
    print(args.out, len(data), 'B', report['storage'], report['changed_slots'])


if __name__ == '__main__':
    main()
