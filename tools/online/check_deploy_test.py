#!/usr/bin/env python3
"""check_deploy regressions: the cksum, the tree stamp, the comparison and the exit codes. Synthetic data only."""
import contextlib
import http.server
import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_deploy as cd


def tree(root, files):
    for name, data in files.items():
        p = Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return root


class Stamp(unittest.TestCase):
    def test_cksum_matches_posix(self):
        for data in (b'', b'a', b'hello world\n', bytes(range(256)) * 300):
            want = int(subprocess.run(['cksum'], input=data, capture_output=True).stdout.split()[0])
            self.assertEqual(cd.cksum(data), want)

    def test_tree_stamp_is_the_makefiles(self):
        with tempfile.TemporaryDirectory() as d:
            tree(d, {'src/b.c': b'int b;\n', 'src/a/z.h': b'#define Z\n', 'include/i.h': b'x\n',
                     'src/notes.txt': b'ignored', 'asm/a.c': b'outside src and include'})
            out = subprocess.run("find src include -name '*.[ch]' | LC_ALL=C sort | xargs cat | cksum", shell=True,
                                 cwd=d, capture_output=True, text=True).stdout.split()[0]
            self.assertEqual(cd.tree_stamp(d), int(out))
            before = cd.tree_stamp(d)
            Path(d, 'src/notes.txt').write_bytes(b'still ignored')
            self.assertEqual(cd.tree_stamp(d), before)
            Path(d, 'src/b.c').write_bytes(b'int c;\n')
            self.assertNotEqual(cd.tree_stamp(d), before)


class Compare(unittest.TestCase):
    def test_match(self):
        self.assertEqual(cd.check(5, 5, {'stamp': 5, 'min_version': '0.0.13'}, '0.0.13'), [])

    def test_manifest_and_server_stamp_differ(self):
        bad = cd.check(5, 4, {'stamp': 4, 'min_version': '0.0.13'})
        self.assertEqual(len(bad), 2)
        self.assertIn('battle code changed', bad[0] if 'battle code changed' in bad[0] else bad[1])

    def test_old_minimum_version(self):
        bad = cd.check(5, 5, {'stamp': 5, 'min_version': '0.0.12'}, '0.0.13')
        self.assertEqual(len(bad), 1)
        self.assertIn('min-version', bad[0])
        self.assertEqual(cd.check(5, 5, {'stamp': 5, 'min_version': '0.0.12'}, '0.0.9'), [])
        self.assertEqual(len(cd.check(5, 5, {'stamp': 5, 'min_version': ''}, '0.0.13')), 1)


class Main(unittest.TestCase):
    def run_main(self, argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            return cd.main(argv), err.getvalue()

    def test_exit_codes_with_manifest_and_live_server(self):
        with tempfile.TemporaryDirectory() as d:
            src = tree(Path(d) / 'tree', {'src/a.c': b'int a;\n'})
            stamp = cd.tree_stamp(src)
            man = Path(d) / 'manifest.json'
            man.write_text(json.dumps({'stamp': stamp}))
            self.assertEqual(self.run_main(['--tree', str(src), '--manifest', str(man)])[0], 0)
            man.write_text(json.dumps({'stamp': stamp + 1}))
            code, err = self.run_main(['--tree', str(src), '--manifest', str(man)])
            self.assertEqual(code, 1)
            self.assertIn('battle code changed', err)
            self.assertEqual(self.run_main(['--tree', str(src), '--manifest', str(Path(d) / 'missing.json')])[0], 2)

            state = {'stamp': stamp, 'min_version': '0.0.12'}

            class H(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    body = json.dumps(state).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)

                def log_message(self, *a):
                    pass
            srv = http.server.HTTPServer(('127.0.0.1', 0), H)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            url = f'http://127.0.0.1:{srv.server_port}/status'
            try:
                man.write_text(json.dumps({'stamp': stamp}))
                args = ['--tree', str(src), '--manifest', str(man), '--url', url]
                self.assertEqual(self.run_main(args + ['--version', '0.0.12'])[0], 0)
                code, err = self.run_main(args + ['--version', '0.0.13'])
                self.assertEqual((code, 'min-version' in err), (1, True))
                state['stamp'] = stamp + 1  # installed but not restarted
                self.assertEqual(self.run_main(args)[0], 1)
            finally:
                srv.shutdown()
            self.assertEqual(self.run_main(args)[0], 2)  # server down: could not check


if __name__ == '__main__':
    unittest.main()
