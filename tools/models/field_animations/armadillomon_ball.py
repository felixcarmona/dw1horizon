"""Armadillomon's rolled-up ball shown only while it rolls.

Offline authoring only: player builds replay the pinned plain delta. Run with --source and --out, then store the
result with tools/models/edit.py put 185.

The Card Battle model carries the curled-up shell as its own piece (bone 22) over the whole body. The card game
never moves or scales it, so it covered the standing body in every clip: a barrel with the head, paws and tail
sticking out, hiding the segmented back and the blue belly. Here every program but the two rolling attacks (slots
0x2F and 0x39) sets that piece's scale to zero. Mesh, texture, motion, timing and events stay exact.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import mmd  # noqa: E402
import motionstorage  # noqa: E402

SOURCE = 'a289beb72cb78909d9a8e3b142576f007d2c3b834f3dab1a05d746e141fc7b52'
SPECIES = 185
NB = 23
BALL = 22
ROLLS = (0x2F, 0x39)
FULL = [4096, 4096, 4096]


def hidden(anim):
    """A copy of `anim` that keeps the ball at scale zero."""
    out = copy.deepcopy(anim)
    if not out.has_scale:
        out.pose = [FULL + list(v) for v in out.pose]
        out.has_scale = True
    out.pose[BALL - 1][:3] = [0, 0, 0]           # the initial pose starts at bone 1
    for ins in out.instrs:
        if ins['op'] != 'key':
            continue
        for bone in ins['bones']:
            if bone['bone'] == BALL:
                bone['vals'] = {k: v for k, v in bone['vals'].items() if k not in ('sx', 'sy', 'sz')}
        ins['bones'] = [b for b in ins['bones'] if b['vals']]
    return out


def build(data, skeleton):
    if hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError('requires the reviewed Armadillomon model')
    mmd.exe().add_type(SPECIES, skeleton)
    source = mmd.MMD.parse(data, NB)
    source.type = SPECIES
    result = copy.deepcopy(source)
    table = source.anims.table
    rolling = {table[s] for s in ROLLS}
    streams = {i for i in table if i is not None}
    assert not rolling & {i for s, i in enumerate(table) if s not in ROLLS}, 'a roll shares its program'
    for i in sorted(streams - rolling):
        result.anims.anims[i] = hidden(source.anims.anims[i])
    for anim in result.anims.anims:
        anim.tail = b''
    output = result.build()
    effective = mmd.MMD.parse(output, NB)
    assert effective.tmd.build() == source.tmd.build()
    assert effective.anims.table == table
    return output, dict(source_sha256=SOURCE, output_sha256=hashlib.sha256(output).hexdigest(),
                        hidden_slots=[s for s, i in enumerate(table) if i is not None and i not in rolling],
                        storage=motionstorage.require(output, NB))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--report', type=Path)
    a = p.parse_args()
    skeleton = json.loads((ROOT / 'content/species/185-armadillomon.json').read_text())['model']['skeleton']
    data, proof = build(a.source.read_bytes(), skeleton)
    a.out.write_bytes(data)
    text = json.dumps(proof, indent=2) + '\n'
    if a.report:
        a.report.write_text(text)
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
