"""SaberLeomon on Garurumon's rig (tools/models/saberleomon_graft.py).

The packing and the palette are tested on their own. The model test needs the DW1 extraction and a finished build
(its species/258 model is the head's source), named by SABERLEOMON_GRAFT_BUILD; without it, it is skipped:

    SABERLEOMON_GRAFT_BUILD=build/NAME python3 -m unittest tools.test_saberleomon_graft"""
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))
import mmd  # noqa: E402
from tools.models import saberleomon_graft as graft  # noqa: E402

BUILD = os.environ.get('SABERLEOMON_GRAFT_BUILD')
DISC = ROOT / 'extracted'


class Pack(unittest.TestCase):
    def test_kept_in_place_when_free(self):
        cells = {(5, 5), (6, 5)}
        self.assertEqual(graft.pack(set(), [(['a'], cells, {'a': cells})], 16, 8), [(['a'], cells, (0, 0))])

    def test_moved_off_busy_texels_and_off_each_other(self):
        busy = {(x, y) for x in range(4) for y in range(4)}
        a, b = {(0, 0), (1, 0)}, {(0, 0)}
        placed = graft.pack(busy, [(['a'], a, {'a': a}), (['b'], b, {'b': b})], 8, 4)
        texels = [{(x + dx, y + dy) for x, y in cells} for _, cells, (dx, dy) in placed]
        self.assertFalse(texels[0] & busy or texels[1] & busy or texels[0] & texels[1])

    def test_split_when_whole_does_not_fit(self):
        busy = {(x, 0) for x in range(4)} | {(x, 1) for x in range(2, 4)}       # free: (0,1), (1,1) and row 2
        a, b = {(0, 1), (1, 1)}, {(1, 2), (2, 2)}
        placed = graft.pack(busy, [(['a', 'b'], a | b, {'a': a, 'b': b})], 4, 3)
        self.assertEqual(sorted(m for members, _, _ in placed for m in members), ['a', 'b'])

    def test_no_room_raises(self):
        busy = {(x, y) for x in range(4) for y in range(2)}
        with self.assertRaises(ValueError):
            graft.pack(busy, [(['a'], {(0, 0)}, {'a': {(0, 0)}})], 4, 2)


