"""Botamon (type 1) -> Chicomon: Botamon's own shape with its two ears pressed back into the dome, one of them copied
to the middle of the head (made symmetrical), the whole 10% lower, in one plain bright blue. No face yet: the page is
a single colour, so Botamon's blink and mouth copies change nothing until a face is drawn on it.
Everything is read from the player's Botamon; no vertex is written here.

    .venv/bin/python tools/models/babies/authoring/chicomon.py      # build/babies-authoring/Chicomon.MMD/.TIM
"""
import os
import numpy as np
from lib import Baby, mmd, OUT

b = Baby('Chicomon', 1)
tmd = b.m.tmd
ob = tmd.objects[0]
pose = [list(v) for v in mmd.simulate(b.m.anims.anims[b.m.anims.table[0]], mmd.exe().bone_count[1])[0][0]]
pose[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
(bone,) = [i for i, (oi, _) in enumerate(mmd.exe().skeleton[1]) if oi == 0]
M = np.array(mmd.bone_matrices(b.m, pose)[bone], float)
R, T = M[:3, :3], M[:3, 3]
V0 = np.array([v[:3] for v in tmd.obj_verts(0)], float) @ R.T + T        # posed: y up is negative, ground at 0

tris = []                                                                 # in drawing order, winding kept
for p in ob.prims:
    ids = p.decode()['verts']
    for c in [(0, 1, 2)] + ([(1, 3, 2)] if len(ids) == 4 else []):
        tris.append(np.array([V0[ids[k]] for k in c]))

CENTRE, RADII = np.array((0, -45, 0.)), np.array((73, 48, 72.))
EAR = range(92, 148)                                                      # one of Botamon's ears


def dome(p):
    q = (p - CENTRE) / RADII
    d = np.linalg.norm(q)
    if p[1] < CENTRE[1] and d > 1:
        q = q / d
    return CENTRE + q * RADII


body = [np.array([dome(p) for p in t]) for t in tris]
ear = [tris[i] for i in EAR]
q = np.concatenate(ear)
ear = [t - [(q[:, 0].min() + q[:, 0].max()) / 2, 10, 0] for t in ear]


def clip(t):
    """The half of a triangle with x <= 0, same winding."""
    out = []
    for i in range(len(t)):
        a, c = t[i], t[(i + 1) % len(t)]
        if a[0] <= 0:
            out.append(a)
        if (a[0] <= 0) != (c[0] <= 0):
            out.append(a + (c - a) * (a[0] / (a[0] - c[0])))
    return [np.array([out[0], out[i], out[i + 1]]) for i in range(1, len(out) - 1)]


half = [x for t in ear for x in clip(t)]
ear = half + [(t * [-1, 1, 1])[[0, 2, 1]] for t in half]

verts, index, faces, nacc = [], {}, [], []
for part, group in enumerate((body, ear)):
    for t in group:
        t = t * [1, 0.9, 1]
        local = np.rint((t - T) @ np.linalg.inv(R).T).astype(int)
        ids = []
        for p in local:
            key = (part,) + tuple(p)
            if key not in index:
                index[key] = len(verts)
                verts.append(tuple(int(v) for v in p))
                nacc.append(np.zeros(3))
            ids.append(index[key])
        if len(set(ids)) < 3:
            continue
        n = -np.cross(local[1] - local[0], local[2] - local[0]).astype(float)   # front faces wind this way
        for i in ids:
            nacc[i] += n
        faces.append(ids)
nrm = [n / max(np.linalg.norm(n), 1e-9) for n in nacc]

tmd.verts = [v + (0,) for v in verts]
tmd.norms = [(int(round(x * 4096)), int(round(y * 4096)), int(round(z * 4096)), 0) for x, y, z in nrm]
ob.vert_start, ob.nvert, ob.norm_start, ob.nnorm = 0, len(verts), 0, len(verts)
ob.prims = [mmd.Prim.encode(dict(mode=0x34, flag=0, olen=9, uv=[(200, 100), (210, 100), (200, 110)], cba=0x7A00,
                                 tsb=5, uvpad=[0], colors=[], norms=f, verts=f, pad=[])) for f in faces]

b.tex[:] = (96, 160, 184, 255)                                            # Veemon's bright blue

print(b.save())
print('verts', len(verts), 'faces', len(faces), 'mmd bytes', os.path.getsize(os.path.join(OUT, 'Chicomon.MMD')))
y = (np.array(verts) @ R.T + T)[:, 1]
print('posed height', -y.min(), 'bottom', y.max())
