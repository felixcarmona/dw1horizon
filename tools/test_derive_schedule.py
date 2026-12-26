#!/usr/bin/env python3
"""Tests of derive build's steps side by side (tools/derive/schedule.py): a step starts only after the steps it reads
(AFTER, WAITS), every process of the build shares one --jobs budget, the manifest and the logs are those of the one-process
build (entries in build order), and a failing step stops the build with its message and leaves no process behind.

Fake steps in a scratch package: each sleeps, writes its file and appends its start/end to a journal; units of a step
write when they run, so the journal shows how many processes worked at once.

  tools/test_derive_schedule.py              fork and spawn (DERIVE_START)
  tools/test_derive_schedule.py fork|spawn   only one way
(selftest: derive-schedule)
"""
import argparse, json, multiprocessing, os, re, sys, tempfile, textwrap, time  # noqa: E401
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.derive import manifest, memclass, runner, schedule  # noqa: E402
from tools.derive.__main__ import Ctx  # noqa: E402

STEP = '''
import os, time
from tools.derive import runner
NAME, DESCRIPTION, AFTER, WAITS = {name!r}, 'fake step {name}', {after!r}, {waits!r}
UNITS, SECS, FAIL = {units!r}, {secs!r}, {fail!r}

def mark(journal, what):
    with open(journal, 'a') as f:
        f.write(f'{{time.monotonic():.4f}} {{what}} {{os.getpid()}}\\n')

def unit(journal, name, i, secs):
    mark(journal, f'+ {{name}}/{{i}}')
    time.sleep(secs)
    mark(journal, f'- {{name}}/{{i}}')
    return f'{{name}} unit {{i}}'

def outputs(ctx):
    return [(f'{{NAME}}.bin', f'FAKE/{{NAME.upper()}}.BIN'), (f'{{NAME}}-scratch.txt', None)]

def build(ctx):
    journal = ctx.path('journal')
    for a in AFTER + WAITS:        # what it reads must be there
        if not os.path.isfile(ctx.path(f'{{a}}.bin')):
            raise runner.StepError(f'{{NAME}} started before {{a}}')
    if FAIL:
        time.sleep(SECS)
        raise runner.StepError(f'{{NAME}} broke on purpose')
    if UNITS:
        ctx.run_units([runner.Unit(f'{{NAME}} {{i}}', unit, (journal, NAME, i, SECS)) for i in range(UNITS)])
    else:
        unit(journal, NAME, 0, SECS)
    with open(ctx.path(f'{{NAME}}.bin'), 'wb') as f:
        f.write(NAME.encode() * 3)
    with open(ctx.path(f'{{NAME}}-scratch.txt'), 'w') as f:
        f.write('x')
    ctx.log(f'{{NAME}} made')
'''
# name: (AFTER, units, seconds each, WAITS)
STEPS = {'a': ((), 6, 0.4, ()), 'b': ((), 0, 0.8, ()), 'c': (('a',), 3, 0.3, ()), 'd': (('b', 'c'), 0, 0.2, ()),
         'e': ((), 4, 0.3, ('b',))}


def package(folder, fail=None):
    pkg = os.path.join(folder, 'fakesteps')
    os.makedirs(pkg)
    open(os.path.join(pkg, '__init__.py'), 'w').close()
    for name, (after, units, secs, waits) in STEPS.items():
        with open(os.path.join(pkg, f'{name}.py'), 'w') as f:
            f.write(textwrap.dedent(STEP.format(name=name, after=after, units=units, secs=secs, waits=waits,
                                                     fail=name == fail)))
    sys.path.insert(0, folder)
    import importlib
    for name in list(sys.modules):
        if name == 'fakesteps' or name.startswith('fakesteps.'):
            del sys.modules[name]
    return [importlib.import_module(f'fakesteps.{n}') for n in STEPS]


