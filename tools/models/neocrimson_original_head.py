"""NeoCrimson (402): put the unreduced head and jaw back into the reviewed model.

The import recipe keeps bones 13 (jaw) and 14 (head) out of the polygon reduction (meshfix `keep_bones`), so the
importer output now carries those two pieces as the source game has them, while every other piece is byte-identical
to the reduced output the reviewed model was made from. The reviewed model scaled the importer's jaw by the model's
uniform factor and the head by the chibi head factor and then that factor (both rounded to integers, as the
reviewed head and jaw show). This script checks that this function turns the old importer's jaw and head into the
reviewed ones, then applies it to the new importer's jaw and head and writes the reviewed model with those two
pieces swapped. Body, rig and animations stay the reviewed bytes.

    python3 tools/models/neocrimson_original_head.py OLD_SOURCE.MMD NEW_SOURCE.MMD REVIEWED.MMD OUT.MMD

OLD_SOURCE/NEW_SOURCE are the importer outputs (build/neocrimson-out/NeoCrimson.MMD written by `edit.py sources`)
before and after `keep_bones`; REVIEWED is the species' model from `edit.py get 402` before this change."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mmd

JAW, HEAD = 12, 13          # TMD objects of DW1 bones 13 and 14
UNIFORM = 1.0163            # the reviewed model's uniform factor over the importer output
CHIBI_HEAD = 1.52           # the chibi head factor, rounded to integers before UNIFORM


def _r(x):
    return int(round(x))


def transform(i, verts):
    out = []
    for v in verts:
        p = v[:3]
        if i == HEAD:
            p = [_r(c * CHIBI_HEAD) for c in p]
        out.append(tuple(_r(c * UNIFORM) for c in p) + tuple(v[3:]))
    return out


def _faces(t, i, verts):
    """The object's faces as sets of (vertex position, uv) corners plus mode/texture page: independent of the
    vertex and face order."""
    out = set()
    for p in t.objects[i].prims:
        d = p.decode()
        uv = d['uv'] or [None] * len(d['verts'])
        out.add((d['mode'], d['flag'], d['cba'], d['tsb'],
                 tuple(sorted((tuple(verts[k][:3]), tuple(u) if u else None) for k, u in zip(d['verts'], uv)))))
    return out


def check(old, reviewed):
    for i in (JAW, HEAD):
        got = transform(i, old.obj_verts(i))
        if sorted(got) != sorted(reviewed.obj_verts(i)):
            raise SystemExit(f'object {i}: the transform does not give the reviewed vertices')
        if _faces(old, i, got) != _faces(reviewed, i, list(reviewed.obj_verts(i))):
            raise SystemExit(f'object {i}: the reviewed faces are not the old importer faces')
        norms = lambda t: sorted(t.norms[t.objects[i].norm_start:t.objects[i].norm_start + t.objects[i].nnorm])
        if norms(old) != norms(reviewed):
            raise SystemExit(f'object {i}: the reviewed normals are not the old importer normals')


def swap(new, reviewed):
    """The reviewed TMD with the jaw and head objects (vertices, normals, faces) taken from `new`."""
    t = mmd.TMD()
    t.id, t.flags = reviewed.id, reviewed.flags
    for i, ob in enumerate(reviewed.objects):
        src, sob = (new, new.objects[i]) if i in (JAW, HEAD) else (reviewed, ob)
        o = mmd.TMDObject()
        o.scale = sob.scale
        verts = transform(i, src.obj_verts(i)) if i in (JAW, HEAD) else list(src.obj_verts(i))
        norms = src.norms[sob.norm_start:sob.norm_start + sob.nnorm]
        o.vert_start, o.nvert = len(t.verts), len(verts)
        o.norm_start, o.nnorm = len(t.norms), len(norms)
        t.verts += verts
        t.norms += norms
        o.prims = list(sob.prims)
        t.objects.append(o)
    return t


def _disjoint(t):
    """Every face's normal indices stay inside its own object's range (the rebuilt pools do not overlap)."""
    for i, ob in enumerate(t.objects):
        for p in ob.prims:
            d = p.decode()
            if any(n >= ob.nnorm for n in d['norms']) or any(k >= ob.nvert for k in d['verts']):
                raise SystemExit(f'object {i}: a face indexes outside its own vertices or normals')


def main(argv):
    if len(argv) != 4:
        raise SystemExit(__doc__)
    old_p, new_p, rev_p, out_p = argv
    load = lambda p: mmd.MMD.parse(Path(p).read_bytes(), 34)
    old, new, rev = load(old_p), load(new_p), load(rev_p)
    check(old.tmd, rev.tmd)
    for i in range(len(rev.tmd.objects)):
        if i not in (JAW, HEAD) and (old.tmd.obj_verts(i) != new.tmd.obj_verts(i)
                                     or [p.raw for p in old.tmd.objects[i].prims] != [p.raw for p in new.tmd.objects[i].prims]):
            raise SystemExit(f'object {i}: the new importer output changed a piece other than the jaw and head')
    _disjoint(rev.tmd)
    rev.tmd = swap(new.tmd, rev.tmd)
    _disjoint(rev.tmd)
    data = rev.build()
    Path(out_p).write_bytes(data)
    print(f'{out_p}: {len(data)} B, {sum(len(o.prims) for o in rev.tmd.objects)} faces, '
          f'jaw {rev.tmd.objects[JAW].nvert} verts / {len(rev.tmd.objects[JAW].prims)} faces, '
          f'head {rev.tmd.objects[HEAD].nvert} verts / {len(rev.tmd.objects[HEAD].prims)} faces')


if __name__ == '__main__':
    main(sys.argv[1:])
