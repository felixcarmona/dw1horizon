"""SaberLeomon on Garurumon's rig (tools/models/saberleomon_graft.py).

The packing, the palette and 258's rows are tested on their own. The model test needs the DW1 extraction and a
finished build (its source-games replay SaberLeomon, the head's source), named by SABERLEOMON_GRAFT_BUILD; without it,
it is skipped:

    SABERLEOMON_GRAFT_BUILD=build/NAME python3 -m unittest tools.test_saberleomon_graft"""
import json
import math
import os
from pathlib import Path
import sys
import unittest
from unittest import mock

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


def _quad(a, b, c, d, uv, cba):
    return dict(verts=[a, b, c, d], uv=uv, norms=[0, 0, 0, 0], cba=cba, tsb=5, mode=60, flag=0, colors=[])


def _tri(a, b, c, uv):
    return dict(verts=[a, b, c], uv=uv, norms=[0, 0, 0], cba=0, tsb=5, mode=52, flag=0, colors=[])


def _boundary(prims):
    """Edges used by one face only."""
    from collections import Counter
    count = Counter(e for d in prims for e in graft._edges(d['verts']))
    return {e for e, n in count.items() if n == 1}


def _saber_part(model, skeleton, bone):
    """(verts, normals, faces) of one of SaberLeomon's bones in its idle's world space, the head with its chin
    closed, as build() takes them."""
    M = graft.idle_worlds(model, skeleton)[bone]
    o = skeleton[bone][0]
    verts = [graft._to_world(M, v[:3]) for v in model.tmd.obj_verts(o)]
    prims = [p.decode() for p in model.tmd.objects[o].prims]
    count = max(n + 1 for d in prims for n in d['norms'])
    norms = [[c / 4096 for c in n[:3]] for n in model.tmd.obj_norms(o)[:count]]
    return graft.close_chin(verts, norms, prims) if bone == graft.SABER_HEAD else (verts, norms, prims)


class Chin(unittest.TestCase):
    """close_chin on a small stand-in: a chin quad (0 1 2 3, top edge 2-3), the throat strip rising from that edge
    (4 3 5 2, its upper corners 4 and 5 standing outside the chin's sides) and a triangle on each of its sides."""
    CHIN_ROW, MOUTH_ROW = 4 << 6, 3 << 6

    def setUp(self):
        self.verts = [[0, 0, 0], [10, 0, 0], [0, -20, 0], [10, -20, 0], [12, -40, 2], [-2, -40, 2], [-10, -30, 5],
                      [20, -30, 5]]
        self.norms = [[0, 0, -1]]
        prims = [_quad(0, 1, 2, 3, [(40, 0), (40, 10), (20, 0), (20, 10)], self.CHIN_ROW),
                 _quad(4, 3, 5, 2, [(60, 9), (61, 0), (79, 9), (77, 0)], self.MOUTH_ROW),
                 _tri(6, 5, 2, [(0, 0), (8, 0), (8, 8)]),
                 _tri(7, 3, 4, [(0, 0), (8, 8), (0, 8)])]
        self.prims = prims
        self.patch = mock.patch.dict(graft.CHIN, chin=0, throat=1, cut=0.25)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_band_reads_the_chin_and_the_rest_the_mouth(self):
        verts, norms, prims = graft.close_chin(self.verts, self.norms, self.prims)
        upper, band = prims[1], prims[-1]
        self.assertEqual((band['cba'], band['tsb']), (self.CHIN_ROW, 5))
        self.assertEqual(upper['cba'], self.MOUTH_ROW)
        corners = dict(zip(band['verts'], band['uv']))
        self.assertEqual((corners[2], corners[3]), ((20, 0), (20, 10)))         # the chin's own texels at the fold
        self.assertEqual(len(verts), 10)
        mids = [v for v in band['verts'] if v >= 8]
        self.assertEqual(sorted(mids), [8, 9])
        for v in mids:                                                          # mirrored: 5 units over a 20 unit chin
            self.assertEqual(corners[v][0], 25)
        self.assertEqual(sorted(upper['verts']), [4, 5, 8, 9])
        self.assertEqual(prims[0], self.prims[0])

    def test_upper_corners_within_the_chin_sides(self):
        verts, _, _ = graft.close_chin(self.verts, self.norms, self.prims)
        self.assertEqual(verts[5][0], 0)
        self.assertEqual(verts[4][0], 10)
        self.assertEqual(verts[8][1], -25)

    def test_no_edge_left_open(self):
        _, _, prims = graft.close_chin(self.verts, self.norms, self.prims)
        self.assertEqual(_boundary(prims) - _boundary(self.prims), set())
        self.assertEqual(len(prims), len(self.prims) + 3)

    def test_throat_must_rise_from_the_chin(self):
        prims = list(self.prims)
        prims[1] = _quad(4, 6, 5, 7, prims[1]['uv'], self.MOUTH_ROW)
        with self.assertRaises(ValueError):
            graft.close_chin(self.verts, self.norms, prims)


