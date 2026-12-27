"""The battle walk and run (slots 35 and 36) play the species' field walk and run (slots 2 and 4).

The engine approaches a target with slot 0x24 (the run) and with 0x23 (the walk, when the Digimon is poisoned or at 20 %
of its HP or less); how fast it closes in is only the clip's root travel per tick. An imported model whose battle movement
was left as the importer's clip (a gait of the source game stretched over 60 to 90 ticks on our rig) crawls at 13 to 28
units a tick where the field run covers 36 to 45. content/models/imports/battle-movement.json lists the species whose two
battle movement slots share the final field walk and run streams, as `field_animations/salamon.py`, `aquilamon.py`,
`lillymon_flight.py` and `quetzalmon_flight.py` do inside their own generators.

It is the provider's last stage, after the field overlays, the size, the care idles, the rig fit and the storage pass:
whatever those made of slots 2 and 4 (retimed, scaled, rigged) is what the battle slots play, and no later stage can
leave them behind. Every other slot, the mesh, the skeleton and the texture stay as they are, and the model only gets
smaller (the two clips the battle slots played are dropped when nothing else uses them).
"""
import json
from pathlib import Path

import mmd
import motioncyclelayer
import motionstorage
from motiondiscidentity import changed_programs

MANIFEST = Path(__file__).resolve().parents[2] / 'content/models/imports/battle-movement.json'
SLOTS = {35: 2, 36: 4}      # battle walk <- field walk, battle run <- field run


def rows():
    """{species id (text): {'slots': [...]}} of content/models/imports/battle-movement.json."""
    return {k: v for k, v in json.loads(MANIFEST.read_text()).items() if not k.startswith('_')}


def slots_of(sid):
    """The battle slots of species `sid` that play its field clips (empty: none)."""
    row = rows().get(str(sid))
    return tuple(row['slots']) if row else ()


def apply(data, skeleton, sid):
    """(model, proof): species `sid`'s battle slots made the field walk and run of `data`, when its manifest row says so."""
    slots = slots_of(sid)
    if not slots:
        return data, dict(applied=False)
    nb = len(skeleton)
    mmd.exe().add_type(int(sid), skeleton)
    old = mmd.MMD.parse(data, nb)
    old.type = int(sid)
    new = mmd.MMD.parse(data, nb)
    new.type = int(sid)
    for slot in slots:
        field = SLOTS[slot]
        if new.anims.table[field] is None:
            raise ValueError(f'{sid}: no field slot {field} for battle slot {slot}')
        new.anims.table[slot] = new.anims.table[field]
    new.anims.anims, new.anims.table = motioncyclelayer.share_identical_streams(new.anims.anims, new.anims.table)
    output = new.build()
    effective = mmd.MMD.parse(output, nb)
    effective.type = int(sid)
    changed = changed_programs(old, effective)
    if not set(changed) <= set(slots):
        raise ValueError(f'{sid}: slots {changed} changed, only {list(slots)} may')
    if effective.tmd.build() != old.tmd.build():
        raise ValueError(f'{sid}: the mesh changed')
    storage = motionstorage.require(output, nb)
    return output, dict(applied=True, slots=list(slots), changed=changed, bytes_before=len(data), bytes_after=len(output),
                        resident_bytes=storage['resident_bytes'], resident_limit=storage['resident_limit'])
