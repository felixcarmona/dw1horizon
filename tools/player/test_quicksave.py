#!/usr/bin/env python3
"""Test of Horizon Play's quick save files (tools/player/quicksave.c), no disc needed.

    python3 tools/player/test_quicksave.py PATH/TO/horizon-play

Runs `horizon-play --quicksave-selftest DIR`: write, read back (header, thumbnail, snapshot), another disc / core /
picture setup not being the same build, overwrite, delete, slots independent of each other, and damaged files (cut,
flipped bytes, foreign, empty) read as damaged slots instead of crashing. Then checks that the slot files are where
the program keeps them (DIR/quicksaves) and that no half-written file is left behind.
"""
import os
import subprocess
import sys
import tempfile


def main():
    exe = sys.argv[1]
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([exe, '--quicksave-selftest', d], capture_output=True, text=True, timeout=120)
        out = r.stdout
        print(out, end='')
        assert r.returncode == 0, 'self-test failed:\n' + r.stderr
        assert 'quicksave-selftest: all ok' in out
        assert 'FAIL' not in out
        left = os.listdir(os.path.join(d, 'quicksaves')) if os.path.isdir(os.path.join(d, 'quicksaves')) else []
        assert not any(f.endswith('.new') for f in left), left
    print('test_quicksave: ok')


if __name__ == '__main__':
    main()
