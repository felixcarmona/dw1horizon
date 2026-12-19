"""Nyokimon's (species 473) sprout: a stem bone and two leaf bones, moving as Tanemon's do.

The last authoring step, after nyokimon_calm and before encoding. Nyokimon's clips are made on Botamon's three bones
(root, lift, body); this pass adds bones 3 (stem), 4 and 5 (leaves), the first six of Tanemon's skeleton, to every
program of the model, and gives them Tanemon's rotations of the same animation slot, retimed to Nyokimon's clip: looping
clips repeat Tanemon's cycle a whole number of times (once per hop when walking or running), one-shot clips are stretched.
Only rotations are taken; the bone offsets are Nyokimon's own pivots, so at rest the model looks as before. The body
tracks, loops, sounds and face events do not change.

    python -m tools.models.field_animations.nyokimon_leaves SRC.MMD OUT.MMD
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import mmd  # noqa: E402
import animsheet  # noqa: E402
import motioncyclelayer  # noqa: E402
import motionstorage  # noqa: E402

SPECIES = 473
DONOR = 1
TANEMON = 44
TANEMON_NB = 10
SKELETON = [(-1, -1), (-1, 0), (0, 1), (1, 2), (2, 3), (3, 3)]
# pivots as bone offsets: the stem's foot in the body's space, each leaf's root in the stem's (the authoring script splits
# the mesh there; a leaf's root edge lies on its roll axis, so it cannot come off the stem)
STEM_PIVOT = (0, -54, 0)
LEAF_PIVOTS = ((9, -38, 0), (-9, -38, 0))
# cycles of Tanemon's clip in one of ours: one per hop; other looping clips take the nearest whole number
CYCLES = {2: 2, 3: 2, 4: 3}


def _donor_frames(tanemon, slot):
    table = tanemon.anims.table
    if slot >= len(table) or table[slot] is None:
        return None
    return animsheet.slot_frames(tanemon, TANEMON_NB, slot)[0]


def _sample(track, u):
    """The rotation at fractional tick u of a list of [rx, ry, rz]."""
    i = min(int(u), len(track) - 2)
    f = u - i
    return [round(a + (b - a) * f) for a, b in zip(track[i], track[i + 1])]


def rotations(donor, slot, ticks, loop):
    """[tick][stem, leaf, leaf] rotations for a clip of `ticks` poses that loops back to `loop` (None: plays once)."""
    if donor is None or len(donor) < 2:
        return [[[0, 0, 0]] * 3 for _ in range(ticks)]
    tracks = [[pose[b][3:6] for pose in donor] for b in (3, 4, 5)]
    m, n = len(donor) - 1, max(1, ticks - 1)
    out = []
    if loop is not None:
        span = max(1, n - loop)
        cycles = CYCLES.get(slot) or max(1, round(span / m))
        for t in range(ticks):
            u = ((t - loop) * cycles / span % 1.0) * m
            out.append([_sample(track, u) for track in tracks])
    else:
        for t in range(ticks):
            out.append([_sample(track, t * m / n) for track in tracks])
    return out


def _lowest(model, pose):
    """(lowest body point, lowest sprout point) of a pose; y grows downwards."""
    import numpy as np
    mats = mmd.bone_matrices(model, pose)
    low = []
    for bone, (oi, _) in enumerate(SKELETON):
        if oi >= 0:
            m = np.array(mats[bone], float)
            v = np.array([p[:3] for p in model.tmd.obj_verts(oi)], float)
            low.append(float((v @ m[1, :3] + m[1, 3]).max()))
    return low[0], max(low[1:])


def _turned(pose, stem, leaf, roll=0):
    """The pose with the stem pitched and rolled and the leaves rolled apart by these extra angles."""
    out = [list(b) for b in pose]
    out[3][3] += stem
    out[3][5] += roll
    out[4][5] += leaf
    out[5][5] -= leaf
    return out


# the extra angles tried to lift the sprout off the floor, the smallest first
LIFTS = sorted(((s, l, r) for s in range(-2000, 2001, 80) for l in range(-1920, 1921, 120) for r in (0, -512, 512, -1024, 1024, -1536, 1536)),
               key=lambda q: abs(q[0]) + abs(q[1]) + 1.5 * abs(q[2]))
RAMP = 5          # ticks over which a correction fades in and out


def keep_above(model, frames, floor, loop):
    """Where a tumble would put the sprout under the floor (or under the body, if that is lower), turn stem and leaves
    just enough, eased over RAMP ticks."""
    need = []
    for pose in frames:
        body, sprout = _lowest(model, pose)
        limit = max(floor, body) + 1
        best = (sprout, (0, 0, 0))
        if sprout > limit:
            for turn in LIFTS:
                low = _lowest(model, _turned(pose, *turn))[1]
                if low < best[0]:
                    best = (low, turn)
                    if low <= limit:
                        break
        need.append(best[1])
    n = len(frames)
    for t, pose in enumerate(frames):
        near = [(need[k], 1 - abs(t - k) / RAMP) for k in range(max(0, t - RAMP + 1), min(n, t + RAMP))]
        if loop is not None and t >= loop:        # the loop's two ends are neighbours
            span = n - 1 - loop
            near += [(need[k], 1 - abs(t - s - k) / RAMP) for s in (-span, span) for k in range(loop, n)
                     if abs(t - s - k) < RAMP]
        if any(need[t]):                          # a tick that needs it gets all of it
            turn, weight = need[t], 1
        else:
            turn, weight = max(near, key=lambda q: sum(map(abs, q[0])) * q[1])
        frames[t] = _turned(pose, *(round(a * weight) for a in turn))
    return frames


def _rest(model):
    """The idle's first pose with the sprout's bones at rest."""
    exe = mmd.exe()
    exe.skeleton[SPECIES], exe.bone_count[SPECIES] = exe.skeleton[DONOR], 3
    pose = animsheet.slot_frames(model, 3, 0)[0][0]
    exe.skeleton[SPECIES], exe.bone_count[SPECIES] = SKELETON, len(SKELETON)
    return [[int(round(x)) for x in b] for b in pose] + [[4096, 4096, 4096, 0, 0, 0, *p] for p in (STEM_PIVOT,) + LEAF_PIVOTS]


def build(data, extracted=ROOT / 'extracted'):
    exe = mmd.exe()
    exe.skeleton[SPECIES], exe.bone_count[SPECIES] = exe.skeleton[DONOR], 3
    model = mmd.MMD.parse(data, 3)
    model.type = SPECIES
    tanemon = mmd.MMD.parse((Path(extracted) / 'CHDAT/MMD1/TANE.MMD').read_bytes(), TANEMON_NB)
    tanemon.type = TANEMON
    exe.skeleton[SPECIES], exe.bone_count[SPECIES] = SKELETON, len(SKELETON)
    offsets = (STEM_PIVOT,) + LEAF_PIVOTS
    floor = _lowest(model, _rest(model))[0]
    anims, done = list(model.anims.anims), set()
    for slot, index in enumerate(model.anims.table):
        if index is None or index in done:
            continue
        done.add(index)
        exe.skeleton[SPECIES], exe.bone_count[SPECIES] = exe.skeleton[DONOR], 3
        frames, loop, events = animsheet.slot_frames(model, 3, slot)
        exe.skeleton[SPECIES], exe.bone_count[SPECIES] = SKELETON, len(SKELETON)
        turn = rotations(_donor_frames(tanemon, slot), slot, len(frames), loop)
        full = [[[int(round(x)) for x in b] for b in pose] + [[4096, 4096, 4096, *r, *p] for r, p in zip(turn[t], offsets)]
                for t, pose in enumerate(frames)]
        full = keep_above(model, full, floor, loop)
        # the mouth windows are 26 rows (Tsunomon's 24, two more for the longer wide open one) and Botamon's 16: copy the
        # taller rect (the rows under the window are the fur of the quads right below it, tools/models/babies/nyokimon_mouth.py)
        events = [(tick, kind, dict(c, size=(c['size'][0], 26)) if kind == 'tex' and tuple(c['dst']) == (0, 24) else c)
                  for tick, kind, c in events]
        anims[index] = mmd.encode_anim(full, len(SKELETON), loop, events, tol={0: 0, 1: 0, 2: 0, None: 12})
    model.anims.anims, model.anims.table = motioncyclelayer.share_identical_streams(anims, model.anims.table)
    output = model.build()
    return output, motionstorage.require(output, len(SKELETON))


def main():
    out, storage = build(Path(sys.argv[1]).read_bytes())
    Path(sys.argv[2]).write_bytes(out)
    print(storage)


if __name__ == '__main__':
    main()