def build(out, mods, jobs, concurrent):
    os.makedirs(os.path.join(out, 'derived', 'logs'), exist_ok=True)
    a = argparse.Namespace(strict=False, record=False, checks=False)
    ctx = Ctx(out, None, jobs=jobs)
    m = manifest.load(out)
    if concurrent:
        if not schedule.concurrent(a, ctx, mods):
            raise AssertionError('schedule.concurrent refused a plain build')
        schedule.run(a, ctx, mods, m, quiet=True)
    else:
        for mod in mods:
            e, plan = schedule.step(a, ctx, mod)
            manifest.put(m, e)
    for e in m['steps'].values():
        e['seconds'] = 0
    return m


def log(out, name):
    """A step's log without its timings."""
    with open(os.path.join(out, 'derived', 'logs', f'{name}.log')) as f:
        return re.sub(r'\(\d+\.\d+ s[^)]*\)', '', f.read())


def group():
    """The live processes this one left: its descendants, and the processes of its process group whose parent is not of
    the group (a worker whose step process died: init took it) but for its own ancestors, spawn's resource tracker aside (it lives as long as we
    do). [] where there is no /proc."""
    if not os.path.isdir('/proc/self'):
        return []
    me, pg, procs = os.getpid(), os.getpgrp(), {}
    for p in os.listdir('/proc'):
        try:
            fields = open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()
        except (OSError, IndexError):
            continue
        if p.isdigit() and fields[0] != 'Z':
            procs[int(p)] = (int(fields[1]), int(fields[2]))       # (parent, process group)

    def mine(p, seen=0):
        return p == me or (p in procs and seen < 64 and mine(procs[p][0], seen + 1))
    ancestors, p = set(), me
    while p in procs and p not in ancestors and len(ancestors) < 64:
        ancestors.add(p); p = procs[p][0]
    out = []
    for p, (parent, g) in procs.items():
        if p in ancestors or not (mine(parent) or (g == pg and procs.get(parent, (0, None))[1] != pg)):
            continue
        try:
            if b'resource_tracker' in open(f'/proc/{p}/cmdline', 'rb').read():
                continue
        except OSError:
            continue
        out.append(p)
    return out


def most_at_once(journal, only=None):
    """The most journal entries open at once (only: the steps' names to count, None all)."""
    n = top = 0
    for line in sorted(open(journal), key=lambda l: float(l.split()[0])):
        if only is not None and line.split()[2].split('/')[0] not in only:
            continue
        n += 1 if line.split()[1] == '+' else -1
        top = max(top, n)
    return top


def starved_sleeps():
    """A step whose first unit gets no memory sleeps between looks: wait([]) returns at once on Windows (a busy loop)."""
    class Empty:                    # a pool with nothing free for the first looks
        looks = 0

        def take(self, mib, rank, me):
            self.looks += 1
            return 0 if self.looks < 4 else mib

        def give(self, mib):
            pass

        def clear(self, me):
            pass

    waited, slept = [], []
    from multiprocessing import connection
    real = connection.wait, runner.time.sleep, runner._mem
    connection.wait = lambda conns, timeout=None: waited.append(len(conns)) or real[0](conns, timeout)
    runner.time.sleep = lambda s: slept.append(s) or real[1](s)
    runner._mem = Empty()
    try:
        with tempfile.TemporaryDirectory() as t:
            got = runner.run_units(Ctx(t, None, jobs=2), [runner.Unit(n, os.getpid, ()) for n in ('one', 'two')])
    finally:
        connection.wait, runner.time.sleep, runner._mem = real
    ok = len(got) == 2 and 0 not in waited and slept.count(runner.BUDGET_POLL) == 3
    print(f'  {"ok  " if ok else "FAIL"}  no memory free: {slept.count(runner.BUDGET_POLL)} sleeps, waits on {waited}')
    return ok


