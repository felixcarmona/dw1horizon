"""The checksums of another Digimon World 2 release are found under the same names on Windows as elsewhere."""
import hashlib
import json
import ntpath
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dw2release  # noqa: E402
from derive import __main__ as derive  # noqa: E402


class Windows:
    """The os module as dw2release sees it on Windows: relative paths come back with backslashes."""
    sep = '\\'

    class path:
        def __getattr__(self, name): return getattr(os.path, name)

        @staticmethod
        def relpath(p, start): return ntpath.relpath(p.replace('/', '\\'), start.replace('/', '\\'))
    path = path()


class ReleaseCheck(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.disc = td.name
        self.folder = Path(td.name) / dw2release.MODELS / 'MODEL100'; self.folder.mkdir(parents=True)
        want = {}
        for letter in 'AM':
            data = letter.encode() * 8
            (self.folder / f'{letter}145NTVA.BIN').write_bytes(data)
            want[f'MODEL100/{letter}145NTVA.BIN'] = hashlib.sha1(data).hexdigest()
        loaded = patch.dict(dw2release._loaded, jp={'recipes': {'M145NTVA': want}}); loaded.start()
        self.addCleanup(loaded.stop)

    def test_the_same_files_pass_on_windows(self):
        dw2release.check_model('jp', self.disc, 'M145NTVA')
        with patch.object(dw2release, 'os', Windows()):
            self.assertIn('\\', dw2release.os.path.relpath('/a/b/c', '/a'))
            dw2release.check_model('jp', self.disc, 'M145NTVA')

    def test_a_different_file_still_stops(self):
        (self.folder / 'A145NTVA.BIN').write_bytes(b'other')
        for module in (os, Windows()):
            with patch.object(dw2release, 'os', module), self.assertRaises(SystemExit) as stop:
                dw2release.check_model('jp', self.disc, 'M145NTVA')
            self.assertTrue(str(stop.exception).endswith(': MODEL100/A145NTVA.BIN'), stop.exception)

    def test_the_committed_names_have_slashes(self):
        recipes = json.loads(Path(dw2release.patch_path('jp')).read_text())['recipes']
        self.assertTrue(all('/' in name for files in recipes.values() for name in files))


class DeriveSaysWhy(unittest.TestCase):
    def stop(self, code):
        with patch.object(derive, 'main', side_effect=SystemExit(code)), self.assertRaises(SystemExit) as stop:
            derive.run()
        return stop.exception.code

    def test_a_tools_reason_is_marked_as_derives(self):
        self.assertEqual(self.stop('dw2release: differs'), 'derive: dw2release: differs')
        self.assertEqual(self.stop('derive: step x failed'), 'derive: step x failed')
        self.assertEqual(self.stop(3), 3)


if __name__ == '__main__':
    unittest.main()
