#!/usr/bin/env python3
"""Recipe voices (tools/voices.py): the arithmetic is exact, and with the disc the build is stable."""
import hashlib, json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sound, voices

HAVE_DISC = os.path.exists(os.path.join(sound.VHBDIR, 'VBALL.VHB'))


class Arithmetic(unittest.TestCase):
    def test_ratio_is_the_exact_floor_of_the_root(self):
        self.assertEqual(voices.ratio_q16(0), 65536)
        self.assertEqual(voices.ratio_q16(192), 131072)
        self.assertEqual(voices.ratio_q16(-192), 32768)
        for n in (-97, 1, 16, 115):
            v = voices.ratio_q16(n)
            self.assertLessEqual(v ** 192, 1 << (16 * 192 + n))
            self.assertGreater((v + 1) ** 192, 1 << (16 * 192 + n))

    def test_triangle_spans_its_range_once_a_period(self):
        t = [voices.triangle(i, 64) for i in range(128)]
        self.assertEqual((min(t), max(t)), (-256, 256))
        self.assertEqual(t[:64], t[64:])

    def test_ops_use_integers_only_and_reach_the_disc_peak(self):
        pcm = [((i * 37) % 2001) - 1000 for i in range(600)]
        out = voices.rework(pcm, [['ring', 20, 30], ['growl', 50, 40], ['bend', 0, 24], ['lowpass', 90], ['fade', 10, 30]])
        self.assertTrue(all(isinstance(v, int) for v in out))
        self.assertEqual(max(abs(v) for v in out), voices.PEAK)
        self.assertLess(len(out), len(pcm))             # a rising bend plays faster
        self.assertEqual(voices.op_bend(pcm, 0, 0), pcm[:-1])

    def test_bad_ops_are_refused(self):
        for ops in ([['shimmer', 1]], [['ring', 20]], [['ring', 20.5, 30]], [['cut', 0, 5]]):
            with self.assertRaises(voices.VoiceError):
                voices.rework(list(range(-50, 50)), ops)


class Recipes(unittest.TestCase):
    def test_ids_follow_the_disc_and_cover_every_cry(self):
        ids = voices.recipe_ids()
        self.assertEqual(sorted(ids), list(range(voices.DISC_CHUNKS, voices.DISC_CHUNKS + len(ids))))
        for keys in ids.values():
            self.assertLessEqual(set(voices.CRY_IDS), keys)

    def test_species_point_only_to_voices_that_exist(self):
        import glob
        ids = voices.recipe_ids()
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for path in glob.glob(os.path.join(root, 'content/species/*.json')):
            v = json.load(open(path))['voice']
            self.assertTrue(v < voices.DISC_CHUNKS or v in ids, f'{os.path.basename(path)}: voice {v}')

    @unittest.skipUnless(HAVE_DISC, 'needs the extracted disc')
    def test_build_fits_tunes_and_repeats(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, 'VBALL.VHB'); f = sound.VhbFile(sound.resolve('VBALL')); f.to_indexed()
            open(out, 'wb').write(f.build())
            rows = voices.build(out, out)
            first = hashlib.sha1(open(out, 'rb').read()).hexdigest()
            self.assertEqual(len(sound.VhbFile(out).chunks), voices.DISC_CHUNKS + len(rows))
            with self.assertRaises(voices.VoiceError):          # a second pass would append them again
                voices.build(out, out)
            open(out, 'wb').write(f.build()); voices.build(out, out)
            self.assertEqual(hashlib.sha1(open(out, 'rb').read()).hexdigest(), first)
        for r, c in rows:
            self.assertLessEqual(len(c.vab.vb()), voices.MAX_BODY, r['name'])
            for t in c.vab.tones[0][:c.vab.progs[0]['tones']]:
                self.assertEqual(t['min'], t['max'])
                self.assertTrue(0 <= t['shift'] <= 120 and t['shift'] % 8 == 0)

    @unittest.skipUnless(HAVE_DISC, 'needs the extracted disc')
    def test_tape_moves_only_the_tuning(self):
        disc = sound.VhbFile(sound.resolve('VBALL'))
        cries = lambda tape: {str(k): [{'from': [3, k], 'tape': tape}] for k in voices.CRY_IDS}
        same = voices.make_voice(disc, dict(name='t', cries=cries(0))).vab
        up = voices.make_voice(disc, dict(name='t', cries=cries(40))).vab
        self.assertEqual(same.vb(), up.vb())                    # the disc's bytes, untouched
        src = disc.chunks[3].vab.tones[0][0]
        self.assertEqual(sound.tone_pitch(same.tones[0][0]), sound.tone_pitch(src))
        self.assertEqual(sound.tone_pitch(up.tones[0][0]), sound.tone_pitch(src) - 2.5)


if __name__ == '__main__':
    unittest.main()
