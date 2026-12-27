#!/usr/bin/env python3
"""Nightly check of the head of main: build it, run the steps of nightly-steps.txt, leave a red/green status.

  nightly.py run [--force] [--ref REF] [--only A,B] [--no-fetch] [--no-build] [--steps FILE]
  nightly.py status [--json] [--history N]     prints the last run; exit 0 green, 1 red, 2 no run or too old
  nightly.py list                              the steps and their timeouts

It is meant for one machine that has the private discs. Everything comes from the environment:

  DW_NIGHTLY_STATE      state directory, outside the repository (latest.json, history/, logs/, lock)   [required]
  DW_NIGHTLY_CHECKOUT   the dedicated checkout (a git worktree of this repository), kept between runs so the
                        build cache holds: same path, same build name every night                      [required for run]
  DW_NIGHTLY_INPUTS     a developed checkout holding the local-only inputs (extracted/, .tools/, .venv/, text/*,
                        decomp outputs); copied or linked into the checkout once      [default: this repository]
  ISOS, SOURCE_ISOS     the disc folders `python3 -m tools.dev build` reads (docs/building.md)
  DW_NIGHTLY_LANG       build only these languages (comma separated, include en); empty = every language
  DW_NIGHTLY_REF        what to check                                                  [default: origin/main]
  DW_NIGHTLY_PORT_BASE  first emulator port; step N uses base+N                                    [default: 38400]
  DW_NIGHTLY_KEEP       runs kept in history/                                                          [default: 30]
  DW_NIGHTLY_MAX_AGE_H  `status` exits 2 when the last run is older                                    [default: 36]
  DW_NIGHTLY_KITS       1 = also build the online referee's kits (skipped by default: slow, the cut checks them)
  DW_NIGHTLY_BUILD_TIMEOUT  seconds for the build step                                              [default: 10800]

A run: fetch the ref; stop when that commit was already checked (--force overrides); put the checkout on it; build
the game under the fixed name `nightly`; run each line of the steps file (name, timeout in seconds, shell command)
with its own log. Every step needs the build: it is skipped, not failed, when the build failed; a step named
full-* is skipped when DW_NIGHTLY_LANG limits the languages (checks of saves written with another language). The steps see
$PY $DISC $EXE $OUT $PORT $CHECKOUT, DW_SELFTEST_DERIVE, DW_SYMS and EMU_PORT. The log of a step is kept in
STATE/logs/RUN/NAME.log. The first red after a green run names the commits merged since that green run.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(os.environ.get('DW_NIGHTLY_REPO') or Path(__file__).resolve().parents[2])
BUILD_NAME = 'nightly'
SENTINEL = re.compile(r'^\s*(FAIL|FAILED)\b|Traceback|\bAssertionError|\w+Error\b|\berror:|timed out|\bhung\b|\bfroze\b')


def state_dir():
    d = os.environ.get('DW_NIGHTLY_STATE')
    if not d:
        sys.exit('set DW_NIGHTLY_STATE to a directory outside the repository')
    d = Path(d).expanduser().resolve()
    if REPO in d.parents or d == REPO:
        sys.exit('DW_NIGHTLY_STATE must be outside the repository')
    for sub in ('history', 'logs'):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def git(*args, cwd=REPO, check=True):
    r = subprocess.run(['git', *map(str, args)], cwd=cwd, text=True, capture_output=True)
    if check and r.returncode:
        raise RuntimeError(f'git {" ".join(map(str, args))}: {r.stderr.strip()}')
    return r.stdout.strip()


# ---- steps file ---------------------------------------------------------------------------------------------

def read_steps(path):
    steps = []
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = line.split(None, 2)
        if len(parts) != 3 or not parts[1].isdigit():
            sys.exit(f'{path}:{n}: expected "name timeout_seconds command"')
        if any(s['name'] == parts[0] for s in steps):
            sys.exit(f'{path}:{n}: duplicate step {parts[0]}')
        steps.append(dict(name=parts[0], timeout=int(parts[1]), command=parts[2]))
    return steps


# ---- running a command with a timeout --------------------------------------------------------------------------

def run_logged(command, log, timeout, env, cwd, cleanup=None):
    """Run COMMAND in its own process group; returns (status, exit code, seconds)."""
    started = time.monotonic()
    with open(log, 'wb') as out:
        out.write(f'$ {command}\n'.encode())
        out.flush()
        p = subprocess.Popen(['bash', '-c', command], cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                             start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
            status = 'pass' if code == 0 else 'fail'
        except subprocess.TimeoutExpired:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, sig)
                except ProcessLookupError:
                    break
                try:
                    p.wait(timeout=20)
                    break
                except subprocess.TimeoutExpired:
                    pass
            code, status = None, 'timeout'
            out.write(f'\n[nightly] timed out after {timeout} s\n'.encode())
    if cleanup:
        subprocess.run(cleanup, shell=True, cwd=cwd, env=env, capture_output=True, timeout=120)
    return status, code, round(time.monotonic() - started, 1)


def first_failing(log, limit=8):
    lines = Path(log).read_text(errors='replace').splitlines()
    hits = [l.strip()[:200] for l in lines[1:] if SENTINEL.search(l)]
    if any(l.startswith(('FAIL', 'AssertionError')) for l in hits):   # the verdict lines first, then the traceback frames
        hits = [l for l in hits if l.startswith(('FAIL', 'AssertionError'))]
    return (hits or [l.strip()[:200] for l in lines[-limit:] if l.strip()])[:limit]


# ---- checkout ---------------------------------------------------------------------------------------------------

LINKS = ['.tools', '.venv', 'text/us', 'text/jp', 'text/jp-rev1', 'text/original', 'text/es-fan',
         'build/localized-src', 'content/localized/signs/fromjp', 'build/decomp-int']
COPIES = ['decomp/asm', 'decomp/assets', 'decomp/disks', 'decomp/build', 'extracted']


def prepare_checkout(checkout, sha, inputs, log):
    """Put the dedicated checkout on SHA; bring in the local-only inputs the first time (idempotent)."""
    def say(msg):
        log.write(msg + '\n')
        log.flush()
    if not (checkout / '.git').exists():
        checkout.parent.mkdir(parents=True, exist_ok=True)
        git('worktree', 'add', '--detach', checkout, sha)
        say(f'worktree added at {checkout}')
    else:
        git('checkout', '-f', '--detach', sha, cwd=checkout)
        git('clean', '-fdq', cwd=checkout)
    git('submodule', 'update', '--init', 'decomp', cwd=checkout)
    if (checkout / 'decomp/.gitmodules').exists():
        git('submodule', 'update', '--init', '--recursive', cwd=checkout / 'decomp', check=False)
    for rel in COPIES:
        dst, src = checkout / rel, inputs / rel
        if dst.exists():
            continue
        if not src.exists():
            say(f'missing input {rel}')
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        say(f'copy {rel}')
        shutil.copytree(src, dst, symlinks=True)
    for rel in LINKS:
        dst, src = checkout / rel, inputs / rel
        if dst.exists() or dst.is_symlink():
            continue
        if not src.exists():
            say(f'missing input {rel}')
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.symlink_to(src)
    pin = git('rev-parse', 'HEAD:decomp', cwd=checkout)
    try:
        have = git('rev-parse', 'HEAD', cwd=inputs / 'decomp')
        if have != pin:
            say(f'warning: decomp pin {pin[:9]} differs from the inputs\' decomp {have[:9]}; its copied outputs may be stale')
    except RuntimeError:
        pass


# ---- the run ----------------------------------------------------------------------------------------------------

def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def run(a):
    state = state_dir()
    checkout = os.environ.get('DW_NIGHTLY_CHECKOUT')
    if not checkout:
        sys.exit('set DW_NIGHTLY_CHECKOUT to the dedicated checkout path')
    checkout = Path(checkout).expanduser().resolve()
    inputs = Path(os.environ.get('DW_NIGHTLY_INPUTS') or REPO).expanduser().resolve()
    lock = state / 'lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        pid = lock.read_text().strip()
        if pid.isdigit() and Path(f'/proc/{pid}').exists():
            sys.exit(f'another nightly run is active (pid {pid})')
        lock.unlink()
        return run(a)
    try:
        return _run(a, state, checkout, inputs)
    finally:
        lock.unlink(missing_ok=True)


def _run(a, state, checkout, inputs):
    ref = a.ref or os.environ.get('DW_NIGHTLY_REF') or 'origin/main'
    if not a.no_fetch and '/' in ref:
        remote, _, branch = ref.partition('/')
        git('fetch', '-q', remote, branch)
    sha = git('rev-parse', ref)
    latest = load(state / 'latest.json')
    if latest and latest['commit'] == sha and latest['result'] in ('green', 'red') and not a.force:
        print(f'{sha[:9]} already checked ({latest["result"]}); nothing to do (--force to repeat)')
        return 0
    if latest and latest['result'] not in ('green', 'red'):   # a run that was cut short: judge against the one before
        old = sorted((state / 'history').glob('*.json'))
        latest = load(old[-1]) if old else None
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + sha[:8]
    logs = state / 'logs' / stamp
    logs.mkdir(parents=True)
    steps_file = Path(a.steps) if a.steps else None
    row = dict(commit=sha, subject=git('log', '-1', '--format=%s', sha), ref=ref, started=now(), run=stamp,
               checkout=str(checkout), lang=os.environ.get('DW_NIGHTLY_LANG') or 'all', steps=[])
    t0 = time.monotonic()

    def record(name, status, code, seconds, log, extra=None):
        s = dict(name=name, status=status, exit=code, seconds=seconds, log=str(log) if log else None)
        if status in ('fail', 'timeout') and log:
            s['first_failing'] = first_failing(log)
        s.update(extra or {})
        row['steps'].append(s)
        print(f'  {status:<7} {name} ({seconds:.0f} s)', flush=True)
        write(state, row, final=False)

    print(f'nightly {stamp}: {row["subject"]}', flush=True)
    # 1. the checkout
    began, setup_log = time.monotonic(), logs / 'checkout.log'
    try:
        with open(setup_log, 'w') as log:
            prepare_checkout(checkout, sha, inputs, log)
        record('checkout', 'pass', 0, time.monotonic() - began, setup_log)
    except Exception as e:  # noqa: BLE001
        Path(setup_log).write_text(Path(setup_log).read_text() + f'\n{e}\n')
        record('checkout', 'fail', 1, time.monotonic() - began, setup_log)
        return finish(state, row, t0, latest)
    steps = read_steps(steps_file or checkout / 'tools/dev/nightly-steps.txt')
    if a.only:
        wanted = set(a.only.split(','))
        steps = [s for s in steps if s['name'] in wanted]
    py = str(checkout / '.venv/bin/python') if (checkout / '.venv/bin/python').exists() else sys.executable
    out = checkout / 'build' / BUILD_NAME
    base = dict(os.environ, PY=py, CHECKOUT=str(checkout), DISC=str(out) + '.cue', EXE=str(out / 'exe/SLUS_010.32'),
                DW_SELFTEST_DERIVE=str(out), DW_SYMS=str(out / 'exe/SLUS_010.32'), PYTHONUNBUFFERED='1')
    # 2. the build
    built = a.no_build and Path(base['DISC']).exists()
    if not a.no_build:
        cmd = f'{shlex.quote(py)} -m tools.dev build --name {BUILD_NAME}'
        if os.environ.get('DW_NIGHTLY_KITS') != '1':
            cmd += ' --no-online-kits'
        if os.environ.get('DW_NIGHTLY_LANG'):
            cmd += f' --lang {shlex.quote(os.environ["DW_NIGHTLY_LANG"])}'
        log = logs / 'build.log'
        status, code, secs = run_logged(cmd, log, int(os.environ.get('DW_NIGHTLY_BUILD_TIMEOUT', 10800)), base, checkout)
        record('build', status, code, secs, log)
        built = status == 'pass'
    # 3. the steps
    for n, s in enumerate(steps):
        log = logs / f'{s["name"]}.log'
        port = int(os.environ.get('DW_NIGHTLY_PORT_BASE', 38400)) + n
        sout = logs / f'{s["name"]}.out'
        sout.mkdir()
        env = dict(base, PORT=str(port), EMU_PORT=str(port), OUT=str(sout))
        if s['name'].startswith('full-') and os.environ.get('DW_NIGHTLY_LANG'):
            log.write_text('needs a build of every language (DW_NIGHTLY_LANG is set)\n')
            record(s['name'], 'skipped', None, 0, log, dict(reason='needs every language'))
            continue
        if not built:
            log.write_text('the build did not pass\n')
            record(s['name'], 'skipped', None, 0, log, dict(reason='the build did not pass'))
            continue
        stop = f'{shlex.quote(py)} tools/dev/emulator.py stop >/dev/null 2>&1; true'
        status, code, secs = run_logged(s['command'], log, s['timeout'], env, checkout, cleanup=stop)
        record(s['name'], status, code, secs, log, dict(timeout=s['timeout']))
        if status == 'pass' and not any(sout.iterdir()):
            sout.rmdir()
    return finish(state, row, t0, latest)


def finish(state, row, t0, previous):
    bad = [s for s in row['steps'] if s['status'] in ('fail', 'timeout')]
    row['result'] = 'red' if bad else 'green'
    row['finished'] = now()
    row['seconds'] = round(time.monotonic() - t0)
    prev_green = load(state / 'last-green.json')
    if row['result'] == 'red' and prev_green:
        row['last_green'] = prev_green['commit']
        row['first_red'] = bool(previous and previous['result'] == 'green')
        try:
            if row['first_red'] or (previous and previous.get('merged_since_green')):
                row['merged_since_green'] = git('log', '--first-parent', '--format=%h %s',
                                                f'{prev_green["commit"]}..{row["commit"]}').splitlines()
        except RuntimeError:
            row['merged_since_green'] = ['(history of the last green commit is not available)']
    write(state, row, final=True)
    if row['result'] == 'green':
        (state / 'last-green.json').write_text(json.dumps(dict(commit=row['commit'], finished=row['finished'])))
    runs = sorted((state / 'history').glob('*.json'))
    for old in runs[:-int(os.environ.get('DW_NIGHTLY_KEEP', 30))]:
        old.unlink()
        shutil.rmtree(state / 'logs' / old.stem, ignore_errors=True)
    print(summary(row))
    return 1 if row['result'] == 'red' else 0


def write(state, row, final):
    """latest.json is rewritten after each step so a crashed run still leaves a trace (result 'running')."""
    row = dict(row, result=row.get('result', 'running'))
    tmp = state / 'latest.json.tmp'
    tmp.write_text(json.dumps(row, indent=1))
    os.replace(tmp, state / 'latest.json')
    if final:
        (state / 'history' / f'{row["run"]}.json').write_text(json.dumps(row, indent=1))


# ---- status -----------------------------------------------------------------------------------------------------

def summary(row):
    out = [f'{row["result"].upper()}  {row["commit"][:9]}  {row["subject"][:70]}',
           f'run {row["run"]}  started {row["started"]}  took {row.get("seconds", "?")} s  languages: {row.get("lang")}']
    for s in row['steps']:
        out.append(f'  {s["status"]:<7} {s["name"]:<26} {s["seconds"]:>7.0f} s')
        for line in s.get('first_failing', [])[:4]:
            out.append(f'            | {line}')
        if s['status'] in ('fail', 'timeout') and s.get('log'):
            out.append(f'            log: {s["log"]}')
    if row.get('merged_since_green'):
        label = 'first red since' if row.get('first_red') else 'still red since'
        out.append(f'{label} {row["last_green"][:9]}; merged since:')
        out += [f'  {l}' for l in row['merged_since_green'][:40]]
    return '\n'.join(out)


def status(a):
    state = state_dir()
    row = load(state / 'latest.json')
    if not row:
        print('no nightly run recorded')
        return 2
    if a.json:
        print(json.dumps(row, indent=1))
    else:
        print(summary(row))
        if a.history:
            print('\nhistory:')
            for f in sorted((state / 'history').glob('*.json'))[-a.history:]:
                h = load(f)
                print(f'  {h["run"]:<26} {h["result"]:<6} {h.get("seconds", "?"):>6} s  {h["subject"][:50]}')
    if row['result'] == 'running':
        print('(a run is in progress or was cut short)')
    age = (datetime.now(timezone.utc) - datetime.strptime(row['started'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)).total_seconds() / 3600
    if age > float(os.environ.get('DW_NIGHTLY_MAX_AGE_H', 36)) and row['result'] != 'running':
        print(f'STALE: the last run started {age:.0f} h ago')
        return 2
    return {'green': 0, 'red': 1}.get(row['result'], 2)


def list_steps(a):
    for s in read_steps(a.steps or REPO / 'tools/dev/nightly-steps.txt'):
        print(f'{s["name"]:<28} {s["timeout"]:>6} s  {s["command"]}')
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('--force', action='store_true')
    r.add_argument('--ref')
    r.add_argument('--only')
    r.add_argument('--no-fetch', action='store_true')
    r.add_argument('--no-build', action='store_true', help='use the build already in the checkout')
    r.add_argument('--steps', help='a steps file (default: the checkout\'s tools/dev/nightly-steps.txt)')
    s = sub.add_parser('status')
    s.add_argument('--json', action='store_true')
    s.add_argument('--history', type=int, default=0)
    l = sub.add_parser('list')
    l.add_argument('--steps')
    a = p.parse_args()
    sys.exit({'run': run, 'status': status, 'list': list_steps}[a.cmd](a))


if __name__ == '__main__':
    main()
