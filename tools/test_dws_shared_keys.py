#!/usr/bin/env python3
"""What the story's passes share in a build (the step's prepare and the first pass write it, the others read it) in a tree
the way the web builder makes it.

The keys of the story's shared lowerings (the base views and the mods, written once by the story step's prepare and
read by every pass) hold what their files say, not when the files were written.

The web builder gives every job its own copy of the files it needs, written when the job starts: the same bytes with
new times. A key that held the times matched nowhere but in the run that wrote it, so each pass lowered the mods again
itself, reading files the native recording of its inputs had never seen it read (a retouched map, a disc .MAP), and the
pass failed in the browser only ("screen 199 has no entry 7").

The web builder also makes each job's recorded folders before its files: a pass can find the shared disassembly's
folder of MAPHEAD.SCN empty, before the pass that writes it has finished. Taken as made, the pass had no maphead.scn.txt."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dws import backend as BE
from dws.py import lower, naming as N


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f: f.write(text)


class SharedKeys(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = self.tmp.name
        self.base = os.path.join(root, 'story', 'base')
        self.files = [os.path.join(self.base, 'zones', 'z', 's', 'script.py'), os.path.join(self.base, 'maphead', 'hooks.py'),
                      os.path.join(self.base, 'names.dws'), os.path.join(root, 'story', 'mods', 'm', 'arcs', 'a.py'),
                      os.path.join(root, 'story', 'mods', 'm', 'maps', 'TWNB01.json')]
        for i, p in enumerate(self.files): _write(p, f'# file {i}\n')
        self.patches = [mock.patch.object(BE, 'ROOT', root), mock.patch.object(lower, 'ROOT', root),
                        mock.patch.object(N, 'BASE', self.base)]
        for p in self.patches: p.start()
        getattr(lower, '_DIGESTS', {}).clear()

    def tearDown(self):
        for p in self.patches: p.stop()
        getattr(lower, '_DIGESTS', {}).clear(); self.tmp.cleanup()

    def keys(self):
        return lower._views_key(self.base), lower._mods_key(['/'.join(('story', 'mods', 'm'))], 'strict', 'SLUS_010.32', 'p')

    def retime(self, by):
        for p in self.files:
            st = os.stat(p); os.utime(p, ns=(st.st_atime_ns + by, st.st_mtime_ns + by))

    def test_new_times_same_bytes_same_keys(self):
        """A copy of the tree written later (each browser job's files) still finds what the prepare wrote."""
        views, mods = self.keys()
        self.retime(-86_400 * 10**9)
        self.assertEqual(self.keys(), (views, mods))
        self.retime(3 * 10**9)
        self.assertEqual(self.keys(), (views, mods))

    def test_new_bytes_new_keys(self):
        """An edited view or mod file is still a different key, even with the same size and time in a new run (one run
        reads a file once for each size and time it sees: _DIGESTS)."""
        views, mods = self.keys()
        for i, p in enumerate(self.files):
            st = os.stat(p)
            _write(p, f'# fiLe {i}\n'); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
            getattr(lower, '_DIGESTS', {}).clear()
            v, m = self.keys()
            self.assertNotEqual(m, mods, p)
            if p.startswith(self.base): self.assertNotEqual(v, views, p)
            else: self.assertEqual(v, views, p)
            views, mods = v, m

    def test_names_unchanged(self):
        """The files the keys name do not depend on the stamps (a recorded build names the same files anywhere)."""
        views, mods = self.keys()
        self.assertEqual(lower._views_file('f', views), lower._views_file('f', dict(views, stamp=[])))
        self.assertEqual(lower._mods_file('f', mods), lower._mods_file('f', dict(mods, stamp=[], mods=[])))


class SharedMapheadDis(unittest.TestCase):
    def test_empty_folder_is_not_made(self):
        with tempfile.TemporaryDirectory() as root:
            scn = os.path.join(root, 'MAPHEAD.SCN')
            with open(scn, 'wb') as f: f.write(b'mh')
            def dis(src, out):
                os.makedirs(out, exist_ok=True); _write(os.path.join(out, 'maphead.scn.txt'), 'sec0:\n')
            with mock.patch.object(BE, 'MAPHEAD_SCN', scn), mock.patch.object(BE, 'dis', side_effect=dis) as made:
                views = os.path.join(root, 'views')
                os.makedirs(BE._maphead_dis_folder(views))            # (a recorded folder, made before its files)
                out = os.path.join(root, 'out')
                with mock.patch.dict(os.environ, DWS_BASE_VIEWS=views): BE.dis_maphead(out)
                self.assertTrue(os.path.isfile(os.path.join(out, 'maphead.scn.txt')))
                self.assertTrue(os.path.isfile(os.path.join(BE._maphead_dis_folder(views), 'maphead.scn.txt')))
                with mock.patch.dict(os.environ, DWS_BASE_VIEWS=views): BE.dis_maphead(os.path.join(root, 'again'))
                self.assertEqual(made.call_count, 1)                   # the second pass takes the shared one


if __name__ == '__main__':
    unittest.main()
