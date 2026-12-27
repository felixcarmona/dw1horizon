"""The cut's corpus gate: a card for the previous published release must exist, and the gate must fail without it."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
RELEASES = HERE / 'releases.py'


def run_check(corpus, *require):
    cmd = [sys.executable, str(RELEASES), 'check', '--corpus', str(corpus)]
    for v in require:
        cmd += ['--require-release', v]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)


class CorpusGate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.corpus = self.tmp / 'corpus'
        shutil.copytree(HERE / 'corpus', self.corpus)

    def versions(self):
        return {json.loads(p.read_text()).get('release', {}).get('version', '').lstrip('v') for p in self.corpus.glob('*.json')}

    def test_missing_release_fails(self):
        r = run_check(self.corpus, 'v9.9.9')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('no card in the corpus was made on v9.9.9', r.stdout)

    def test_present_release_passes_with_or_without_v(self):
        have = sorted(v for v in self.versions() if v)
        self.assertTrue(have)
        for v in (have[0], 'v' + have[0]):
            r = run_check(self.corpus, v)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_repository_has_a_card_for_the_previous_published_release(self):
        import release
        prev = release.previous_release_tag()
        if prev is None:
            self.skipTest('no release tag in this checkout')
        r = run_check(HERE / 'corpus', prev)
        self.assertEqual(r.returncode, 0, r.stdout[-800:])

    def test_previous_release_tag(self):
        import release
        self.assertEqual(release.previous_release_tag('v0.0.10'), 'v0.0.9')
        self.assertIsNone(release.previous_release_tag('v0.0.1'))


if __name__ == '__main__':
    unittest.main()
