#!/usr/bin/env python3
"""Tests of the steps kept between runs (tools/derive/stepstore.py): a file in the store is whole and has the SHA-1 it
is named by, a damaged one is not put back (and goes), choose() keeps a step only with every file and sends back a later
writer of a shared file whose earlier step is made again, and reuse() puts the files back with the step's manifest entry.
Units: a unit of a step that keeps its units is put in place instead of run only when the release names its very files
and the store gives them back whole; a damaged object, a unit in an order group or a table without the unit runs it.
"""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'patcher'))
from tools.derive import stepstore as S  # noqa: E402
import variantreuse  # noqa: E402


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def step(name, after=(), outputs=()):
    return types.SimpleNamespace(NAME=name, AFTER=tuple(after), DESCRIPTION=name,
                                 outputs=lambda ctx, o=tuple(outputs): [(rel, disc) for rel, disc in o])


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.tmp.name, 'build', 'all')
        self.store = os.path.join(self.tmp.name, 'store')

    def tearDown(self):
        self.tmp.cleanup()

    def test_hashes_names_folders_with_slashes(self):
        write(os.path.join(self.out, 'a.bin'), b'a')
        write(os.path.join(self.out, 'dir', 'sub', 'b.bin'), b'b')
        h = S.hashes(self.out, ['a.bin', 'dir', 'missing.bin'])
        self.assertEqual(set(h), {'a.bin', 'dir/sub/b.bin'})
        self.assertEqual(sorted(S.hashes_names(self.out, ['a.bin', 'dir', 'missing.bin'])), sorted(h))

    def test_keep_then_restore(self):
        write(os.path.join(self.out, 'a.bin'), b'abc' * 1000)
        h = S.hashes(self.out, ['a.bin'])
        self.assertEqual(S.keep(self.store, self.out, h), 3000)
        self.assertEqual(S.keep(self.store, self.out, h), 0)            # already there: not copied again
        os.remove(os.path.join(self.out, 'a.bin'))
        self.assertTrue(S.restore(self.store, self.out, 'a.bin', h['a.bin']))
        self.assertEqual(open(os.path.join(self.out, 'a.bin'), 'rb').read(), b'abc' * 1000)
        self.assertEqual([f for _, _, fs in os.walk(self.store) for f in fs if f.endswith('.tmp')], [])

    def test_keep_skips_a_file_changed_since_it_was_hashed(self):
        write(os.path.join(self.out, 'a.bin'), b'one')
        h = S.hashes(self.out, ['a.bin'])
        write(os.path.join(self.out, 'a.bin'), b'two')
        S.keep(self.store, self.out, h)
        self.assertFalse(os.path.exists(S.object_path(self.store, h['a.bin'])))
        self.assertEqual([f for _, _, fs in os.walk(self.store) for f in fs], [])

    def test_keep_leaves_no_partial_object(self):
        write(os.path.join(self.out, 'a.bin'), b'x' * 10)
        h = S.hashes(self.out, ['a.bin'])
        real = os.replace
        with mock.patch.object(S.os, 'replace', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                S.keep(self.store, self.out, h)
        self.assertEqual([f for _, _, fs in os.walk(self.store) for f in fs], [])
        self.assertIs(os.replace, real)

    def test_damaged_object_is_not_restored_and_goes(self):
        write(os.path.join(self.out, 'a.bin'), b'good')
        h = S.hashes(self.out, ['a.bin'])
        S.keep(self.store, self.out, h)
        write(S.object_path(self.store, h['a.bin']), b'bad!')
        os.remove(os.path.join(self.out, 'a.bin'))
        self.assertFalse(S.restore(self.store, self.out, 'a.bin', h['a.bin']))
        self.assertFalse(os.path.exists(os.path.join(self.out, 'a.bin')))
        self.assertFalse(os.path.exists(os.path.join(self.out, 'a.bin.restoring')))
        self.assertFalse(os.path.exists(S.object_path(self.store, h['a.bin'])))
        self.assertFalse(S.restore(self.store, self.out, 'a.bin', h['a.bin']))     # missing: False too

    def objects(self, *shas):
        for sha in shas:
            write(S.object_path(self.store, sha), b'')

    def choose(self, mods, table):
        for n, files in table.items():            # (each step last ran here with the release's files)
            S.record_run(self.out, n, files)
        return S.choose(mods, table, self.store, self.out)

    def test_choose_needs_the_last_run_here_to_have_made_those_files(self):
        mods = [step('a'), step('b')]
        self.objects('1', '2')
        table = {'a': {'a.bin': '1'}, 'b': {'b.bin': '2'}}
        S.record_run(self.out, 'a', {'a.bin': '1'})
        S.record_run(self.out, 'b', {'b.bin': 'other'})
        self.assertEqual(S.choose(mods, table, self.store, self.out), ['a'])
        S.forget_run(self.out, 'a')                # (a started again and stopped half way)
        self.assertEqual(S.choose(mods, table, self.store, self.out), [])

    def test_choose_needs_every_file(self):
        mods = [step('a'), step('b', ['a'])]
        self.objects('1')
        table = {'a': {'a.bin': '1'}, 'b': {'b.bin': '2'}}
        self.assertEqual(self.choose(mods, table), ['a'])
        self.objects('2')
        self.assertEqual(self.choose(mods, table), ['a', 'b'])
        self.assertEqual(self.choose(mods, {'a': {'a.bin': '1'}}), ['a'])    # b not in the table: made

    def test_choose_sends_back_a_later_writer_of_a_shared_file(self):
        # models writes m.mmd, plan (after models) edits it in place; story is unrelated
        mods = [step('models'), step('story'), step('plan', ['models', 'story'])]
        self.objects('m1', 'm2', 's')
        table = {'models': {'m.mmd': 'm1'}, 'story': {'s.dws': 's'}, 'plan': {'m.mmd': 'm2'}}
        self.assertEqual(self.choose(mods, table), ['models', 'story', 'plan'])
        # story made again: plan comes after it, and plan's edit of m.mmd must start from models' file
        os.remove(S.object_path(self.store, 's'))
        self.assertEqual(self.choose(mods, table), ['models'])
        # models made again: plan too
        self.objects('s')
        os.remove(S.object_path(self.store, 'm1'))
        self.assertEqual(self.choose(mods, table), ['story'])

    def test_choose_reaches_a_fixpoint(self):
        # b writes x, c edits it after b, d edits it after c; a (made again: its object is missing) comes before c
        # only: b is kept (its files are the release's, whatever a does), c goes back, and so does d, after c
        mods = [step('a'), step('b'), step('c', ['a', 'b']), step('d', ['c'])]
        self.objects('x1', 'x2', 'x3')
        table = {'a': {'a.bin': 'a'}, 'b': {'x': 'x1'}, 'c': {'x': 'x2'}, 'd': {'x': 'x3'}}
        self.assertEqual(self.choose(mods, table), ['b'])
        self.objects('a')
        self.assertEqual(self.choose(mods, table), ['a', 'b', 'c', 'd'])

    def ctx(self):
        out = self.out
        return types.SimpleNamespace(out=out, root=self.tmp.name, path=lambda *p: os.path.join(out, *p))

    def test_reuse_puts_files_back_with_the_entry(self):
        mods = [step('a', outputs=[('a.bin', 'A.BIN'), ('dir', None), ('../all-maps/m.bin', None)])]
        write(os.path.join(self.out, 'a.bin'), b'a')
        write(os.path.join(self.out, 'dir', 'x.bin'), b'x')
        write(os.path.join(self.out + '-maps', 'm.bin'), b'm')
        table = {'a': S.hashes(self.out, ['a.bin', 'dir', '../all-maps/m.bin'])}
        S.keep(self.store, self.out, table['a'])
        for p in ('a.bin', os.path.join('dir', 'x.bin'), os.path.join('..', 'all-maps', 'm.bin')):
            os.remove(os.path.join(self.out, p))
        S.record_run(self.out, 'a', table['a'])
        got = S.reuse(self.ctx(), mods, table, self.store)
        name, files, s = got['a'][0]
        self.assertEqual(name, 'a')
        self.assertTrue(s['kept'])
        self.assertEqual(s['sha1'], table['a'])
        self.assertEqual(files['A.BIN']['sha1'], table['a']['a.bin'])
        self.assertEqual(open(os.path.join(self.out + '-maps', 'm.bin'), 'rb').read(), b'm')
        self.assertTrue(os.path.exists(os.path.join(self.out, 'derived', 'logs', 'a.log')))

    def test_reuse_refuses_a_file_outside_the_build(self):
        mods = [step('a', outputs=[('a.bin', None)])]
        self.objects('e')
        S.record_run(self.out, 'a', {'../../evil.bin': 'e'})
        with self.assertRaises(SystemExit):
            S.reuse(self.ctx(), mods, {'a': {'../../evil.bin': 'e'}}, self.store)

    def test_reuse_puts_back_the_partner_headroom_files(self):
        # (species writes them to build/partner-headroom, beside the build folder; plan names them)
        rel = '../partner-headroom/113-x.MMD'
        mods = [step('a', outputs=[(rel, None)])]
        write(os.path.join(self.out, rel), b'h')
        h = S.hashes(self.out, [rel])
        S.keep(self.store, self.out, h)
        os.remove(os.path.join(self.out, rel))
        S.record_run(self.out, 'a', h)
        S.reuse(self.ctx(), mods, {'a': h}, self.store)
        self.assertEqual(open(os.path.join(self.tmp.name, 'build', 'partner-headroom', '113-x.MMD'), 'rb').read(), b'h')

    def test_reuse_refuses_files_the_step_does_not_make(self):
        mods = [step('a', outputs=[('a.bin', None)])]
        write(os.path.join(self.out, 'a.bin'), b'a')
        h = S.hashes(self.out, ['a.bin'])
        write(os.path.join(self.out, 'b.bin'), b'b')
        h.update(S.hashes(self.out, ['b.bin']))
        S.keep(self.store, self.out, h)
        S.record_run(self.out, 'a', h)
        with self.assertRaises(SystemExit):
            S.reuse(self.ctx(), mods, {'a': h}, self.store)

    def test_worth_keeping_only_the_release_files(self):
        a = types.SimpleNamespace(reuse=None)
        self.assertTrue(S.worth_keeping(a, 'a', {'x': '1'}))
        t = os.path.join(self.tmp.name, 'table.json')
        with open(t, 'w') as f:
            f.write('{"a": {"x": "1"}}')
        a.reuse = t
        self.assertTrue(S.worth_keeping(a, 'a', {'x': '1'}))
        self.assertFalse(S.worth_keeping(a, 'a', {'x': '2'}))
        self.assertFalse(S.worth_keeping(a, 'b', {'x': '1'}))

    def test_source_readers_are_the_variant_reuse_ones(self):
        self.assertEqual(set(S.SOURCE_READERS), set(variantreuse.SOURCE_STEPS))
        steps = os.path.join(ROOT, 'tools', 'derive', 'steps')
        readers = {f[:-3] for f in os.listdir(steps) if f.endswith('.py')
                   and 'source-games' in open(os.path.join(steps, f), encoding='utf-8').read()}
        self.assertLessEqual(readers, set(S.SOURCE_READERS))


class ReleaseVerified(unittest.TestCase):
    """derive build --release-verified (the patcher's apply): the step that only checks is left out, by default nothing is."""
    def test_storyheap_is_left_out_only_when_verified(self):
        from tools.derive import __main__ as D
        for verified in (False, True):
            a = types.SimpleNamespace(steps=None, only=None, recipe='everything', release_verified=verified)
            names = [m.NAME for m in D._mods(a, D.Ctx('/nonexistent', None))]
            self.assertEqual('storyheap' in names, not verified)
            self.assertIn('story', names)
            self.assertIn('species', names)
        self.assertIn('storyheap', [m.NAME for m in D._mods(types.SimpleNamespace(steps=None, only=None, recipe='everything'),
                                                           D.Ctx('/nonexistent', None))])

    def test_the_flag_is_off_by_default(self):
        from tools.derive import __main__ as D
        self.assertFalse(D.Ctx('/nonexistent', None).verified)

    def test_map_checks_run_unless_verified(self):
        from unittest import mock
        from tools.derive.steps import maps
        entries = [{'step': 'maps', 'check': 'story-spawns'}, {'step': 'maps', 'check': 'pickups'}]
        for verified in (False, True):
            ran = []
            ctx = types.SimpleNamespace(verified=verified, root=ROOT, out='/nonexistent', run=lambda *a, **k: ran.append(a),
                                        path=lambda *p: '/nonexistent')
            with mock.patch.object(maps, 'entries', lambda c, step: entries), \
                    mock.patch.object(maps, 'step_outputs', lambda c, step: []), \
                    mock.patch.object(maps.runner, 'strict', lambda: False):
                maps.finish_step(ctx, 'maps')
            self.assertEqual(bool(ran), not verified)

    def test_recipe_arrival_check_is_left_out_when_verified(self):
        import os as _os
        from unittest import mock
        sys.path.insert(0, _os.path.join(ROOT, 'tools'))
        from maps import reach
        m = types.SimpleNamespace(warps=[{'targetMap': 1, 'x': 0, 'z': 0}], collision=[0x80] * 10000)
        with mock.patch.dict(_os.environ, {'DW_RELEASE_VERIFIED': '1'}):
            self.assertIsNone(reach.check_recipe_arrivals(m, 'T'))
        with mock.patch.dict(_os.environ):
            _os.environ.pop('DW_RELEASE_VERIFIED', None)
            with self.assertRaises(SystemExit):
                reach.check_recipe_arrivals(m, 'T')


RAN = []


def make(out, rel, data):
    """A unit: writes data to out/rel (and says it ran)."""
    RAN.append(rel)
    write(os.path.join(out, rel), data.encode())
    return f'{rel}\n'


class Units(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.tmp.name, 'build', 'all')
        self.store = os.path.join(self.tmp.name, 'store')
        RAN.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def ctx(self, keeper=None, jobs=1):
        return types.SimpleNamespace(out=self.out, root=self.tmp.name, jobs=jobs, record=False, unit_keep=keeper)

    def units(self, data='', **kw):
        from tools.derive import runner
        return [runner.Unit(n, make, (self.out, f'parts/{n}.bin', n + data), (), [f'parts/{n}.bin'], **kw)
                for n in ('a', 'b', 'c')]

    def run_with(self, table=None, store=True, jobs=1, **kw):
        from tools.derive import runner
        RAN.clear()
        ctx = self.ctx(jobs=jobs)
        ctx.unit_keep = S.Units(ctx, 'step', table, self.store if store else None)
        done = runner.run_units(ctx, self.units(**kw))
        return ctx.unit_keep, done

    def test_units_hashed_and_kept_as_they_end(self):
        for jobs in (1, 2):
            k, done = self.run_with(jobs=jobs)
            self.assertEqual(sorted(RAN) if jobs == 1 else [d.out for d in done],
                             ['parts/a.bin', 'parts/b.bin', 'parts/c.bin'] if jobs == 1 else
                             ['parts/a.bin\n', 'parts/b.bin\n', 'parts/c.bin\n'])
            self.assertEqual(set(k.units()), {'a', 'b', 'c'})
            self.assertEqual(k.units()['b'], {'parts/b.bin': S.sha1(os.path.join(self.out, 'parts', 'b.bin'))})
            for files in k.units().values():
                for sha in files.values():
                    self.assertTrue(os.path.isfile(S.object_path(self.store, sha)))

    def test_kept_unit_is_put_in_place_not_run(self):
        table = self.run_with()[0].units()
        import shutil
        shutil.rmtree(os.path.join(self.out, 'parts'))
        k, done = self.run_with(table)
        self.assertEqual(RAN, [])
        self.assertEqual(sorted(k.kept), ['a', 'b', 'c'])
        self.assertEqual(k.units(), table)
        self.assertTrue(all(d.out.startswith('kept from an earlier run') for d in done))
        self.assertEqual(open(os.path.join(self.out, 'parts', 'a.bin'), 'rb').read(), b'a')

    def test_changed_unit_runs_the_rest_are_kept(self):
        table = self.run_with()[0].units()
        table['b'] = {'parts/b.bin': '0' * 40}           # (the release made b otherwise)
        k, _ = self.run_with(table)
        self.assertEqual(RAN, ['parts/b.bin'])
        self.assertEqual(sorted(k.kept), ['a', 'c'])
        # (b's files are not the release's: not kept in the store)
        self.assertFalse(os.path.isfile(S.object_path(self.store, '0' * 40)))

    def test_with_a_table_only_the_release_files_are_kept(self):
        k, _ = self.run_with({'a': {'parts/a.bin': '1' * 40}}, data='new')
        self.assertEqual(sorted(RAN), ['parts/a.bin', 'parts/b.bin', 'parts/c.bin'])
        self.assertFalse(os.path.isdir(os.path.join(self.store, 'objects')))

    def test_damaged_object_runs_the_unit(self):
        table = self.run_with()[0].units()
        sha = table['a']['parts/a.bin']
        with open(S.object_path(self.store, sha), 'wb') as f:
            f.write(b'damaged')
        k, _ = self.run_with(table)
        self.assertEqual(RAN, ['parts/a.bin'])
        self.assertEqual(sorted(k.kept), ['b', 'c'])
        self.assertEqual(S.sha1(os.path.join(self.out, 'parts', 'a.bin')), sha)
        self.assertEqual(S.sha1(S.object_path(self.store, sha)), sha)   # (the damaged object went; the unit's is kept)

    def test_unit_whose_files_are_not_its_outputs_runs(self):
        table = self.run_with()[0].units()
        table['a'] = dict(table['a'], **{'parts/extra.bin': table['b']['parts/b.bin']})
        table['b'] = {}
        k, _ = self.run_with(table)
        self.assertEqual(sorted(RAN), ['parts/a.bin', 'parts/b.bin'])
        self.assertEqual(k.kept, ['c'])

    def test_unit_outside_the_build_runs(self):
        write(os.path.join(self.tmp.name, 'elsewhere.bin'), b'x')
        sha = S.hashes(self.tmp.name, ['elsewhere.bin'])['elsewhere.bin']
        S.keep(self.store, self.tmp.name, {'elsewhere.bin': sha})
        from tools.derive import runner
        ctx = self.ctx()
        ctx.unit_keep = S.Units(ctx, 'step', {'a': {'../../elsewhere.bin': sha}}, self.store)
        unit = runner.Unit('a', make, (self.out, '../../elsewhere.bin', 'y'), (), ['../../elsewhere.bin'])
        runner.run_units(ctx, [unit])
        self.assertEqual(RAN, ['../../elsewhere.bin'])

    def test_order_group_units_are_never_kept(self):
        table = self.run_with()[0].units()
        k, _ = self.run_with(table, order_group='shared')
        self.assertEqual(len(RAN), 3)
        self.assertEqual(k.kept, [])
        self.assertIsNone(k.units())

    def test_no_table_for_the_step_runs_every_unit(self):
        self.run_with()
        k, _ = self.run_with({})
        self.assertEqual(len(RAN), 3)
        self.assertEqual(k.kept, [])

    def test_unit_keeper_only_for_steps_that_say_so(self):
        from tools.derive import schedule
        ctx = self.ctx()
        a = types.SimpleNamespace(hashes=False, keep=self.store, reuse=None, reuse_units=None, record=False)
        plain = types.SimpleNamespace(NAME='plain')
        units = types.SimpleNamespace(NAME='units', KEEP_UNITS=True)
        self.assertIsNone(schedule.unit_keeper(a, ctx, plain))
        self.assertEqual(schedule.unit_keeper(a, ctx, units).store, self.store)
        a.reuse = os.path.join(self.tmp.name, 'reuse.json')       # (the patcher's, a package without units)
        k = schedule.unit_keeper(a, ctx, units)
        self.assertIsNone(k.store)                                 # hashed for the manifest, nothing kept
        a.reuse_units = os.path.join(self.tmp.name, 'units.json')
        write(a.reuse_units, b'{"units": {"a": {"parts/a.bin": "11"}}}')
        k = schedule.unit_keeper(a, ctx, units)
        self.assertEqual((k.store, k.table), (self.store, {'a': {'parts/a.bin': '11'}}))
        self.assertEqual(schedule.unit_keeper(a, ctx, types.SimpleNamespace(NAME='other', KEEP_UNITS=True)).table, {})
        a.record = True
        self.assertIsNone(schedule.unit_keeper(a, ctx, units))
        a.record, a.keep = False, None
        self.assertIsNone(schedule.unit_keeper(a, ctx, units))     # (neither --hashes nor --keep)
        with mock.patch.dict(os.environ, {'DW_BUILD_CACHE': '1'}):     # (make-release's cached runs: tables too)
            a.hashes = True
            self.assertIsNotNone(schedule.unit_keeper(a, ctx, units))

    def test_build_cache_units_are_hashed(self):
        # make-release's runs with its build cache: cache.run_units wraps the units, runner.run_units hashes them
        from tools.derive import cache, runner
        for run in ('miss', 'hit'):
            ctx = self.ctx()
            ctx.cache_step, ctx.env, ctx.facts, ctx.locks_read_only = 'step', {}, None, True
            ctx.unit_keep = S.Units(ctx, 'step', None, None)
            with mock.patch.dict(os.environ, {'DW_BUILD_CACHE': os.path.join(self.tmp.name, 'cache')}):
                done = runner.run_units(ctx, cache.units(ctx, self.units()))
            self.assertTrue(all(d.out.startswith(f'cache {run}') for d in done))
            self.assertEqual(set(ctx.unit_keep.units()), {'a', 'b', 'c'})

    def test_keep_units_steps_declare_every_file(self):
        # the steps that keep their units; localize's units write a part list beside their outputs (not kept)
        steps = os.path.join(ROOT, 'tools', 'derive', 'steps')
        flagged = {f[:-3] for f in os.listdir(steps) if f.endswith('.py')
                   and '\nKEEP_UNITS = True' in open(os.path.join(steps, f), encoding='utf-8').read()}
        self.assertEqual(flagged, {'imports', 'overlays', 'cards'})


if __name__ == '__main__':
    unittest.main()