def run(method):
    os.environ['DERIVE_START'] = method
    print(f'{method}:')
    good = True
    with tempfile.TemporaryDirectory() as t:
        mods = package(t)
        ref = build(os.path.join(t, 'one'), mods, 1, False)
        for jobs in (2, 3):
            out = os.path.join(t, f'side{jobs}')
            t0 = time.perf_counter()
            got = build(out, mods, jobs, True)
            secs = time.perf_counter() - t0
            same = json.dumps(got) == json.dumps(ref)
            logs = all(log(os.path.join(t, 'one'), n) == log(out, n) for n in STEPS)
            top = most_at_once(os.path.join(out, 'journal'))
            ok = same and logs and top <= jobs and not multiprocessing.active_children()
            print(f'  {"ok  " if ok else "FAIL"}  --jobs {jobs}: manifest {"same" if same else "DIFFERS"}, logs '
                  f'{"same" if logs else "DIFFER"}, at most {top} at once, {secs:.1f} s')
            good &= ok
        # a memory budget (DERIVE_MEM_MIB): the units of a, c and e (the fake steps are of the default class) hold
        # the budget together, whatever the jobs: room for two at a time, for one, nothing in the logs or manifest changes
        one = memclass.mib('nosuchstep', 'x', method == 'spawn')
        for mem, most in ((2 * one + 10, 2), (one + 10, 1), (100, 1)):
            os.environ['DERIVE_MEM_MIB'] = str(mem)
            try:
                out = os.path.join(t, f'mem{mem}')
                got = build(out, mods, 8, True)
            finally:
                del os.environ['DERIVE_MEM_MIB']
            same = json.dumps(got) == json.dumps(ref)
            logs = all(log(os.path.join(t, 'one'), n) == log(out, n) for n in STEPS)
            top = most_at_once(os.path.join(out, 'journal'), ('a', 'c', 'e'))
            ok = same and logs and top <= most and not multiprocessing.active_children()
            print(f'  {"ok  " if ok else "FAIL"}  {mem} MiB: manifest {"same" if same else "DIFFERS"}, logs '
                  f'{"same" if logs else "DIFFER"}, at most {top} units at once (allowed {most})')
            good &= ok
        # a failing step: its message, nothing left running
        broken = os.path.join(t, 'broken')
        mods = package(broken, fail='b')     # (while a's and e's units run)
        t0 = time.perf_counter()
        try:
            build(os.path.join(t, 'fail'), mods, 3, True)
            got = None
        except SystemExit as e:
            got = str(e.code)
        secs = time.perf_counter() - t0
        time.sleep(0.5)
        left = multiprocessing.active_children() + group()
        ok = got is not None and 'b broke on purpose' in got and not left and secs < 15
        for q in left:
            print('   left:', q if isinstance(q, int) else q.pid, open(f'/proc/{q}/cmdline').read().replace('\0', ' ')[:150]
                  if isinstance(q, int) else q.name)
        print(f'  {"ok  " if ok else "FAIL"}  a failing step: "{got}" in {secs:.1f} s, {len(left)} processes left')
        good &= ok
        if method == 'spawn':
            good &= null_streams(t)
        sys.path.remove(t); sys.path.remove(broken)
        good &= starved_sleeps()
    return good


SITE = '''import sys
if '--multiprocessing-fork' in sys.argv:        # (the windowed Windows app: its spawned processes have no streams at all)
    sys.stdout = sys.stderr = None
'''


def null_streams(t):
    """Steps and unit workers whose sys.stdout and sys.stderr are None, as in the windowed app's spawned processes (a
    sitecustomize makes them so): the build completes, as it did not in 0.0.15 (sys.stdout.flush, then multiprocessing's
    sys.stderr.write, killed every step process)."""
    site = os.path.join(t, 'nullsite')
    os.makedirs(site)
    with open(os.path.join(site, 'sitecustomize.py'), 'w') as f:
        f.write(SITE)
    old = os.environ.get('PYTHONPATH')
    os.environ['PYTHONPATH'] = site + (os.pathsep + old if old else '')
    try:
        mods = package(os.path.join(t, 'nullpkg'))
        got = build(os.path.join(t, 'null'), mods, 3, True)
        ok = sorted(got['steps']) == sorted(STEPS) and not multiprocessing.active_children()
    except BaseException as e:                       # noqa: B902
        print('   ', type(e).__name__, e)
        ok = False
    finally:
        if old is None:
            del os.environ['PYTHONPATH']
        else:
            os.environ['PYTHONPATH'] = old
    print(f'  {"ok  " if ok else "FAIL"}  spawned processes without stdout and stderr')
    return ok


def main():
    methods = sys.argv[1:] or ['fork', 'spawn']
    results = [run(m) for m in methods]
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
