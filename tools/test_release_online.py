"""Release online step: order of the server update, the maintenance file, and the restore after a failure."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
from pathlib import Path
import tempfile
import unittest

from tools import release_online as ro

UNIT = '[Service]\nExecStart=/x/online-server -addr a \\\n  -min-version 0.0.12 -allow-dev -referee-dir r \\\n  -maintenance-file m\n'


class Fixture:
    def __init__(self, td, fail_on=None):
        td = Path(td)
        home = td / 'online'
        (home / 'referee').mkdir(parents=True)
        (home / 'referee/id').write_text('new')
        (home / 'referee.previous').mkdir()
        (home / 'referee.previous/id').write_text('old')
        (home / 'min-version').write_text('0.0.12\n')
        (td / 'unit').write_text(UNIT)
        self.cfg = ro.settings({'ONLINE_HOME': str(home), 'ONLINE_UNIT': str(td / 'unit'),
                                'ONLINE_MAINTENANCE': str(td / 'state/maintenance')})
        self.calls, self.fail_on, self.log, self.seen = [], fail_on, [], []

    def run(self, argv):
        argv = [str(x) for x in argv]
        self.calls.append(argv)
        self.seen.append(self.cfg['maintenance'].exists())
        if self.fail_on and self.fail_on in ' '.join(argv):
            raise RuntimeError('exit 1: ' + ' '.join(argv))


class Tests(unittest.TestCase):
    def test_order_unit_min_version_and_maintenance(self):
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td)
            ro.install('0.0.13', 'PKG', ['check', '--version', '0.0.13'], f.run, f.cfg, f.log.append)
            names = [' '.join(c[:4]) for c in f.calls]
            self.assertIn('-install PKG -referee-dir', ' '.join(f.calls[0]))
            self.assertEqual(f.calls[1], ['systemctl', '--user', 'daemon-reload'])
            self.assertEqual(f.calls[2], ['systemctl', '--user', 'restart', 'online-battles'])
            self.assertEqual(f.calls[3], ['check', '--version', '0.0.13'])
            self.assertEqual(len(f.calls), 4, names)
            self.assertTrue(all(f.seen))  # maintenance file held during every command
            self.assertFalse(f.cfg['maintenance'].exists())
            self.assertNotIn('-allow-dev', f.cfg['unit'].read_text())
            self.assertIn('-min-version 0.0.12 -referee-dir r \\\n', f.cfg['unit'].read_text())
            self.assertEqual(f.cfg['min_version'].read_text(), '0.0.13\n')
            self.assertEqual((f.cfg['referee'] / 'id').read_text(), 'new')
            ro.install('0.0.13', 'PKG', ['check'], f.run, f.cfg, f.log.append)  # idempotent unit edit
            self.assertEqual(f.cfg['unit'].read_text().count('-allow-dev'), 0)

    def test_failed_check_restores_package_unit_and_version(self):
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, fail_on='check')
            with self.assertRaisesRegex(RuntimeError, 'online server update failed'):
                ro.install('0.0.13', 'PKG', ['check'], f.run, f.cfg, f.log.append)
            self.assertEqual((f.cfg['referee'] / 'id').read_text(), 'old')
            self.assertEqual(f.cfg['unit'].read_text(), UNIT)
            self.assertEqual(f.cfg['min_version'].read_text(), '0.0.12\n')
            self.assertEqual(f.calls[-1], ['systemctl', '--user', 'restart', 'online-battles'])  # old package loaded again
            self.assertFalse(f.cfg['maintenance'].exists())
            self.assertIn('NOT served', '\n'.join(f.log))

    def test_failed_install_keeps_the_running_package(self):
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, fail_on='-install')
            with self.assertRaises(RuntimeError):
                ro.install('0.0.13', 'PKG', ['check'], f.run, f.cfg, f.log.append)
            self.assertEqual((f.cfg['referee'] / 'id').read_text(), 'new')  # nothing swapped, nothing to restore
            self.assertEqual(f.cfg['unit'].read_text(), UNIT)
            self.assertNotIn(['systemctl', '--user', 'restart', 'online-battles'], f.calls)
            self.assertFalse(f.cfg['maintenance'].exists())

    def test_locality(self):
        class Ok:
            def __enter__(s): return s
            def __exit__(s, *a): return False
        self.assertTrue(ro.server_is_local('http://127.0.0.1:8300/status', lambda u, timeout: Ok()))
        self.assertFalse(ro.server_is_local('http://online.example.com/status', lambda u, timeout: Ok()))
        def down(u, timeout): raise OSError
        self.assertFalse(ro.server_is_local('http://127.0.0.1:8300/status', down))

    def test_kits_argv_uses_the_build_disc_and_exe(self):
        with tempfile.TemporaryDirectory() as td:
            arenas = Path(td) / 'a.txt'
            arenas.write_text('0:3  # note\n\n11:3\n')
            argv = ro.kits_argv('py', Path('/b/release-x'), Path('/w'), Path('/p'), Path('/r'), 1, arenas)
            self.assertEqual(argv[2], '/b/release-x.cue')
            self.assertEqual(str(argv[4]), '/b/release-x/exe/SLUS_010.32')
            self.assertEqual(argv[-2:], ['0:3', '11:3'])
            self.assertEqual(argv[argv.index('--jobs') + 1], '2')


if __name__ == '__main__':
    unittest.main()
