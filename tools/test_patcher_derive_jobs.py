"""The player's derive runs as many workers as the free memory allows, and a derive that dies silently says so."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / 'patcher'))
import dwpatch as dw


class DeriveJobs(unittest.TestCase):
    def setUp(self):
        for name in ('DERIVE_MEM_MIB',):
            patcher = patch.dict(dw.os.environ)
            patcher.start()
            self.addCleanup(patcher.stop)
            dw.os.environ.pop(name, None)

    def test_cpu_count_when_memory_is_plenty_or_unknown(self):
        with patch.object(dw.os, 'cpu_count', return_value=16):
            with patch.object(dw, 'available_memory_mib', return_value=64 * 1024):
                self.assertEqual(dw.derive_jobs(), 16)
            with patch.object(dw, 'available_memory_mib', return_value=None):
                self.assertEqual(dw.derive_jobs(), 16)
                self.assertIsNone(dw.derive_mem_mib())

    def test_light_workers_run_to_the_cpu_count_on_a_modest_computer(self):
        with patch.object(dw.os, 'cpu_count', return_value=8):
            with patch.object(dw, 'available_memory_mib', return_value=6 * 1024):
                self.assertEqual(dw.derive_jobs(), 8)
        with patch.object(dw.os, 'cpu_count', return_value=4):
            with patch.object(dw, 'available_memory_mib', return_value=4 * 1024):
                self.assertEqual(dw.derive_jobs(), 4)

    def test_fewer_workers_on_a_small_computer(self):
        w = dw.DERIVE_WORKER_MIB
        with patch.object(dw.os, 'cpu_count', return_value=64):
            with patch.object(dw, 'available_memory_mib', return_value=3 * 1024):
                self.assertEqual(dw.derive_jobs(), (int(3 * 1024 * dw.DERIVE_MEM_SHARE) - dw.DERIVE_BASE_MIB) // w)
            with patch.object(dw, 'available_memory_mib', return_value=2 * 1024):
                self.assertEqual(dw.derive_jobs(), (int(2 * 1024 * dw.DERIVE_MEM_SHARE) - dw.DERIVE_BASE_MIB) // w)
            with patch.object(dw, 'available_memory_mib', return_value=200):
                self.assertEqual(dw.derive_jobs(), 1)
            with patch.object(dw, 'available_memory_mib', return_value=64 * 1024):
                self.assertEqual(dw.derive_jobs(4), 4)
        with patch.object(dw.os, 'cpu_count', return_value=16):
            with patch.object(dw, 'available_memory_mib', return_value=1024):    # (the flat 768 MiB gave 1 job here)
                self.assertGreaterEqual(dw.derive_jobs(), 2)

    def test_the_override(self):
        with patch.object(dw.os, 'cpu_count', return_value=16), patch.object(dw, 'available_memory_mib', return_value=1024):
            dw.os.environ['DERIVE_MEM_MIB'] = '8192'
            self.assertEqual(dw.derive_mem_mib(), 8192)
            self.assertEqual(dw.derive_jobs(), 16)
            dw.os.environ['DERIVE_MEM_MIB'] = str(4 * dw.DERIVE_WORKER_MIB)
            self.assertEqual(dw.derive_jobs(), 4)
            dw.os.environ['DERIVE_MEM_MIB'] = 'off'
            self.assertIsNone(dw.derive_mem_mib())
            self.assertEqual(dw.derive_jobs(), 16)

    def test_numbers_agree_with_derive_memclass(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from tools.derive import memclass
        spawn = dw.DERIVE_SPAWN_FACTOR > 1
        self.assertEqual(dw.DERIVE_WORKER_MIB, memclass.light_mib(spawn))
        self.assertEqual(dw.DERIVE_HEAVY_MIB, memclass.budget(0, spawn))
        self.assertEqual(dw.DERIVE_BASE_MIB, memclass.BASE_MIB)
        self.assertEqual(dw.DERIVE_MEM_SHARE, memclass.MARGIN)
        for free in (1024, 4096, 6144, 16384):
            with patch.object(dw, 'available_memory_mib', return_value=free):
                self.assertEqual(dw.derive_mem_mib(), memclass.budget(free, spawn))


class SilentDeath(unittest.TestCase):
    def run_derive(self, script):
        real_popen = subprocess.Popen
        with tempfile.TemporaryDirectory() as td, patch.object(dw.sys, 'executable', sys.executable), \
                patch.object(dw.subprocess, 'Popen', lambda argv, **kw: real_popen([sys.executable, '-c', script], **kw)):
            recipes = Path(td) / 'tools/derive/recipes'
            recipes.mkdir(parents=True)
            (recipes / 'everything.json').write_text('{"environment": {"NAME": "everything"}}')
            with self.assertRaises(dw.PatchError) as cm:
                dw.derive_run(td, 'everything', str(Path(td) / 'facts.json'), jobs=1)
            return str(cm.exception)

    def test_exit_code_and_hint_when_nothing_explains_it(self):
        message = self.run_derive('print("derive retouch: 82 files, 9 s")\nraise SystemExit(1)')
        self.assertIn('exit code 1', message)
        self.assertIn('out of memory', message)

    def test_no_hint_when_derive_said_why(self):
        message = self.run_derive('print("derive: step story failed: boom")\nraise SystemExit(1)')
        self.assertIn('exit code 1', message)
        self.assertNotIn('out of memory', message)


if __name__ == '__main__':
    unittest.main()
