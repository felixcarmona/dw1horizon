"""Cyclonemon's battle walk and run (species 281, slots 0x23 and 0x24) play the field walk and run again.

The imported movement clips came from a source model whose body flies: the pelvis is pitched about 87 degrees away from
the field idle and the whole body dives nose-down with the feet off the ground, so in a fight Cyclonemon (a grounded
fire/battle/earth Digimon) glided over the field. Its field walk and run (`cyclonemon_gait.py`) are planted on the
feet, so the battle movements share their programs (the natives' own battle walk is the field walk, as for
`lillymon_flight.py`); the battle idles (0x21 rebuilt in battle-rebuilds.json, 0x22) are left as they are.

Offline: `tools/models/edit.py get 281`, then
`python3 -m tools.models.field_animations.cyclonemon_battle --source THAT.MMD --out AFTER.MMD`, `edit.py repin 281 AFTER.MMD`
and `edit.py put 281 AFTER.MMD`.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import mmd  # noqa: E402
import motioncyclelayer  # noqa: E402
import motionstorage  # noqa: E402
from motiondiscidentity import changed_programs  # noqa: E402

SPECIES = 281
BATTLE = {35: 2, 36: 4}     # battle walk and run: the field walk's and the field run's programs


def build(data, skeleton):
    nb = len(skeleton)
    old = mmd.MMD.parse(data, nb)
    old.type = SPECIES
    new = mmd.MMD.parse(data, nb)
    new.type = SPECIES
    for slot, field in BATTLE.items():
        new.anims.table[slot] = old.anims.table[field]
    for anim in new.anims.anims:
        anim.tail = b''
    new.anims.anims, new.anims.table = motioncyclelayer.share_identical_streams(new.anims.anims, new.anims.table)
    out = new.build()
    effective = mmd.MMD.parse(out, nb)
    effective.type = SPECIES
    assert effective.tmd.build() == old.tmd.build()
    changed = changed_programs(old, effective)
    assert changed == sorted(BATTLE), changed
    return out, dict(changed_slots=changed, storage=motionstorage.require(out, nb))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    skeleton = json.loads((ROOT / 'content/species/281-cyclonemon.json').read_text())['model']['skeleton']
    data, proof = build(a.source.read_bytes(), skeleton)
    a.out.write_bytes(data)
    print(json.dumps(proof, indent=2, default=str))


if __name__ == '__main__':
    main()
