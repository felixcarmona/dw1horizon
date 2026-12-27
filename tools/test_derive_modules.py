#!/usr/bin/env python3
"""runner.forget_modules: a repository module imported during a run is forgotten, and so is the attribute that names it on
its package. `from pkg import mod` takes the package's attribute before it looks in sys.modules, so a package that
outlives a run (tools/dws, which the sound step imports) would hand the next run the module of the run before, with the
settings it left in it (the font of dws.backend: a release build's German pass saw the original executable's)
(selftest: derive-modules)."""
import importlib, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.derive import runner  # noqa: E402


class ForgetModules(unittest.TestCase):
    def test_the_package_attribute_goes_with_the_module(self):
        with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, 'build') if os.path.isdir(os.path.join(ROOT, 'build')) else None) as d:
            pkg = os.path.join(d, 'forgetpkg')
            os.makedirs(pkg)
            open(os.path.join(pkg, '__init__.py'), 'w').close()
            open(os.path.join(pkg, 'state.py'), 'w').write('FONT = {"extra": False}\n')
            sys.path.insert(0, d)
            try:
                importlib.import_module('forgetpkg')
                saved = set(sys.modules)
                old = importlib.import_module('forgetpkg.state')
                old.FONT['extra'] = 'stale'
                # (_repo_module: only modules under ROOT are forgotten)
                runner_root, runner.ROOT = runner.ROOT, d
                try: runner.forget_modules(saved)
                finally: runner.ROOT = runner_root
                self.assertNotIn('forgetpkg.state', sys.modules)
                self.assertFalse(hasattr(sys.modules['forgetpkg'], 'state'))
                from forgetpkg import state          # (what `from .. import backend` does)
                self.assertIsNot(state, old)
                self.assertEqual(state.FONT, {'extra': False})
            finally:
                sys.path.remove(d)
                for n in [n for n in sys.modules if n == 'forgetpkg' or n.startswith('forgetpkg.')]:
                    del sys.modules[n]


if __name__ == '__main__':
    unittest.main()
