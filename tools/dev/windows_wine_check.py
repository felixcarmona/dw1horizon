#!/usr/bin/env python3
"""Runs the built Windows app (the windowed Horizon Patcher.exe) under wine, headless, and fails on what broke for players.

    tools/dev/windows_wine_check.py --release v0.0.16                 # the probes, about a minute, no disc
    tools/dev/windows_wine_check.py --app DIR_OR_ZIP --package PKG     # an app from a CI artifact, a package file or folder
    tools/dev/windows_wine_check.py --release v0.0.16 --discs DW1H_DISCS   # also a real patch: the four private discs

Why: 0.0.15's windowed app hung for players (issues 22 and the 0.0.15 reports, PRs 1316 and 1320): its spawned step processes have
no stdout/stderr, died behind the bootloader's "Unhandled exception in script" box and the build waited for ever. The app
had only a self-test in CI (desktop.yml). This runs the windowed exe, not the console one, so those failures exist here too.

Checks (each fails the run):
  spawn   the exe as Python (`-m`), spawning a worker that flushes its streams (what a derive step does first);
  units   with --package: the package's tools/derive runner starts its unit workers spawned, under the exe;
  make    with --discs: `Horizon Patcher.exe --make --only disc` builds the patched disc from the four discs (private data:
          the discs are given by --discs or the environment variable DW1H_DISCS, a list of files separated by the OS path
          separator). The output must exist and look like a disc; DW1H_EXPECT_DISC_SHA256 pins it exactly when set.
Every check also fails on: a non-zero exit; any window on the display (error boxes are how dying step processes hid); no
progress for --stall-minutes (output, or files under the wine prefix and the output folder, growing); --timeout-minutes.

Needs: wine, Xvfb, xwininfo (apt: wine xvfb x11-utils). Nothing else is installed or changed; the wine prefix is a folder
(--prefix, default a temporary one). Exit 0 when everything passed.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WINESERVER = shutil.which('wineserver') or next(
    (c for c in ('/usr/lib/x86_64-linux-gnu/wine/wineserver', '/usr/lib/wine/wineserver64', '/usr/lib/wine/wineserver')
     if os.path.exists(c)), None)
ENV_DISCS = 'DW1H_DISCS'
ENV_SHA = 'DW1H_EXPECT_DISC_SHA256'
IGNORED_WINDOWS = ('Default IME', 'MSCTFIME UI')     # wine's own, never shown

SPAWN_PROBE = '''\
import multiprocessing, sys
def work(q):
    sys.stdout.flush(); sys.stderr.flush()      # a derive step does this first: None streams made it fail in 0.0.15
    q.put('child ok')
def main():
    multiprocessing.set_start_method('spawn')
    q = multiprocessing.Queue()
    p = multiprocessing.Process(target=work, args=(q,)); p.start(); p.join(60)
    if p.exitcode != 0:
        print('child exit', p.exitcode, flush=True); return 1
    print('spawn probe:', q.get(timeout=10), flush=True); return 0
if __name__ == '__main__':
    sys.exit(main())
'''

UNITS_PROBE = '''\
import os, sys, tempfile
sys.path.insert(0, {root!r})
os.environ['DERIVE_START'] = 'spawn'
from tools.derive import runner
from tools.derive.__main__ import Ctx
if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        got = runner.run_units(Ctx(t, None, jobs=2), [runner.Unit(n, os.getpid, ()) for n in ('one', 'two', 'three')])
    print('units probe:', len(got), 'units done', flush=True)
    sys.exit(0 if len(got) == 3 else 1)
'''


# ---------------------------------------------------------------- what to watch (pure: tested with fakes)
def parse_windows(tree):
    """`xwininfo -root -tree` text -> [(title, width, height)] of the named windows that are more than a dot."""
    found = []
    for line in tree.splitlines():
        m = re.match(r'\s+0x[0-9a-f]+ "(.*?)":.*?\s(\d+)x(\d+)[+-]', line)
        if m and m.group(1) not in IGNORED_WINDOWS and int(m.group(2)) * int(m.group(3)) > 1:
            found.append((m.group(1), int(m.group(2)), int(m.group(3))))
    return found


class Watchdog:
    """Decides, from what is polled, whether a run is fine, finished or broken. clock/poll are given, so tests fake them.
    probes: alive() -> exit code or None while running; windows() -> list; signature() -> anything that changes when
    the run makes progress."""
    def __init__(self, alive, windows, signature, stall, timeout, clock=time.monotonic):
        self.alive, self.windows, self.signature = alive, windows, signature
        self.stall, self.timeout, self.clock = stall, timeout, clock
        self.start = self.last_change = clock()
        self.last = signature()

    def step(self):
        """-> (verdict, text): 'running', 'done' (the process ended: exit code in text) or 'fail'."""
        now = self.clock()
        shown = self.windows()
        if shown:
            return 'fail', 'a window appeared: ' + ', '.join(f'"{t}" {w}x{h}' for t, w, h in shown)
        code = self.alive()
        if code is not None:
            return 'done', code
        sig = self.signature()
        if sig != self.last:
            self.last, self.last_change = sig, now
        if now - self.last_change > self.stall:
            return 'fail', f'no progress for {int(now - self.last_change)} s (stall limit {int(self.stall)} s): hung'
        if now - self.start > self.timeout:
            return 'fail', f'not finished in {int(self.timeout)} s'
        return 'running', ''


def newest(paths):
    """The newest modification time and the count of files under PATHS: a build writing anywhere changes it."""
    latest, count = 0.0, 0
    for top in paths:
        for base, _dirs, files in os.walk(top):
            for name in files:
                try:
                    latest = max(latest, os.stat(os.path.join(base, name)).st_mtime)
                    count += 1
                except OSError:
                    pass
    return round(latest, 1), count


def disc_problem(out_dir, expect_sha=None):
    """What is wrong with the disc the make left in OUT_DIR (a .cue and the .bin it names), or None."""
    cues = [n for n in os.listdir(out_dir) if n.lower().endswith('.cue')] if os.path.isdir(out_dir) else []
    if len(cues) != 1:
        return f'expected one .cue in the output, found {cues}'
    text = open(os.path.join(out_dir, cues[0]), encoding='utf-8', errors='replace').read()
    m = re.search(r'FILE "([^"]+)"', text)
    if not m or not os.path.isfile(os.path.join(out_dir, m.group(1))):
        return f'the .cue names {m.group(1) if m else "no file"}, which is not in the output'
    path = os.path.join(out_dir, m.group(1))
    size = os.path.getsize(path)
    if size < 100 << 20 or size % 2352:
        return f'{m.group(1)} is {size} bytes: not a raw disc image'
    if expect_sha:
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 22), b''):
                h.update(chunk)
        if h.hexdigest() != expect_sha.lower():
            return f'{m.group(1)} sha256 {h.hexdigest()} is not the expected {expect_sha}'
    return None


# ---------------------------------------------------------------- wine and the display
class NoDisplay:
    """Windows itself (--native): no windows to scan; a box behind which a process waits ends as a stall."""
    name = ''

    def windows(self):
        return []

    def close(self):
        pass


class Display:
    def __init__(self):
        r, w = os.pipe()
        self.proc = subprocess.Popen(['Xvfb', '-displayfd', str(w), '-screen', '0', '1280x800x24', '-nolisten', 'tcp'],
                                     pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(w)
        number = os.read(r, 32).strip()
        os.close(r)
        if not number:
            raise SystemExit('Xvfb did not start')
        self.name = ':' + number.decode()

    def windows(self):
        r = subprocess.run(['xwininfo', '-root', '-tree', '-display', self.name], capture_output=True, text=True, timeout=30)
        return parse_windows(r.stdout)

    def close(self):
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def wine_env(prefix, display, extra=None):
    env = dict(os.environ, WINEPREFIX=prefix, DISPLAY=display, WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml=')
    env.update(extra or {})
    return env


def kill_tree(proc, prefix):
    if os.name == 'nt':
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    subprocess.run([WINESERVER, '-k'], env=dict(os.environ, WINEPREFIX=prefix), capture_output=True, timeout=60)


def run_watched(name, argv, cwd, env, display, prefix, log, stall, timeout, watch_dirs):
    """Starts ARGV (wine ... exe), watches it until it ends -> (ok, text). The log gets its output."""
    with open(log, 'wb') as out:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                                **({} if os.name == 'nt' else {'start_new_session': True}))
        dog = Watchdog(lambda: proc.poll(), display.windows,
                       lambda: (os.path.getsize(log),) + newest(watch_dirs), stall, timeout)
        try:
            while True:
                verdict, text = dog.step()
                if verdict == 'running':
                    time.sleep(2)
                    continue
                break
        finally:
            if proc.poll() is None:
                kill_tree(proc, prefix)
                proc.wait()
    tail = open(log, encoding='utf-8', errors='replace').read()[-1500:].strip()
    if verdict == 'fail':
        return False, f'{text}\n{tail}'
    if text != 0:
        return False, f'exit code {text}\n{tail}'
    return True, tail.splitlines()[-1] if tail else ''


# ---------------------------------------------------------------- the app and the package
def fetch_release(tag, folder):
    """The Windows app and the package of a release (gh, in this checkout's repository; GH_REPO names another)."""
    for pattern in ('Horizon-Patcher-Windows.zip', 'horizon-package.tar.gz'):
        subprocess.run(['gh', 'release', 'download', tag, '-p', pattern, '-D', folder, '--clobber'], check=True)
    return os.path.join(folder, 'Horizon-Patcher-Windows.zip'), os.path.join(folder, 'horizon-package.tar.gz')


def find_exe(app, work):
    if os.path.isfile(app) and app.endswith('.zip'):
        dest = os.path.join(work, 'app')
        os.makedirs(dest)
        with zipfile.ZipFile(app) as z:
            z.extractall(dest)
        app = dest
    for base, _dirs, files in os.walk(app):
        if 'Horizon Patcher.exe' in files:
            return os.path.join(base, 'Horizon Patcher.exe')
    raise SystemExit(f'no "Horizon Patcher.exe" under {app}')


def package_root(package, work):
    """The folder holding tools/derive of a package (a .tar.gz or an unpacked folder)."""
    if os.path.isfile(package):
        dest = os.path.join(work, 'package')
        os.makedirs(dest)
        subprocess.run(['tar', 'xzf', package, '-C', dest], check=True)
        package = dest
    for root in (os.path.join(package, 'bundle'), package):
        if os.path.isdir(os.path.join(root, 'tools', 'derive')):
            return root
    raise SystemExit(f'no tools/derive in the package {package}')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--release', help='a release tag: its Windows app and package are downloaded (gh)')
    p.add_argument('--app', help='the app folder or Horizon-Patcher-Windows.zip (a CI artifact, a local build)')
    p.add_argument('--package', help='horizon-package.tar.gz or an unpacked package folder')
    p.add_argument('--discs', nargs='*', help=f'the four disc files; with no value, the list in ${ENV_DISCS}')
    p.add_argument('--native', action='store_true', help='on Windows itself (CI): run the exe directly, no wine or display; a '
                   'dialog is then caught by the stall limit, not by a window scan')
    p.add_argument('--checks', default='spawn,units,make', help='which of spawn, units, make to run (default: all that apply)')
    p.add_argument('--prefix', help='the wine prefix folder (default: a temporary one)')
    p.add_argument('--work', help='a folder for everything this makes (default: a temporary one, removed at the end)')
    p.add_argument('--stall-minutes', type=float, help='no progress for this long is a hang (default 2; 15 with --discs)')
    p.add_argument('--timeout-minutes', type=float, help='the longest a check may take (default 10; 180 with --discs)')
    a = p.parse_args(argv)
    for tool in (() if a.native else ('wine', WINESERVER, 'Xvfb', 'xwininfo')):
        if not (tool and shutil.which(tool)):
            raise SystemExit(f'{tool or "wineserver"} is not installed (apt: wine xvfb x11-utils)')
    discs = a.discs if a.discs else (os.environ.get(ENV_DISCS, '').split(os.pathsep) if a.discs is not None else [])
    discs = [d for d in discs if d]
    if a.discs is not None and not discs:
        raise SystemExit(f'--discs without files and ${ENV_DISCS} is empty')
    stall = (a.stall_minutes or (15 if discs else 2)) * 60
    timeout = (a.timeout_minutes or (180 if discs else 10)) * 60

    work = a.work or tempfile.mkdtemp(prefix='wine-check-')
    os.makedirs(work, exist_ok=True)
    try:
        app, package = a.app, a.package
        if a.release:
            app, fetched = fetch_release(a.release, os.path.join(work, 'release'))
            package = package or fetched
        if not app:
            p.error('give --release or --app')
        exe = find_exe(app, work)
        root = package_root(package, work) if package else None
        prefix = os.path.abspath(a.prefix or os.path.join(work, 'prefix'))
        display = NoDisplay() if a.native else Display()
        results = []
        try:
            env = dict(os.environ) if a.native else wine_env(prefix, display.name)
            if not a.native:
                subprocess.run(['wine', 'wineboot', '-u'], env=env, capture_output=True, timeout=900)
            probes = os.path.join(work, 'probes')
            os.makedirs(probes)
            with open(os.path.join(probes, 'spawnprobe.py'), 'w') as f:
                f.write(SPAWN_PROBE)
            checks = [('spawn', [exe, '-m', 'spawnprobe'], probes, env, [probes, prefix])]
            if root:
                with open(os.path.join(probes, 'unitsprobe.py'), 'w') as f:
                    f.write(UNITS_PROBE.format(root=os.path.abspath(root) if a.native
                                               else 'Z:' + os.path.abspath(root).replace('/', '\\')))
                checks.append(('units', [exe, '-m', 'unitsprobe'], probes, env, [probes, prefix]))
            out_dir = os.path.join(work, 'disc-out')
            if discs:
                if not package or not os.path.isfile(package):
                    p.error('--discs needs --package as a .tar.gz file (or --release)')
                os.makedirs(out_dir)
                checks.append(('make', [exe, '--make', *discs, '--out', out_dir, '--only', 'disc', '--package', package],
                               work, env, [prefix, out_dir]))
            wanted = a.checks.split(',')
            for name, argv_, cwd, env_, watch in [c for c in checks if c[0] in wanted]:
                started = time.monotonic()
                ok, text = run_watched(name, ([] if a.native else ['wine']) + argv_, cwd, env_, display, prefix,
                                       os.path.join(work, f'{name}.log'), stall, timeout, watch)
                if ok and name == 'make':
                    problem = disc_problem(out_dir, os.environ.get(ENV_SHA))
                    ok, text = (problem is None), problem or 'the disc is there'
                print(f'{"ok  " if ok else "FAIL"}  {name} ({time.monotonic() - started:.0f} s): {text}', flush=True)
                results.append(ok)
                if not ok:
                    break                      # (a window or a hung process may be left: the next check starts clean)
        finally:
            if not a.native:
                subprocess.run([WINESERVER, '-k'], env=dict(os.environ, WINEPREFIX=prefix), capture_output=True, timeout=60)
            display.close()
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
    return 0 if results and all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
