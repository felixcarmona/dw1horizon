"""Nyokimon's (473) four calm field clips: native speeds in order, a planted body, the mesh never under the floor."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import animsheet  # noqa: E402
import animstudio  # noqa: E402
import mmd  # noqa: E402
import motionstorage  # noqa: E402
import numpy as np  # noqa: E402
from tools.models import babies  # noqa: E402
from tools.models.field_animations.nyokimon_calm import GAITS  # noqa: E402


@unittest.skipUnless((ROOT / 'extracted/CHDAT/MMD0/BOTA.MMD').exists(), 'needs the player extraction')
class NyokimonClips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model, tim = babies.build_species(473, ROOT / 'extracted')
        cls.model = model
        cls.tim = tim
        cls.tmp = tempfile.TemporaryDirectory()
        (Path(cls.tmp.name) / '473.MMD').write_bytes(model)
        (Path(cls.tmp.name) / '473.TIM').write_bytes(tim)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def clip(self, slot):
        return animstudio.Model(f'{self.tmp.name}/473.MMD:473:{self.tmp.name}/473.TIM', slot)

    def test_speeds_are_native_and_ordered(self):
        speed = {s: abs(animstudio.metrics(self.clip(s))[0]) for s in (2, 3, 4)}
        self.assertTrue(15 <= speed[2] <= 31 and 10 <= speed[3] <= 20 and 35 <= speed[4] <= 52, speed)
        self.assertLess(speed[3], speed[2])
        self.assertLess(speed[2], speed[4])

    def test_the_body_is_planted_while_it_is_down(self):
        # the studio's slip metric follows a fixed bone on this rig, so measure the lowest points of the mesh themselves
        for slot in (2, 3, 4):
            m = self.clip(slot)
            floor = float(m.verts[:, 1].max())
            rows = []
            for t in range(len(m.frames)):
                pose, root = m.pose(t)
                pts = np.array([v for tri in animstudio.animsheet.world_tris(m.m, pose, m.skel) for v in tri[0]])
                y = pts[:, 1].max()
                rows.append((floor - (y + root[1]), pts + np.array(root)))
            speed = abs((m.pose(len(m.frames) - 1)[1][2] - m.pose(0)[1][2]) / (len(m.frames) - 1))
            slip = []
            gait = GAITS[slot]
            for t in range(len(rows) - 1):
                # The first/last airborne ticks can be within half a unit of
                # the floor after quantization; they are not planted contact.
                if any(k % gait['period'] >= gait['contact'] for k in (t, t + 1)):
                    continue
                if abs(rows[t][0]) >= .6 or abs(rows[t + 1][0]) >= .6:
                    continue
                a, b = rows[t][1], rows[t + 1][1]
                # Track the same material points across both frames. Taking
                # two different sets near the floor creates false centroid jumps.
                contact = (a[:, 1] > a[:, 1].max() - 3) & (b[:, 1] > b[:, 1].max() - 3)
                if contact.any():
                    slip.append(abs((b - a)[contact, 2].mean()) / speed * 100)
            self.assertTrue(slip, slot)
            self.assertLess(sum(slip) / len(slip), 12, slot)
            self.assertLess(max(slip), 25, slot)

    def test_it_blinks_with_half_lids(self):
        record = babies.records()[473]
        parsed = mmd.MMD.parse(self.model, record['bones'])
        want = {0: 2, 2: 1}                                        # blinks in the idle and walk clips (the tired clip keeps Botamon's static face)
        for slot, blinks in want.items():
            events = animsheet.slot_frames(parsed, record['bones'], slot)[2]
            eyes = [(e[0], e[2]['src']) for e in events if e[1] == 'tex' and e[2]['dst'] == (2, 8)]
            for i, (tick, src) in enumerate(eyes):
                if src == (24, 0):                                                  # the closed eye: lid before, lid after
                    self.assertEqual(eyes[i - 1][1], (30, 0), slot)
                    self.assertEqual(eyes[i + 1][1], (30, 0), slot)
                    self.assertGreaterEqual(eyes[i + 1][0] - tick, 2, slot)         # closed for two ticks or more
            self.assertEqual(sum(1 for _, src in eyes if src == (24, 0)), blinks, slot)

    def test_the_tired_walk_has_botamons_face_events_exactly(self):
        botamon = mmd.MMD.parse((ROOT / 'extracted/CHDAT/MMD0/BOTA.MMD').read_bytes(), 3)
        mine = mmd.MMD.parse(self.model, babies.records()[473]['bones'])

        def face(m, nb):
            p = mmd.AnimPlayer(m.anims.anims[m.anims.table[3]], nb, 3)
            while p.tick(stop_at_infinite_loop=True):
                pass
            return [(s, c['src'], c['dst'], c['size'][0]) for s, k, c in p.events if k == 'tex']   # (the mouth window is taller: nyokimon_mouth)
        self.assertEqual(face(mine, babies.records()[473]['bones']), face(botamon, 3))

    def test_the_mouth_windows_hold_tsunomons_mouth_shaded_in_fur(self):
        from tools.models.babies import nyokimon_mouth as mouth
        tim = mmd.Tim4(self.tim)
        face = mmd.Tim4(mmd.load_tim(str(ROOT / 'extracted/CHDAT/ALLTIM.TIM'), mouth.DONOR).to_bytes())
        ramp = mouth.FUR + mouth.DARKER
        windows = [(48 + 24 * i, 16, frame) for i, frame in enumerate((96, 48, 72, 72))] + [(0, 24, 96)]
        def want(theirs):
            colour = face.pal[mouth.SKIN_ROW][theirs]
            if theirs not in mouth.PINK:
                return colour
            r, g, b = (c >> 3 for c in mouth.PINK[theirs])
            return colour & 0x8000 | r | g << 5 | b << 10

        for x, y, frame in windows:                       # closed, half, wide, wide, and the resting window
            patch = mouth.mouth_patch(face, frame, mouth.TALL[(x - 48) // 24] if x else 0,
                                      mouth.RED[(x - 48) // 24] if x else 0)
            self.assertGreater(len(patch), 150, frame)
            for (u, v), theirs in patch.items():
                if x > 48 and u < mouth.STEM[0] and v < mouth.STEM[1]:     # open: no upright stroke over the lip
                    self.assertNotEqual(tim.pal[mouth.FUR_ROW][tim.idx[(y + v) * tim.w + x + u]], want(15), (x, u, v))
                    continue
                if x == 120 and 0 <= v - mouth.ROUND_AT <= len(mouth.ROUND):
                    half = (*mouth.ROUND, mouth.ROUND[-1] - 1)[v - mouth.ROUND_AT]
                    if u < half + 2:                      # the red redrawn rounder, checked below
                        continue
                ours = tim.idx[(y + v) * tim.w + x + u]
                if theirs in mouth.COLOURS:               # the lines: Tsunomon's colour; the red: its pinks
                    self.assertEqual(tim.pal[mouth.FUR_ROW][ours], want(theirs), (x, u, v))
                else:                                     # shaded skin: the fur's own tones, never Tsunomon's
                    self.assertIn(ours, ramp, (x, u, v))
        red = [want(i) for i in (7, 8, 9, 10)]
        for v, half in enumerate(mouth.ROUND, mouth.ROUND_AT):              # the wide open red: a rounder outline
            row = [tim.pal[mouth.FUR_ROW][tim.idx[(16 + v) * tim.w + 120 + u]] for u in range(half + 1)]
            self.assertTrue(all(c in red for c in row[:half]) and row[half] not in red, v)
        # the programs copy all 26 rows of a frame onto the resting window
        sizes = set()
        model = mmd.MMD.parse(self.model, 6)
        for slot, offset in enumerate(model.anims.table):
            if offset is not None:
                for _, kind, event in animsheet.slot_frames(model, 6, slot)[2]:
                    if kind == 'tex' and tuple(event['dst']) == (0, 24):
                        sizes.add(tuple(event['size']))
        self.assertEqual(sizes, {(6, 26)})

    def test_nothing_is_drawn_over_the_black_point(self):
        # the model's rule (tools/models/babies/authoring/nyokimon.py): the black body ends in a point and no other face
        # covers it. Idle and the other clips that keep the head still, seen from all round; in livelier clips the
        # leaves and a leaning stem do swing in front of it
        def check(mod, fast, tick, pitch):
            glow = (fast.uv[:, 0::2] == 45).all(1) & (fast.uv[:, 1::2] >= 74).all(1) & (fast.uv[:, 1::2] < 98).all(1)
            pose, _ = mod.pose(tick)
            world = fast.world(mmd.bone_matrices(mod.m, pose))
            fur = (fast.bone == 2) & (fast.row == 1)
            point = fur & (fast.V[fast.tri][:, :, 1].max(1) <= -25)          # the top of the body
            n = 8
            w = np.array([((i + 1 / 3) / n, (j + 1 / 3) / n) for i in range(n) for j in range(n - i)])
            w = np.column_stack([1 - w.sum(1), w])                           # sample points inside a triangle
            for yaw in range(0, 360, 45):
                view = np.array([animstudio.cam_xform(yaw, pitch)(v) for v in world])
                tri = view[fast.tri]
                u, v = tri[:, 1, :2] - tri[:, 0, :2], tri[:, 2, :2] - tri[:, 0, :2]
                front = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0] > 0
                seen = (w @ tri[point & front]).reshape(-1, 3)
                self.assertGreater(len(seen), 0, (mod.slot, tick, yaw))
                other = tri[front & ~fur & ~glow]           # the soft glow lies inside the rim, over the upper body by design
                a, e, f = other[:, 0], other[:, 1] - other[:, 0], other[:, 2] - other[:, 0]
                den = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
                a, e, f, den = [q[np.abs(den) > 1e-6] for q in (a, e, f, den)]
                dx, dy = seen[:, None, 0] - a[:, 0], seen[:, None, 1] - a[:, 1]
                s, t = (dx * f[:, 1] - dy * f[:, 0]) / den, (e[:, 0] * dy - e[:, 1] * dx) / den
                over = (s >= 0) & (t >= 0) & (s + t <= 1) & (a[:, 2] + s * e[:, 2] + t * f[:, 2] < seen[:, None, 2] - .5)
                self.assertEqual(int(over.any(1).sum()), 0, f'slot {mod.slot} tick {tick} yaw {yaw} pitch {pitch}')

        for slot in (0, 7, 28, 33):
            mod = self.clip(slot)
            mod.slot = slot
            fast = animstudio.FastMesh(mod)
            top = fast.V[fast.tri[(fast.bone == 2) & (fast.row == 1)]][:, :, 1].min()
            self.assertLessEqual(top, -50, 'the point is gone')
            for tick in range(len(mod.frames)):
                check(mod, fast, tick, 8)
            if slot == 0:
                check(mod, fast, 0, 20)

    def test_the_mesh_never_sinks_under_the_floor(self):
        for slot in (0, 2, 3, 4):
            m = self.clip(slot)
            floor = float(m.verts[:, 1].max())
            for t in range(len(m.frames)):
                pose, _ = m.pose(t)
                pts = np.array([v for tri in animstudio.animsheet.world_tris(m.m, pose, m.skel) for v in tri[0]])
                self.assertGreaterEqual(floor - pts[:, 1].max(), -0.5, (slot, t))

    def test_hops_are_modest_and_squash_is_soft(self):
        for slot in (2, 3, 4):
            frames = self.clip(slot).frames
            self.assertTrue(all(.8 <= f[2][1] / 4096 <= 1.1 for f in frames), slot)

    def test_size_has_native_baby_bulk_below_bukamons_height_class(self):
        model = self.clip(0)
        pose, _ = model.pose(0)
        pts = np.array([v for tri in animsheet.world_tris(model.m, pose, model.skel) for v in tri[0]])
        width, height, _ = np.ptp(pts, axis=0)
        self.assertTrue(163 <= height <= 175, height)         # 0.8 x the approved mock-up, plus the rim under it
        self.assertTrue(200 <= width <= 220, width)          # the two leaves
        # Botamon's rest silhouette is 106 high x 144 wide; Bukamon's idle
        # is 185-194 high. The sprout must not disguise an undersized body.
        self.assertGreater(width, 144)
        for slot in (0, 2, 3, 4):
            clip = self.clip(slot)
            for tick in range(len(clip.frames)):
                pose, _ = clip.pose(tick)
                pts = np.array([v for tri in animsheet.world_tris(clip.m, pose, clip.skel) for v in tri[0]])
                self.assertLess(np.ptp(pts[:, 1]), 245, (slot, tick))       # the leaves lift as they flap, like Tanemon's

    def test_size_and_shadow_fix_do_not_grow_resident_data(self):
        self.assertLessEqual(motionstorage.require(self.model, 6)['resident_bytes'], 52500)   # other babies use 14k to 47k; the soft glow's three shells add 12k
        parsed = mmd.MMD.parse(self.model, 6)
        primitives = [p.decode() for o in parsed.tmd.objects for p in o.prims]
        self.assertEqual(len(primitives), 773)
        self.assertEqual(sum(len(p['verts']) - 2 for p in primitives), 1484)

    def test_every_other_program_keeps_koromons_body(self):
        # tools/models/field_animations/nyokimon_leaves adds the stem and leaf bones: root, lift and body do not change
        record = babies.records()[473]
        parsed = mmd.MMD.parse(self.model, record['bones'])
        donor = mmd.MMD.load(str(ROOT / 'extracted/CHDAT' / record['donor_model']), record['donor'])
        self.assertEqual(len(parsed.anims.table), len(donor.anims.table))
        field_programs = {donor.anims.table[s] for s in range(5)}
        for slot, (a, b) in enumerate(zip(parsed.anims.table, donor.anims.table)):
            self.assertEqual(a is None, b is None)
            if a is None or slot in (0, 2, 3, 4) or b in field_programs:
                continue
            ours, loop, events = animsheet.slot_frames(parsed, record['bones'], slot)
            theirs, their_loop, their_events = animsheet.slot_frames(donor, 3, slot)
            self.assertEqual([pose[:3] for pose in ours], theirs, slot)
            self.assertEqual(loop, their_loop, slot)
            # only the mouth's texture copy grows, to 26 rows
            their_events = [(tick, kind, dict(c, size=(6, 26)) if kind == 'tex' and tuple(c['dst']) == (0, 24) else c)
                            for tick, kind, c in their_events]
            self.assertEqual(sorted(map(str, events)), sorted(map(str, their_events)), slot)

    def test_the_sprout_moves_and_never_dips_under_the_floor(self):
        parsed = mmd.MMD.parse(self.model, 6)
        parsed.type = 473

        def lowest(pose, bone):
            oi = mmd.exe().skeleton[473][bone][0]
            m = np.array(mmd.bone_matrices(parsed, pose)[bone], float)
            v = np.array([p[:3] for p in parsed.tmd.obj_verts(oi)], float)
            return (v @ m[1, :3] + m[1, 3]).max()
        floor = lowest(animsheet.slot_frames(parsed, 6, 0)[0][0], 2)
        for slot, index in enumerate(parsed.anims.table):
            if index is None:
                continue
            frames = animsheet.slot_frames(parsed, 6, slot)[0]
            for t, pose in enumerate(frames):
                sprout = max(lowest(pose, bone) for bone in (3, 4, 5))
                self.assertLessEqual(sprout, max(floor, lowest(pose, 2)) + 4, (slot, t))
        for slot in (0, 2, 3, 4):
            turns = {tuple(tuple(pose[b][3:6]) for b in (3, 4, 5)) for pose in animsheet.slot_frames(parsed, 6, slot)[0]}
            self.assertGreater(len(turns), 8, slot)


if __name__ == '__main__':
    unittest.main()
