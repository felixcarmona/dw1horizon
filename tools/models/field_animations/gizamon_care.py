"""Gizamon's sleep, and the spin of its Aqua Jet (slot 0x37), without the flip.

Two clips of the imported Gizamon came from Betamon's rig and did not fit the frog:

- asleep (slot 9): the clip slides the whole body 55 units back (the root's z) while the legs are solved to stay on the
  idle foot spots in the world. The hind feet, about 20 units behind the shell at rest, end up about 50 inside its
  footprint, so the thighs are thrown out sideways to 130 units from the middle (the shell is 69) and both legs fold under
  the shell: from the side they have vanished into the body. The slide is taken out (the root's z is 0 on every tick) and
  the four legs are solved again to the same idle feet spots, so they stay where they were and the body settles over them;
  the head, the tail and the shell keep the clip's own settling;
- Aqua Jet and the clip that was once Water Blit's (slots 0x2E and 0x37 share it): Betamon's dash spins its body once
  about the vertical (bone 2, axis y). The importer's bone map put that turn on the frog's head, tail and both thighs
  about their x axes, with the shell still, so the frog tumbled in a front flip with its parts orbiting the shell. The
  orbit of the head, tail and thighs (their own x track, unwrapped, less the first tick's value) is taken out and the shell
  (bone 1) turns once about the world's vertical through the same easing, so the frog spins like a top through its dash and
  lands as it began. The dash, the lift and the jaw keep the clip's timing.

Offline authoring: `tools/models/edit.py get 239`, then
`python3 -m tools.models.field_animations.gizamon_care --source THAT.MMD --out AFTER.MMD` and `edit.py put 239 AFTER.MMD`.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import animsheet  # noqa: E402
import legik  # noqa: E402
import mmd  # noqa: E402
import motioncyclelayer  # noqa: E402
import motionstorage  # noqa: E402
import retarget as R  # noqa: E402
from motiondiscidentity import changed_programs  # noqa: E402
from tools.models import clip_repair  # noqa: E402
from tools.models.field_animations import animal_refine as A  # noqa: E402

SPECIES = 239
NB = 16
SOURCE = '6aca81f8b27a4772d1d14866a613d8eea54a5f44f007d8aa593dec5801da3e1b'
SLEEP, SPIN_SLOT = 9, 55
CHAINS = ((4, None, 5), (6, None, 7), (10, 11, 12), (13, 14, 15))
ORBIT = (2, 8, 10, 13)          # head, tail and the two thighs: the parts the flip carried round
SPIN_BONE = 1


def _unwrap(values):
    out, base = [], 0
    for i, v in enumerate(values):
        if i and abs(v + base - out[-1]) > 2048:
            base += 4096 * round((out[-1] - v - base) / 4096)
        out.append(v + base)
    return out


def _idle_feet(model, sk):
    """The planted frog stance the care clips are solved to (animal_refine.gizamon's reference)."""
    identity = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    reference = R.rest_pose(model, len(sk), 33)
    for chain, sign in zip(CHAINS, (1, -1, 1, -1)):
        goal = [sign * (68 if chain[1] is None else 62), -38, -66 if chain[1] is None else 76]
        A.solve_leg(sk, reference, copy.deepcopy(reference), chain, goal, identity, {},
                    [sign * .35, -.35, 1] if chain[1] is not None else None)
    return reference


def sleep(model, sk, frames):
    reference = _idle_feet(model, sk)
    ref_pos = R.world_pos(sk, reference)
    identity = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    out = []
    history = {}
    for pose in frames:
        pose = copy.deepcopy(pose)
        pose[0][6:9] = [0, 0, 0]
        for chain in CHAINS:
            foot = chain[-1]
            goal = [ref_pos[foot][0], -max(v[1] for v in model.tmd.obj_verts(sk[foot][0])), ref_pos[foot][2]]
            A.solve_leg(sk, pose, reference, chain, goal, identity, history)
        pose[1][7] -= math.ceil(max(0, A.floor(model, sk, pose, (5, 7, 12, 15)) + .5))
        out.append(pose)
    return out


def spin(frames, parents):
    n = len(frames)
    track = {b: _unwrap([f[b][3] for f in frames]) for b in ORBIT}
    orbit = [(v - track[2][0]) for v in track[2]]
    out = [[list(b) for b in f] for f in frames]
    for b in ORBIT:
        for t in range(n):
            out[t][b][3] = int(round(track[b][t] - orbit[t])) % 4096
            if out[t][b][3] > 2047:
                out[t][b][3] -= 4096
    # the shell turns once about the vertical through the orbit's own easing
    for t in range(n):
        deg = -360.0 * orbit[t] / orbit[-1] if abs(orbit[-1]) > 2048 else 0.0
        if deg:
            out[t] = clip_repair.turn([out[t]], parents, SPIN_BONE, 'y', deg)[0]
    return out


def build(data, skeleton):
    if SOURCE and hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError("Gizamon's care clips need the reviewed model")
    mmd.exe().add_type(SPECIES, skeleton)
    old = mmd.MMD.parse(data, NB)
    old.type = SPECIES
    new = copy.deepcopy(old)
    parents = [p for _, p in skeleton]
    report = []
    for slot, fn in ((SLEEP, lambda f: sleep(old, skeleton, f)), (SPIN_SLOT, lambda f: spin(f, parents))):
        frames, loop, events = animsheet.slot_frames(old, NB, slot)
        frames = fn([[list(map(int, b)) for b in f] for f in frames])
        frames = [[[int(round(v)) for v in b] for b in f] for f in frames]
        anim = mmd.encode_anim(frames, NB, loop, events, tol=1, repeats=False)
        new.anims.table[slot] = len(new.anims.anims)
        new.anims.anims.append(anim)
        report.append(dict(slot=slot, ticks=len(frames)))
    # the dash slot's twin (0x2E) plays the same program: repoint it so both stay one stored clip
    new.anims.table[46] = new.anims.table[SPIN_SLOT]
    used = sorted({i for i in new.anims.table if i is not None})
    renumber = {o: n for n, o in enumerate(used)}
    new.anims.anims = [new.anims.anims[i] for i in used]
    new.anims.table = [None if i is None else renumber[i] for i in new.anims.table]
    result = new.build()
    return result, dict(species=SPECIES, changed=report, storage=motionstorage.require(result, NB),
                        changed_slots=changed_programs(old, mmd.MMD.parse(result, NB)))


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    rig = json.loads((ROOT / 'content/species/239-gizamon.json').read_text())['model']['skeleton']
    data, report = build(Path(args.source).read_bytes(), rig)
    Path(args.out).write_bytes(data)
    print(args.out, len(data), 'B', report['changed_slots'], report['storage']['resident_bytes'])


if __name__ == '__main__':
    main()
