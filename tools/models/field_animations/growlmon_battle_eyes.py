"""Growlmon's (species 320) eyes open in battle.

The field clips blink with texture moves (`growlmon_face.py`): the eye texels are pasted over with a shut frame and, a few
ticks later, with the open one. The source game's battle clips have no texture moves, and the engine keeps the texture it
was left with: a field clip cut in the middle of a blink (an encounter) left the eye shut or half shut, and the whole fight
was played with it (Discord report, "olhos fechados na luta"). Every clip that has no texture move now opens with one that
pastes the open eye at its first tick; the clips are otherwise the source's own, byte for byte.

Offline: `tools/models/edit.py get 320` on the commit before this change, then
`python3 -m tools.models.field_animations.growlmon_battle_eyes --source THAT.MMD --out AFTER.MMD` and `edit.py put 320 AFTER.MMD`.
"""
import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import mmd  # noqa: E402
import motionstorage  # noqa: E402
from tools.models.field_animations import growlmon_face as face  # noqa: E402

SPECIES = 320
SOURCE = '8d85a72db1570f3a83fa94a8c438ecbdf7fec12689e76234bcaeeb85908432d5'   # `edit.py get 320` before this change


def open_eye():
    return dict(op='tex', frame=1, **face.eye_move(face.OPEN))


def build(data, skeleton):
    """The model with the open-eye move at the first tick of every clip that has no texture move. -> (data, changed anims)."""
    mmd.exe().skeleton[SPECIES] = skeleton
    mmd.exe().bone_count[SPECIES] = len(skeleton)
    model = mmd.MMD.parse(data, len(skeleton))
    model.type = SPECIES
    changed = []
    for index, anim in enumerate(model.anims.anims):
        if any(ins['op'] == 'tex' for ins in anim.instrs):
            continue
        first = next(k for k, ins in enumerate(anim.instrs) if ins['op'] == 'key')
        assert anim.instrs[first]['frame'] == 1, (index, 'a clip starts with its key of frame 1')
        anim.instrs.insert(first + 1, open_eye())
        changed.append(index)
    out = model.build()
    motionstorage.require(out, len(skeleton))
    return out, changed


def main():
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    skeleton = json.loads((ROOT / 'content/species/320-growlmon.json').read_text())['model']['skeleton']
    data = a.source.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE:
        raise SystemExit('needs the model Growlmon had before this change')
    out, changed = build(data, skeleton)
    a.out.write_bytes(out)
    print(f'{len(changed)} clips open the eye; {len(out)} bytes, sha256 {hashlib.sha256(out).hexdigest()}')


if __name__ == '__main__':
    main()
