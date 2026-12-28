#!/usr/bin/env python3
"""BETA UPDATES of Horizon Play on desktop (tools/player/horizon_play.c latest_thread, release_pick.c), with no network
and no SDL: the release check's own code is cut out of horizon_play.c, compiled with a few stubs, and run against a fake
`curl` that answers like GitHub (a release list with 140 assets a release, and releases/latest). Linux/macOS only.

    python3 tools/player/test_beta_channel.py

Shows: with the setting off the program asks for releases/latest only and never sees a beta; with it on it takes the
newest published release (not a draft, not a withdrawn one); with no beta newer than its own version it finds nothing
to offer (a promoted beta ends here, no loop); with the list refused it falls back to the stable release; a stable user
with the beta setting off is not offered a beta even when the list holds one.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRE = '''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
typedef int SDL_atomic_t;
static int settings_beta = @BETA@;
#define HORIZON_REPOSITORY "o/r"
#define HORIZON_VERSION "@VERSION@"
#define SDL_AtomicSet(a, v) (*(a) = (v))
static void SDL_Log(const char *f, ...) { (void)f; }
#include "release_pick.h"
'''
MAIN = '\nint main(void) { latest_thread(0); printf("offered=%s\\n", latest_tag); return 0; }\n'


def rel(tag, name, draft=False, pre=False, assets=140):
    return dict(url='x', author=dict(login='a', name='v9.9.9'), tag_name=tag, name=name, draft=draft, prerelease=pre,
                body='} ] [ tag_name', assets=[dict(name=f'update-{i}.zst', tag_name='v9.9.9') for i in range(assets)])


LISTING = [rel('v0.0.19', 'Horizon 0.0.19', draft=True), rel('v0.0.18', 'Horizon 0.0.18 beta (withdrawn)', pre=True),
           rel('v0.0.17', 'Horizon 0.0.17 beta', pre=True), rel('v0.0.16', 'Horizon 0.0.16'), rel('v0.0.15', 'Horizon 0.0.15')]


def main():
    src = (HERE / 'horizon_play.c').read_text()
    body = src[src.index('static char latest_tag[40];'):src.index('static int check_every')].rstrip()
    assert body.endswith('#endif')
    body = body[:-len('#endif')]
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / 'list.json').write_text(json.dumps(LISTING))
        (tmp / 'latest.json').write_text(json.dumps(LISTING[3]))
        (tmp / 'calls').write_text('')
        fake = tmp / 'bin'
        fake.mkdir()
        (fake / 'curl').write_text(f'''#!/bin/sh
for a; do u="$a"; done
echo "$u" >> {tmp}/calls
case "$u" in
  *per_page*) [ -e {tmp}/refuse ] || cat {tmp}/list.json;;
  *releases/latest) cat {tmp}/latest.json;;
esac
''')
        (fake / 'curl').chmod(0o755)

        def run(beta, version, refuse=False):
            c = tmp / f'lt-{beta}-{version}.c'
            c.write_text(PRE.replace('@BETA@', str(beta)).replace('@VERSION@', version) + body + MAIN)
            exe = tmp / (c.stem + '.out')
            subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-I', str(HERE), '-o', str(exe), str(c), str(HERE / 'release_pick.c')], check=True)
            (tmp / 'calls').write_text('')
            if refuse:
                (tmp / 'refuse').write_text('')
            elif (tmp / 'refuse').exists():
                (tmp / 'refuse').unlink()
            out = subprocess.run([str(exe)], capture_output=True, text=True, env=dict(os.environ, PATH=f'{fake}:{os.environ["PATH"]}'),
                                 check=True).stdout
            return out.split('offered=')[1].strip(), (tmp / 'calls').read_text()

        def check(name, ok, detail=''):
            print(('  ok    ' if ok else '  FAIL  ') + name + ('' if ok else f'   -> {detail}'))
            if not ok:
                failures.append(name)
        offered, calls = run(0, '0.0.15')
        check('setting off: the stable release is offered, the list is never asked for', offered == 'v0.0.16' and 'per_page' not in calls, (offered, calls))
        offered, calls = run(1, '0.0.15')
        check('setting on: the beta (not the draft, not the withdrawn one) is offered', offered == 'v0.0.17', offered)
        offered, calls = run(1, '0.0.16')
        check('setting on, on the stable version: the beta is offered', offered == 'v0.0.17', offered)
        offered, calls = run(1, '0.0.17')
        check('setting on, on the beta (or its promotion): nothing newer, nothing offered, no loop', offered == '', offered)
        offered, calls = run(0, '0.0.16')
        check('setting off on the latest stable: a beta in the list is not offered', offered == '', offered)
        offered, calls = run(1, '0.0.15', refuse=True)
        check('setting on, list refused: falls back to the stable release', offered == 'v0.0.16' and 'releases/latest' in calls, (offered, calls))
    print('all passed' if not failures else f'{len(failures)} FAILED')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