@unittest.skipUnless(BUILD and DISC.is_dir(), 'needs SABERLEOMON_GRAFT_BUILD (a finished build) and extracted/')
class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.gm, cls.gs, cls.gt, cls.sm, cls.ss, cls.st), _ = graft._inputs(BUILD, str(DISC))
        cls.data, cls.texture, cls.skeleton = graft.build(cls.gm, cls.gs, cls.gt, cls.sm, cls.ss, cls.st)
        cls.model = mmd.MMD.parse(cls.data, len(cls.skeleton))
        cls.garu = mmd.MMD.parse(cls.gm, len(cls.gs))

    def test_rebuilds_and_keeps_garurumons_clips(self):
        self.assertEqual(self.model.build(), self.data)
        self.assertEqual(self.model.anims.build(), self.garu.anims.build())

    def test_skeleton(self):
        self.assertEqual([p for _, p in self.skeleton], [p for _, p in self.gs])
        self.assertEqual(self.skeleton[5][0], -1)
        for bone in (graft.HEAD_BONE, graft.TAIL_BONE):
            self.assertGreaterEqual(self.skeleton[bone][0], 0)
        for bone, (obj, _) in enumerate(self.gs):
            if obj >= 0 and bone not in graft.DROP + (graft.BLADE_BONE,):
                self.assertEqual([p.raw for p in self.model.tmd.objects[self.skeleton[bone][0]].prims],
                                 [p.raw for p in self.garu.tmd.objects[obj].prims], bone)
                self.assertEqual(self.model.tmd.obj_verts(self.skeleton[bone][0]), self.garu.tmd.obj_verts(obj))

    def test_every_face_reads_its_own_texels(self):
        """Each textured face of the new head and tuft samples the same colours as in SaberLeomon's texture, and
        Garurumon's kept faces the same as in its gold texture."""
        tim, saber, gold = mmd.Tim4(self.texture), mmd.Tim4(self.st), mmd.Tim4(graft.gold(self.gt))
        saber_model = mmd.MMD.parse(self.sm, len(self.ss))
        sources = [d for b in (graft.SABER_HEAD, graft.SABER_JAW)
                   for d in (p.decode() for p in saber_model.tmd.objects[self.ss[b][0]].prims)]

        def colours(t, d, cells, dx=0, dy=0):
            row = (d['cba'] >> 6) - graft.CLUT_ROW0
            return [t.pal[row][t.idx[(y + dy) * t.w + x + dx]] for x, y in sorted(cells)]
        head = [p.decode() for p in self.model.tmd.objects[self.skeleton[graft.HEAD_BONE][0]].prims]
        self.assertEqual(len(head), len(sources))
        for new, old in zip(head, sources):
            if old['uv']:
                dx, dy = (new['uv'][0][k] - old['uv'][0][k] for k in (0, 1))
                self.assertEqual(new['uv'], [(u + dx, v + dy) for u, v in old['uv']])
                cells = graft._cover(graft._uv_tris(old), saber.w, saber.h)
                self.assertEqual(colours(tim, new, cells, dx, dy), colours(saber, old, cells))
        for bone, (obj, _) in enumerate(self.gs):
            if obj >= 0 and bone not in graft.DROP:
                for p in self.garu.tmd.objects[obj].prims:
                    d = p.decode()
                    if d['uv']:
                        cells = graft._cover(graft._uv_tris(d), tim.w, tim.h)
                        self.assertEqual(colours(tim, d, cells), colours(gold, d, cells), bone)

    def test_tuft_reads_its_own_texels(self):
        """The tail tip holds the tuft's faces three times over (crossed), each sampling its source's colours."""
        tim, saber = mmd.Tim4(self.texture), mmd.Tim4(self.st)
        saber_model = mmd.MMD.parse(self.sm, len(self.ss))
        tail = [p.decode() for p in saber_model.tmd.objects[self.ss[graft.SABER_TAIL][0]].prims]
        tuft = [p.decode() for p in self.model.tmd.objects[self.skeleton[graft.TAIL_BONE][0]].prims]
        self.assertEqual(len(tuft) % 3, 0)
        n = len(tuft) // 3
        self.assertGreater(n, 0)
        for k in (1, 2):                              # the same faces, texture and all, on their own vertices
            self.assertEqual([d['uv'] for d in tuft[k * n:(k + 1) * n]], [d['uv'] for d in tuft[:n]])
        for new in tuft:
            matches = []
            for old in tail:
                if old['uv'] and len(old['uv']) == len(new['uv']):
                    dx, dy = (new['uv'][0][k] - old['uv'][0][k] for k in (0, 1))
                    if new['uv'] == [(u + dx, v + dy) for u, v in old['uv']]:
                        cells = graft._cover(graft._uv_tris(old), saber.w, saber.h)
                        row_new, row_old = ((d['cba'] >> 6) - graft.CLUT_ROW0 for d in (new, old))
                        matches.append([tim.pal[row_new][tim.idx[(y + dy) * tim.w + x + dx]] for x, y in sorted(cells)] ==
                                       [saber.pal[row_old][saber.idx[y * saber.w + x]] for x, y in sorted(cells)])
            self.assertIn(True, matches)

    def test_no_kept_face_reads_where_the_blinks_write(self):
        """Garurumon's clips still copy its eye frames over its (now undrawn) eyes on every blink: no grafted face may
        read there. (A kept body face touches the copied rectangle's last row, as on the disc: the copies are
        Garurumon's own frames, so it reads what it always did.)"""
        written = graft._texture_anim_cells(self.garu, 256, 128)
        self.assertTrue(written)
        for bone in (graft.HEAD_BONE, graft.TAIL_BONE):
            for p in self.model.tmd.objects[self.skeleton[bone][0]].prims:
                d = p.decode()
                if d['uv']:
                    self.assertFalse(graft._cover(graft._uv_tris(d), 256, 128) & written)


if __name__ == '__main__':
    unittest.main()
