"""Tortomon's Rock Throw (slot 0x39) and Sand Blast (slot 0x3A), authored on its own rig.

The imported model played a hop-and-lunge (a melee clip) for Rock Throw and a slow rear-up whose peak came at tick 40 for
Sand Blast, while the effects start at clip tick 17. Both are rebuilt from the battle idle with eased turns, so the
moment each effect leaves the body is the moment the body moves:

  Rock Throw  the head is cocked back and the front of the shell lifts (ticks 0-14), the neck snaps forward and down at
              ticks 15-19, where the rock leaves, the shell pitches forward over it and settles (to tick 36).
  Sand Blast  the chest swells back (0-12), then the front rises and the head thrusts forward at tick 14-17 and shakes
              while the sand is blown (17-29), and recovers (to tick 40).

  tools/models/tortomon_techniques.py IN.MMD OUT.MMD
"""
import copy
import sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'tools').is_dir())
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import animsheet  # noqa: E402
import mmd  # noqa: E402
from tools.models import clip_repair  # noqa: E402
from tools.models.authored_battle import _clean  # noqa: E402
from tools.models.battle_finishes import _ground_frames  # noqa: E402

BONES = 21
PARENTS = [-1, 0, 1, 2, 3, 1, 5, 6, 1, 8, 9, 1, 11, 12, 1, 14, 15, 1, 17, 18, 19]
VOICE = (4, 54)

CLIPS = {
    0x39: dict(ticks=37, cry=14, ops=[
        dict(op='turn', bone=1, axis='x', deg=-10, ticks=[1, 11, 14, 18]),
        dict(op='turn', bone=2, axis='x', deg=-32, ticks=[0, 11, 14, 16]),
        dict(op='turn', bone=3, axis='x', deg=-14, ticks=[0, 11, 14, 16]),
        dict(op='turn', bone=2, axis='x', deg=46, ticks=[14, 18, 20, 30]),
        dict(op='turn', bone=3, axis='x', deg=16, ticks=[14, 18, 20, 30]),
        dict(op='turn', bone=1, axis='x', deg=15, ticks=[14, 19, 22, 34]),
        dict(op='turn', bone=11, axis='x', deg=-14, ticks=[1, 11, 14, 17]),
        dict(op='turn', bone=14, axis='x', deg=-14, ticks=[1, 11, 14, 17]),
        dict(op='wave', bone=17, axis='y', deg=10, cycles=2, ticks=[8, 13, 22, 30]),
    ]),
    0x3A: dict(ticks=41, cry=None, ops=[
        dict(op='turn', bone=2, axis='x', deg=-14, ticks=[0, 7, 10, 13]),
        dict(op='turn', bone=1, axis='x', deg=3, ticks=[0, 8, 10, 13]),
        dict(op='turn', bone=1, axis='x', deg=-15, ticks=[10, 16, 30, 40]),
        dict(op='turn', bone=2, axis='x', deg=34, ticks=[11, 16, 29, 40]),
        dict(op='turn', bone=3, axis='x', deg=10, ticks=[11, 17, 29, 38]),
        dict(op='wave', bone=2, axis='y', deg=10, cycles=5, ticks=[15, 18, 28, 31]),
        dict(op='wave', bone=17, axis='y', deg=9, cycles=2, ticks=[10, 15, 30, 38]),
    ]),
}


def author(data, skeleton):
    mmd.exe().add_type(9400, skeleton)
    model = mmd.MMD.parse(data, BONES)
    model.type = 9400
    local = {b: [v[:3] for v in model.tmd.obj_verts(o)] for b, (o, _) in enumerate(skeleton) if o >= 0}

    def floor(pose):
        pose = copy.deepcopy(pose)
        pose[0] = [4096] * 3 + [0] * 6
        world = mmd.bone_matrices(model, pose)
        return max(sum(world[b][1][j] * v[j] for j in range(3)) + world[b][1][3]
                   for b in local for v in local[b])

    idle = animsheet.slot_frames(model, BONES, 0x21)[0][0]
    for slot, c in CLIPS.items():
        frames = [copy.deepcopy(idle) for _ in range(c['ticks'])]
        frames = clip_repair.apply_ops(frames, PARENTS, c['ops'])
        _ground_frames(frames, floor)
        events = [(0, 'tex', dict(op='tex', frame=1, src=(0, 64), size=(6, 24), dst=(18, 96)))]
        if c['cry']:
            events.append((c['cry'], 'sound', dict(op='sound', frame=c['cry'] + 1, bank=VOICE[0], note=VOICE[1])))
        model.anims.table[slot] = len(model.anims.anims)
        model.anims.anims.append(mmd.encode_anim(frames, BONES, None, events, tol=1, repeats=False))
    return _clean(model)


if __name__ == '__main__':
    import json
    spec = json.load(open(ROOT / 'content/species/261-tortomon.json'))
    out = author(Path(sys.argv[1]).read_bytes(), spec['model']['skeleton'])
    Path(sys.argv[2]).write_bytes(out)
    print(len(out), 'bytes')