SPECIES = 'content/species/258-saberleomon.json'


class Rows(unittest.TestCase):
    """258's model is made by the provider's graft step and plays Garurumon's clips (content/models/imports)."""
    def test_registry(self):
        row = json.loads((ROOT / 'content/models/imports/models.json').read_text())['258']
        self.assertEqual(row['graft'], 'tools.models.saberleomon_graft')
        self.assertEqual((row['native_animation_donor'], row['technique_clips_from']), (graft.GARURUMON,) * 2)
        self.assertNotIn('field_overlay', row)
        self.assertNotIn('258', json.loads((ROOT / 'content/models/imports/pace.json').read_text()))
        self.assertNotIn('258', json.loads((ROOT / 'content/models/imports/battle-rebuilds.json').read_text()))

    def test_every_technique_has_a_garurumon_clip(self):
        moves = json.loads((ROOT / SPECIES).read_text())['techniques']
        donor = json.loads((ROOT / 'content/species/22-garurumon.json').read_text())['techniques']
        row = json.loads((ROOT / 'content/models/imports/technique-clips.json').read_text())['258']
        self.assertLessEqual(0x2E + len(moves), graft.SLOTS)
        for move in moves:
            self.assertIn(row.get(move, move), donor, move)

    def test_record_points_on_the_graft_rig(self):
        s = json.loads((ROOT / SPECIES).read_text())
        self.assertNotIn('slot_aliases', s['model'])
        self.assertEqual(len(s['model']['skeleton']), len(graft.GARU_SKELETON))
        self.assertEqual(s['condition_bubble'][3], graft.HEAD_BONE)
        for e in s['effect_origins']:
            self.assertGreaterEqual(graft.GARU_SKELETON[e[4]][0], 0, e)


