"""meshfix keep_bones: the kept bones come out as the source has them, every other bone as without the key."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshfix  # noqa: E402
import mmdport  # noqa: E402


def grid(n, lift):
    verts = [(x * 10, y * 10, ((x * 7 + y * 3) % 5) * lift) for y in range(n) for x in range(n)]
    prims = []
    for y in range(n - 1):
        for x in range(n - 1):
            a = y * n + x
            for t in ((a, a + 1, a + n), (a + 1, a + n + 1, a + n)):
                prims.append(dict(verts=list(t), norms=None, uvs=None, row=0))
    return verts, prims


def model():
    bones = []
    for i, (n, lift) in enumerate(((9, 3), (7, 4), (6, 2))):
        verts, prims = grid(n, lift)
        bones.append(dict(parent=i - 1, offset=(0, 0, 0), rest=mmdport.IDENTITY_Q, verts=verts, norms=[], prims=prims))
    return mmdport.Model('keep', bones, bytearray(32768), [[0] * 16], {})


PARAMS = dict(prims=120, kappa=0.3, kmove=0.3, quad_angle=25.0, hidden=False, split=False,
              preserve_components=False, preserve_boundaries=False)


class KeepBones(unittest.TestCase):
    def test_kept_bone_is_untouched_and_the_others_reduce_as_without_the_key(self):
        plain, kept = model(), model()
        source = copy.deepcopy(kept.bones[1])
        meshfix.apply(plain, dict(PARAMS))
        meshfix.apply(kept, dict(PARAMS, keep_bones=[2]))
        self.assertEqual({k: kept.bones[1][k] for k in ('verts', 'norms', 'prims')},
                         {k: source[k] for k in ('verts', 'norms', 'prims')})
        for i in (0, 2):
            self.assertEqual(kept.bones[i]['prims'], plain.bones[i]['prims'])
            self.assertEqual(kept.bones[i]['verts'], plain.bones[i]['verts'])
        self.assertLess(len(plain.bones[1]['prims']), len(source['prims']))
        self.assertEqual(meshfix.prim_count(kept),
                         meshfix.prim_count(plain) - len(plain.bones[1]['prims']) + len(source['prims']))

    def test_a_kept_bone_without_faces_is_refused(self):
        m = model()
        m.bones[2]['prims'], m.bones[2]['verts'] = [], []
        with self.assertRaises(SystemExit):
            meshfix.apply(m, dict(PARAMS, keep_bones=[3]))


if __name__ == '__main__':
    unittest.main()
