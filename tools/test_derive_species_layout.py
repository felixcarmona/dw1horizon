"""The species step's portable_files: the layout of a species file does not depend on the build folder's name."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from derive import runner
from derive.steps import species as step


class Layout(unittest.TestCase):
    def made(self, name):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        out = os.path.join(root, 'build', name)
        folder = os.path.join(out, 'species')
        os.makedirs(folder)
        with step.species_tools() as S:
            for n in ('115-machinedramon.json', '117-jijimon.json'):
                s = S.load_file(os.path.join(runner.ROOT, 'content', 'species', n))
                s['model']['partner_file'] = os.path.join(out, 'models', s['model']['partner_file'].rsplit('/', 1)[1])
                S.write_file(os.path.join(folder, n), s)
            step.portable_files(SimpleNamespace(root=root, out=out), S, folder)
        return {n: Path(folder, n).read_text().replace(f'build/{name}/', 'build/NAME/') for n in os.listdir(folder)}

    def test_same_layout_for_short_and_long_names(self):
        short, long, usual = self.made('a'), self.made('a-build-folder-with-a-very-long-name'), self.made('everything')
        self.assertEqual(short, long)
        self.assertEqual(short, usual)
        self.assertIn('"partner_file": "build/NAME/models/MUGP.MMD"', short['115-machinedramon.json'])
        self.assertIn('"model": {\n    "name": "MUGE"', short['115-machinedramon.json'])    # (laid out as under build/everything)


if __name__ == '__main__':
    unittest.main()