@unittest.skipUnless(BUILD and DISC.is_dir(), 'needs SABERLEOMON_GRAFT_BUILD (a finished build) and extracted/')
class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (saber, cls.st), b = graft._inputs(BUILD, str(DISC))
        cls.sm, cls.ss = graft.sized_saberleomon(saber), graft.SABER_SKELETON
        (cls.gm, cls.gt), cls.gs = graft.garurumon(b.disc), graft.GARU_SKELETON
        cls.data, cls.texture, cls.skeleton = graft.build(cls.gm, cls.gs, cls.gt, cls.sm, cls.ss, cls.st)
        cls.shipped = graft.grafted(b.disc, saber, cls.st)
        cls.model = mmd.MMD.parse(cls.data, len(cls.skeleton))
        cls.garu = mmd.MMD.parse(cls.gm, len(cls.gs))

    def test_rebuilds_and_keeps_garurumons_clips(self):
        self.assertEqual(self.model.build(), self.data)
        self.assertEqual(self.model.anims.build(), self.garu.anims.build())

    def test_shipped_model_and_rows(self):
        """What the provider ships: this model with technique slots up to 0x3D, on the skeleton 258's record names,
        which is Garurumon's as the executable has it."""
        data, texture, skeleton = self.shipped
        self.assertEqual(texture, self.texture)
        self.assertEqual(skeleton, self.skeleton)
        model = mmd.MMD.parse(data, len(skeleton))
        self.assertEqual(len(model.anims.table), graft.SLOTS)
        self.assertEqual(model.anims.table[:len(self.model.anims.table)], self.model.anims.table)
        self.assertEqual([list(b) for b in skeleton], json.loads((ROOT / SPECIES).read_text())['model']['skeleton'])
        self.assertEqual([list(b) for b in graft.GARU_SKELETON], [list(b) for b in mmd.exe().skeleton[graft.GARURUMON]])

    def test_skeleton(self):
        self.assertEqual([p for _, p in self.skeleton], [p for _, p in self.gs])
        for bone in (graft.HEAD_BONE, graft.JAW_BONE, graft.TAIL_BONE):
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
        sources = [d for b in (graft.SABER_HEAD, graft.SABER_JAW) for d in _saber_part(saber_model, self.ss, b)[2]]

        def colours(t, d, cells, dx=0, dy=0):
            row = (d['cba'] >> 6) - graft.CLUT_ROW0
            return [t.pal[row][t.idx[(y + dy) * t.w + x + dx]] for x, y in sorted(cells)]
        head = [p.decode() for b in (graft.HEAD_BONE, graft.JAW_BONE)
                for p in self.model.tmd.objects[self.skeleton[b][0]].prims]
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

    def test_chin_closed(self):
        """SaberLeomon's head stays closed after the chin's cut, and the band under the jaw reads the chin's
        palette row and the chin's own texels (moved with them) where it meets it."""
        saber_model = mmd.MMD.parse(self.sm, len(self.ss))
        o = self.ss[graft.SABER_HEAD][0]
        old = [p.decode() for p in saber_model.tmd.objects[o].prims]
        _, _, closed = _saber_part(saber_model, self.ss, graft.SABER_HEAD)
        self.assertEqual(_boundary(old), set())
        self.assertEqual(_boundary(closed), set())
        head = [p.decode() for p in self.model.tmd.objects[self.skeleton[graft.HEAD_BONE][0]].prims]
        chin, upper, band = head[graft.CHIN['chin']], head[graft.CHIN['throat']], head[len(closed) - 1]
        self.assertEqual(band['cba'], chin['cba'])
        self.assertNotEqual(upper['cba'], chin['cba'])
        chin_uv = dict(zip(chin['verts'], chin['uv']))
        for v, uv in zip(band['verts'], band['uv']):
            if v in chin_uv:
                self.assertEqual(uv, chin_uv[v])

    def _jaw_world(self, delta):
        """The jaw object's vertices in world space with Garurumon's jaw bone turned `delta` (1/4096 turn) about its
        own hinge from its idle pose."""
        player = mmd.AnimPlayer(self.model.anims.anims[self.model.anims.table[0]], len(self.skeleton), 0)
        player.tick(stop_at_infinite_loop=True)
        pose = [list(v) for v in player.pose]
        pose[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
        pose[graft.JAW_BONE][4] += delta
        world = {}

        def get(b):
            if b not in world:
                v = pose[b]
                R = mmd.rot_matrix(*v[3:6])
                L = [[R[i][j] * v[j] / 4096 for j in range(3)] + [v[6 + i]] for i in range(3)] + [[0, 0, 0, 1]]
                p = self.skeleton[b][1]
                world[b] = mmd.mat_mul(get(p), L) if p >= 0 else L
            return world[b]
        M = get(graft.JAW_BONE)
        return [graft._to_world(M, v[:3]) for v in self.model.tmd.obj_verts(self.skeleton[graft.JAW_BONE][0])]

    def test_jaw_is_its_own_object_on_garurumons_jaw_bone(self):
        """The jaw's faces are SaberLeomon's jaw alone (not the head's), on bone 5, a child of the head bone."""
        self.assertEqual(self.skeleton[graft.JAW_BONE][1], graft.HEAD_BONE)
        saber_model = mmd.MMD.parse(self.sm, len(self.ss))
        jaw = self.model.tmd.objects[self.skeleton[graft.JAW_BONE][0]]
        head = self.model.tmd.objects[self.skeleton[graft.HEAD_BONE][0]]
        self.assertEqual(len(jaw.prims), len(saber_model.tmd.objects[self.ss[graft.SABER_JAW][0]].prims))
        self.assertGreater(len(head.prims), len(jaw.prims) // 2)
        for p in jaw.prims:                                  # no face reaches into the head's vertices
            self.assertLess(max(p.decode()['verts']), jaw.nvert)

    def test_jaw_opens_with_garurumons_jaw_bone(self):
        """Closed, the jaw sits where SaberLeomon's own jaw does under the head's placement; opened, it swings
        about the jaw bone's hinge (every vertex moves, none by more than its distance from the hinge times the
        turn) while the head does not move."""
        saber_model = mmd.MMD.parse(self.sm, len(self.ss))
        gw = graft.idle_worlds(mmd.MMD.parse(self.data, len(self.skeleton)), self.skeleton)
        sw = graft.idle_worlds(saber_model, self.ss)
        gj, sj = graft._origin(gw[graft.HEAD_BONE]), graft._origin(sw[graft.SABER_HEAD])
        want = [[gj[k] + graft.HEAD_SCALE * (p[k] - sj[k]) + graft.HEAD_OFFSET[k] for k in range(3)]
                for p in _saber_part(saber_model, self.ss, graft.SABER_JAW)[0]]
        closed = self._jaw_world(0)
        for a, b in zip(closed, want):
            for k in range(3):
                self.assertAlmostEqual(a[k], b[k], delta=2.5)
        opened = self._jaw_world(400)
        hinge = graft._origin(gw[graft.JAW_BONE])
        radian = 400 * 2 * math.pi / 4096
        moved = 0
        for a, b in zip(closed, opened):
            d = math.dist(a, b)
            moved += d > 1
            self.assertLessEqual(d, math.dist(a, hinge) * 2 * math.sin(radian / 2) + 3)
        self.assertGreater(moved, len(closed) // 2)

    def test_no_kept_face_reads_where_the_blinks_write(self):
        """Garurumon's clips still copy its eye frames over its (now undrawn) eyes on every blink: no grafted face may
        read there. (A kept body face touches the copied rectangle's last row, as on the disc: the copies are
        Garurumon's own frames, so it reads what it always did.)"""
        written = graft._texture_anim_cells(self.garu, 256, 128)
        self.assertTrue(written)
        for bone in (graft.HEAD_BONE, graft.JAW_BONE, graft.TAIL_BONE):
            for p in self.model.tmd.objects[self.skeleton[bone][0]].prims:
                d = p.decode()
                if d['uv']:
                    self.assertFalse(graft._cover(graft._uv_tris(d), 256, 128) & written)


if __name__ == '__main__':
    unittest.main()
