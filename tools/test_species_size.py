import os
import json
import struct
import unittest
from types import SimpleNamespace
from unittest import mock

from tools.models import species_size


class SpeciesSize(unittest.TestCase):
    def test_bone_factor_scales_the_whole_subtree(self):
        skeleton = [(-1, -1), (0, 0), (1, 1), (2, 2), (3, 1)]
        self.assertEqual(species_size.cumulative(skeleton, {2: 1.2, 3: 1 / 1.2}), [1.0, 1.0, 1.2, 1.0, 1.0])
        self.assertEqual(species_size.cumulative(skeleton, {1: 0.5}), [1.0, 0.5, 0.5, 0.5, 0.5])

    def test_preview_draws_the_engines_model_scale(self):
        from tools.models import preview
        self.assertEqual(preview.engine_scale(113), 1.5)       # content/tables/species-rules.json modelScale
        self.assertEqual(preview.engine_scale(133), 1.0)

    def test_record_follows_the_model(self):
        s = {'model': {'height': 500, 'radius': 200}, 'condition_bubble': [10, -100, 0, 2],
             'effect_origins': [[4, 70, 0, 20, 2, 10, 50, -100], [4, 70, 0, 20, 'any', 1, 2, 3]],
             'effect_origin_fallback': [1, 0, -40, 0]}
        proof = dict(factor=0.5, height_before=500, height_after=300, point_scale=[0.5, 0.5, 0.6])
        out = species_size.patch_record(s, proof)
        self.assertEqual(out['model'], {'height': 300, 'radius': 100})
        self.assertEqual(out['condition_bubble'], [6, -60, 0, 2])
        self.assertEqual(out['effect_origins'], [[4, 70, 0, 20, 2, 6, 30, -60], [4, 70, 0, 20, 'any', 1, 2, 3]])
        self.assertEqual(out['effect_origin_fallback'], [1, 0, -20, 0])
        self.assertEqual(s['model']['height'], 500)

    def test_paint_recolours_only_blue_violet_tones(self):
        import mmd
        violet, white = mmd.rgba_to_c15(70, 50, 130), mmd.rgba_to_c15(230, 230, 230)
        ramp = [(10, 10, 10), (100, 100, 100), (200, 200, 200)]
        out = species_size._painted([0, violet, white, violet | 0x8000], ramp)
        self.assertEqual(out[0], 0)
        self.assertEqual(out[1], mmd.rgba_to_c15(100, 100, 100))
        self.assertEqual(out[2], white)
        self.assertEqual(out[3], mmd.rgba_to_c15(100, 100, 100) | 0x8000)

    def test_reshape_scales_turns_and_moves_in_order(self):
        x, y, z = species_size._moved((10, 4, 0), {'scale': [2, 0.5, 1], 'pivot': [5, 0, 0]})
        self.assertEqual((x, y, z), (15, 2, 0))
        x, y, z = species_size._moved((10, 0, 0), {'turn': 90, 'turn_pivot': [0, 0], 'offset': [0, 0, -1]})
        self.assertAlmostEqual(x, 0)
        self.assertAlmostEqual(z, 9)

    def test_matched_colours_follow_brightness(self):
        import mmd
        grey = [mmd.rgba_to_c15(v, v, v) for v in (40, 120, 200)]
        ramp = [mmd.rgba_to_c15(*c) for c in ((60, 30, 20), (150, 100, 80), (250, 200, 170))]
        row = [0] + grey + [grey[0] | 0x8000]
        near = species_size._matched(row, ramp, {'match': 'nearest', 'entries': [1, 3]})
        self.assertEqual(near[:4], [0, ramp[0], ramp[1], ramp[2]])
        self.assertEqual(near[4], row[4])
        lifted = species_size._matched(row, ramp, {'match': 'nearest', 'lift': 80, 'entries': [1, 4]})
        self.assertEqual(lifted[1], ramp[1])
        self.assertEqual(lifted[4], ramp[1] | 0x8000)
        steps = species_size._matched(row, ramp, {'match': 'steps', 'lo': 0, 'span': 240, 'entries': [1, 3]})
        self.assertEqual(steps[1:4], [ramp[0], ramp[1], ramp[2]])
        ranked = species_size._matched(row, list(reversed(ramp)), {'match': 'rank', 'entries': [1, 3], 'bias': 1})
        self.assertEqual(ranked[1:4], [ramp[1], ramp[2], ramp[2]])

    def test_a_release_can_take_its_own_factor(self):
        row = {'target': 1.4, 'factor': 1.1, 'variants': {'dw3-us': {'factor': 1.3}}}
        self.assertEqual(species_size.variant_row(row, 'dw3-us')['factor'], 1.3)
        self.assertEqual(species_size.variant_row(row, None)['factor'], 1.1)
        self.assertEqual(species_size.variant_row({'factor': 1.1}, 'dw3-us'), {'factor': 1.1})

    def test_manifest_rows_are_complete(self):
        rows = species_size.rows()
        for sid, row in rows.items():
            self.assertTrue(0 <= int(sid) < 512, sid)
            self.assertTrue(0.3 < row['factor'] < 2.5, sid)
            self.assertIn('target', row)
            for bone, k in row.get('bones', {}).items():
                self.assertTrue(int(bone) > 0 and 0.5 < k < 2.0, sid)
            for bone, k in row.get('width', {}).items():
                self.assertTrue(int(bone) > 0 and all(0.5 < c < 2.5 for c in (k if isinstance(k, list) else [k])), sid)
            for cut in row.get('squash', []):
                self.assertTrue(int(cut['bone']) > 0 and cut['axis'] in (0, 1, 2) and 0.5 < cut['k'] < 1.5 and cut['k'] != 1, sid)
                self.assertFalse('verts' in cut and 'below' in cut, sid)
            for move in row.get('joints', []):
                self.assertTrue(all(int(b) > 0 for b in move['bones']) and move['axis'] in (0, 1, 2) and 0.1 < move['k'] < 2.5, sid)
            self.assertTrue(all(int(b) > 0 for b in row.get('ground', [])), sid)
            for move in row.get('move', []):
                self.assertTrue(int(move['bone']) > 0 and move['by'], sid)
                self.assertTrue(all(0 <= int(n) < move['nverts'] and len(d) == 3 for n, d in move['by'].items()), sid)
            for part in row.get('paint', []):
                self.assertTrue(part['bones'] and part['rows'], sid)
                if 'from' in part:
                    self.assertIn(part['match'], ('nearest', 'steps', 'rank', 'scale'), sid)
                    self.assertTrue(part['from']['entries'], sid)
                else:
                    # a part with only faces listed keeps its colours in a row of its own, away from the palette edits
                    self.assertTrue(len(part.get('ramp', [])) == 3 or part.get('set') or part.get('prims'), sid)
            for part in row.get('reshape', []):
                self.assertTrue(int(part['bone']) > 0 and not ('rows' in part and 'outside' in part), sid)
            for entry in row.get('pose', []) + row.get('floor', []):
                self.assertTrue(entry['slots'], sid)
            for entry in row.get('floor', []):
                self.assertIn(entry.get('at', 'deepest'), ('start', 'deepest', 'highest'), sid)
            for part in row.get('palette', []):
                if 'copy' in part:
                    (x0, y0, x1, y1), (x, y) = part['copy'], part['to']
                    self.assertTrue(0 <= x0 < x1 and 0 <= y0 < y1 and 0 <= x <= 256 - (x1 - x0) and 0 <= y, sid)
                    continue
                if 'finish' in part:
                    self.assertTrue(os.path.isfile(os.path.join(species_size.ROOT, *part['finish'].split('.')) + '.py'), sid)
                    continue
                self.assertTrue(part.get('set') or 'scale' in part or 'add' in part, sid)
                self.assertTrue(all(0 <= int(i) < 16 for i in list(part.get('entries', [])) + list(part.get('set', {}))), sid)

    def test_palette_recolours_matching_entries_only(self):
        tim = species_size.mmd.Tim4.__new__(species_size.mmd.Tim4)
        c15 = species_size.mmd.rgba_to_c15
        grey, white, red = c15(0x40, 0x40, 0x40), c15(0xf8, 0xf8, 0xf8), c15(0xc0, 0x20, 0x20)
        tim.ch, tim.pal = 2, [[0, grey, white, red] + [0] * 12, [grey] * 16]
        tim.to_bytes = lambda: [list(r) for r in tim.pal]
        with mock.patch.object(species_size.mmd, 'Tim4', return_value=tim):
            pal, changed = species_size.palette(b'', [{'rows': [0], 'when': {'spread_max': 8, 'value_max': 0x84}, 'scale': [0.5, 0.5, 0.5]},
                                                     {'rows': [1], 'entries': [3], 'set': {'3': [0, 0, 0xff]}}])
        self.assertEqual(changed, 2)
        self.assertEqual(pal[0][:4], [0, c15(0x20, 0x20, 0x20), white, red])
        self.assertEqual(species_size.mmd.c15_to_rgba(pal[1][3])[:3], species_size.mmd.c15_to_rgba(c15(0, 0, 0xff))[:3])
        self.assertEqual(pal[1][2], grey)

    def test_move_shifts_single_vertices_of_one_bone(self):
        tmd = SimpleNamespace(objects=[SimpleNamespace(vert_start=0, nvert=1), SimpleNamespace(vert_start=1, nvert=3)],
                              verts=[(9, 9, 9, 0), (0, 0, 0, 0), (10, -20, 5, 0), (1, 2, 3, 0)])
        model = SimpleNamespace(tmd=tmd, build=lambda: 'built')
        skeleton = [(-1, -1), (0, 0), (1, 1)]
        with mock.patch.object(species_size.mmd.MMD, 'parse', return_value=model):
            self.assertEqual(species_size.move(b'', skeleton, [{'bone': 2, 'nverts': 3, 'by': {'1': [-3, 4, 0]}}]), 'built')
            self.assertEqual(tmd.verts, [(9, 9, 9, 0), (0, 0, 0, 0), (7, -16, 5, 0), (1, 2, 3, 0)])
            with self.assertRaises(ValueError):
                species_size.move(b'', skeleton, [{'bone': 2, 'nverts': 4, 'by': {'1': [1, 0, 0]}}])

    def test_ground_can_stand_on_some_bones_only(self):
        def points(model, skeleton):
            return [(0, 10 * (b + 1), 0) for b, (o, _) in enumerate(skeleton) if o >= 0]
        skeleton = [(-1, -1), (0, 0), (1, 1), (2, 1)]
        with mock.patch.object(species_size.sizes_tools, 'posed_points', side_effect=points):
            self.assertEqual(species_size._ground(None, skeleton), 40)
            self.assertEqual(species_size._ground(None, skeleton, {2}), 30)

    def test_paint_sets_colours_on_listed_faces_and_renumbers_texels(self):
        import mmd
        red, grey = mmd.rgba_to_c15(200, 0, 0), mmd.rgba_to_c15(100, 100, 100)
        rows = [[red] * 16, [grey] * 16, [0] * 16]
        tim = struct.pack('<II', 0x10, 8) + struct.pack('<IHHHH', 12 + 32 * 3, 0, 0, 16, 3)
        tim += b''.join(struct.pack('<16H', *r) for r in rows)
        tim += struct.pack('<IHHHH', 12 + 2 * 2 * 2, 0, 0, 2, 2) + bytes([0x10, 0x32, 0x10, 0x32] * 2)
        cba = lambda r: (488 + r) << 6
        prims = [SimpleNamespace(decode=lambda c=cba(0): {'cba': c}) for _ in range(3)]
        ob = SimpleNamespace(prims=prims)
        model = SimpleNamespace(tmd=SimpleNamespace(objects=[ob]), build=lambda: 'built')
        part = {'bones': [1], 'prims': [1], 'rows': [0], 'set': {'2': [255, 255, 255]},
                'texels': {'box': [1, 0, 3, 1], 'map': {'1': 2, '2': 5}}}
        with mock.patch.object(species_size.mmd.MMD, 'parse', return_value=model), \
                mock.patch.object(species_size.mmd.Prim, 'encode', side_effect=lambda d: d):
            data, texture, proof = species_size.paint(b'', tim, [(-1, -1), (0, 0)], [part])
        self.assertEqual(proof, {'rows': [[0, 2]]})
        out = mmd.Tim4(texture)
        self.assertEqual(out.pal[2], [red, red, mmd.rgba_to_c15(255, 255, 255)] + [red] * 13)
        self.assertEqual(list(out.idx[:8]), [0, 2, 5, 3, 0, 1, 2, 3])
        self.assertEqual(ob.prims[1], {'cba': cba(2)})
        self.assertIs(ob.prims[0], prims[0])

        # `to`: the faces join a row that is already there; no row is made or changed
        ob.prims[:] = [SimpleNamespace(decode=lambda: {'cba': cba(0)}) for _ in range(3)]
        with mock.patch.object(species_size.mmd.MMD, 'parse', return_value=model), \
                mock.patch.object(species_size.mmd.Prim, 'encode', side_effect=lambda d: d):
            _, texture, proof = species_size.paint(b'', tim, [(-1, -1), (0, 0)],
                                                   [{'bones': [1], 'prims': [2], 'rows': [0], 'to': 1}])
        self.assertEqual(proof, {'rows': []})
        self.assertEqual(texture, tim)
        self.assertEqual(ob.prims[2], {'cba': cba(1)})

    def test_native_partner_sizes_name_generated_models(self):
        from tools.derive.steps import models
        files = {f for f, _ in models.MODELS}
        for f, (sid, k) in models.SIZES.items():
            self.assertIn(f, files)
            self.assertTrue(0.5 < k < 1.0, f)

    def test_saberleomon_field_clips_close_their_loops(self):
        """A resized clip must not creep: SaberLeomon's chest and head offsets drifted 1-3 units a pass (issue 701).
        Its model is now Garurumon's rig with its head (saberleomon_graft.py); the size step must keep those loops."""
        import glob
        import os
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
        import mmd
        import motionloops
        files = sorted(glob.glob('build/*/imported-species-models/258-size.MMD'), key=os.path.getmtime)
        if not files:
            self.skipTest('needs a finished build')
        skeleton = mmd.exe().skeleton[258]
        model = mmd.MMD.load(files[-1], 258)
        for slot in range(5):
            self.assertEqual(motionloops.audit_animation(model, skeleton, slot)['status'], 'stable', slot)

    def test_infermon_idles_close_their_loops(self):
        """Infermon's field idle and battle idle must not creep: its body sank 3 and 1 units a pass, so after a while
        of standing it was half under the floor and looked shrunk, until a new clip reset it."""
        import glob
        import os
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
        import mmd
        import motionloops
        files = sorted(glob.glob('build/*/imported-species-models/246-mesh-stability.MMD'), key=os.path.getmtime)
        if not files:
            self.skipTest('needs a finished build')
        skeleton = mmd.exe().skeleton[246]
        model = mmd.MMD.load(files[-1], 246)
        for slot in (0, 0x21):
            self.assertEqual(motionloops.audit_animation(model, skeleton, slot)['status'], 'stable', slot)


if __name__ == '__main__':
    unittest.main()
