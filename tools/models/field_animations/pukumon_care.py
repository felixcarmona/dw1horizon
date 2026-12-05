"""Pukumon's eating and sleeping clips, with the right arm out of the belly and both arms alike asleep.

The importer's care clips start from the pose the field clips used to have (the left arm hooked up beside the head,
the right one hanging), which pukumon_gait.py replaced in the idle and the gaits. Two of them were still wrong:

- eating (slot 8): the right forearm and fist are drawn across the belly and sink into it for about 12 ticks (36 of the
  arm's vertices inside the body, a sphere fitted to the belly), so the whole arm disappears. The shoulder (bone 10)
  is turned outward 55 degrees about the model's z over ticks 12-34 (eased in and out): no vertex is inside any more
  and the fist still reaches the mouth;
- sleeping (slot 9): the left fist stayed raised in the air while the right one lay down, and the belly-up body sank
  up to 41 units into the floor. The left arm takes the right's rotations mirrored (`clip_repair.mirror`), and the
  body is lifted 41 units over ticks 16-32 (held to the end) so its lowest point is on the floor.

Offline authoring: `tools/models/edit.py get 401`, then
`python3 -m tools.models.field_animations.pukumon_care --source THAT.MMD --out AFTER.MMD` and `edit.py put 401 AFTER.MMD`.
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

SPECIES = 401
NB = 16
SOURCE = '6cedc3337a045d7a93e413f89e2de972e953479a504b4b3a2f22951eed3d0b81'
EAT, SLEEP = 8, 9
EAT_OPS = [dict(op='turn', bone=10, axis='z', deg=-55, ticks=[12, 18, 34, 40])]
SLEEP_OPS = [dict(op='mirror', bone=7, **{'from': 10}, shift=0), dict(op='mirror', bone=8, **{'from': 11}, shift=0),
             dict(op='mirror', bone=9, **{'from': 12}, shift=0),
             dict(op='lift', bone=1, up=41, ticks=[16, 32, 40, 40])]
OPS = {EAT: EAT_OPS, SLEEP: SLEEP_OPS}


def build(data, skeleton):
    if SOURCE and hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError("Pukumon's care clips need the reviewed model (pukumon_gait.py's output)")
    mmd.exe().add_type(SPECIES, skeleton)
    old = mmd.MMD.parse(data, NB)
    old.type = SPECIES
    new = copy.deepcopy(old)
    parents = [p for _, p in skeleton]
    report = []
    for slot, ops in OPS.items():
        frames, loop, events = animsheet.slot_frames(old, NB, slot)
        frames = clip_repair.apply_ops([[list(map(int, b)) for b in f] for f in frames], parents, ops)
        anim = mmd.encode_anim(frames, NB, loop, events, tol=1, repeats=False)
        new.anims.table[slot] = len(new.anims.anims)
        new.anims.anims.append(anim)
        report.append(dict(slot=slot, ticks=len(frames) - 1))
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
    rig = json.loads((ROOT / 'content/species/401-pukumon.json').read_text())['model']['skeleton']
    data, report = build(Path(args.source).read_bytes(), rig)
    Path(args.out).write_bytes(data)
    print(args.out, len(data), 'B', report['changed_slots'], report['storage']['resident_bytes'])


if __name__ == '__main__':
    main()
