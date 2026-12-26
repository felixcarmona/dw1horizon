"""gallery.py runs on the worked example and writes its outputs (needs the extracted disc, numpy and cv2)."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / 'tools/maps/examples/new-screen'
try:
    import cv2, numpy  # noqa: F401
    HAVE = (ROOT / 'extracted/MAP/MAP1').is_dir()
except Exception:
    HAVE = False


def run(*args):
    return subprocess.run([sys.executable, str(ROOT / 'tools/maps/gallery.py'), '--dir', str(EX), *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True)


class GalleryExample(unittest.TestCase):
    def test_example_is_outside_the_build(self):
        self.assertTrue((EX / 'cart-hall.json').is_file())
        self.assertFalse(list((ROOT / 'story/mods/what-the-island-forgot/screens').glob('309-*')))
        self.assertFalse(list((ROOT / 'story/mods/what-the-island-forgot/screens').glob('340-*')))

    @unittest.skipUnless(HAVE, 'needs numpy, cv2 and the extracted disc')
    def test_guide_layout_screen(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for cmd in (('guide', 'cart-hall', t / 'guide.png'), ('layout', 'cart-hall', t / 'zones'), ('screen', 'cart-hall')):
                r = run('--out', t, *cmd)
                self.assertEqual(r.returncode, 0, r.stderr[-600:])
            self.assertTrue((t / 'guide.png').stat().st_size > 1000)
            self.assertTrue((t / 'zones/MINE07-zones.png').stat().st_size > 1000)
            data = json.loads((t / 'cart-hall-data.json').read_text())
            self.assertEqual(len(data['collision']), 10000)
            self.assertIn(0, data['collision'])
            self.assertEqual(json.loads((t / '340-cart-hall.json').read_text())['file'], 'MINE07')


if __name__ == '__main__':
    unittest.main()
