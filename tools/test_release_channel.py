#!/usr/bin/env python3
"""Tests of the release channels (tools/release_channel.py) and of their wiring in release.yml and release.py."""
import datetime as dt
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import release_channel as rc  # noqa: E402

NOW = dt.datetime(2026, 12, 27, 12, 0, tzinfo=dt.timezone.utc)


def ago(hours):
    return (NOW - dt.timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%SZ')


def release(tag='v0.0.17', pre=True, draft=False, published=72, assets=None, name=None):
    return dict(tagName=tag, name=name or f'Digimon World Horizon {tag[1:]}', isDraft=draft, isPrerelease=pre,
                publishedAt=None if draft else ago(published),
                assets=[dict(name=n, createdAt=ago(h), updatedAt=ago(h)) for n, h in (assets or {
                    'horizon-package.tar.gz': published + 1, 'horizon-update.txt': published - 1}).items()])


class Decide(unittest.TestCase):
    def test_stable_release_is_stable(self):
        self.assertEqual(rc.decide(release(pre=False))[0], 'stable')

    def test_prerelease_is_a_beta_even_as_a_draft(self):
        # the tag push runs while the release is still the staged draft: it must not deploy the page
        self.assertEqual(rc.decide(release(draft=True))[0], 'beta')
        self.assertEqual(rc.decide(release())[0], 'beta')

    def test_no_release_is_refused(self):
        with self.assertRaises(rc.Refused):
            rc.decide({})

    def test_promotion_after_48_hours(self):
        self.assertEqual(rc.decide(release(published=49), True, 'v0.0.16', [], NOW), ('stable', []))

    def test_promotion_too_early_is_refused_unless_a_reason_is_given(self):
        # the manifest got its player lines an hour after publication: the wait counts from that change
        with self.assertRaisesRegex(rc.Refused, r'out 46\.0 h since its last change \(horizon-update\.txt'):
            rc.decide(release(published=47), True, 'v0.0.16', [], NOW)
        channel, notes = rc.decide(release(published=47), True, 'v0.0.16', [], NOW, early='typo fix only')
        self.assertEqual(channel, 'stable')
        self.assertIn('typo fix only', notes[0])

    def test_an_asset_replaced_during_the_beta_starts_the_wait_again(self):
        swapped = release(published=96, assets={'horizon-package.tar.gz': 97, 'horizon-engine.tar.gz': 5})
        with self.assertRaisesRegex(rc.Refused, 'horizon-engine.tar.gz'):
            rc.decide(swapped, True, 'v0.0.16', [], NOW)

    def test_open_blockers_refuse_even_an_early_promotion(self):
        blockers = [dict(number=12, title='Freeze in Brains training', state='open'),
                    dict(number=13, title='a pull request', state='open', pull_request={})]
        with self.assertRaises(rc.Refused) as e:
            rc.decide(release(), True, 'v0.0.16', blockers, NOW, early='hurry')
        self.assertIn('#12', str(e.exception))
        self.assertNotIn('#13', str(e.exception))

    def test_draft_beta_cannot_be_promoted(self):
        with self.assertRaisesRegex(rc.Refused, 'draft'):
            rc.decide(release(draft=True), True, 'v0.0.16', [], NOW, early='x')

    def test_older_than_stable_cannot_be_promoted(self):
        with self.assertRaisesRegex(rc.Refused, 'older than the stable release v0.0.18'):
            rc.decide(release(), True, 'v0.0.18', [], NOW)

    def test_withdrawn_beta_is_never_published_or_promoted(self):
        withdrawn = release(name='Digimon World Horizon 0.0.17 beta (withdrawn)')
        for promote in (False, True):
            with self.assertRaisesRegex(rc.Refused, 'withdrawn'):
                rc.decide(withdrawn, promote, 'v0.0.16', [], NOW)

    def test_promoting_a_stable_release_only_redeploys(self):
        channel, notes = rc.decide(release(pre=False), True, 'v0.0.17', [], NOW)
        self.assertEqual(channel, 'stable')
        self.assertIn('already a stable release', notes[0])

    def test_rest_api_shape(self):
        rest = dict(tag_name='v0.0.17', name='x', draft=False, prerelease=True, published_at=ago(50),
                    assets=[dict(name='a', updated_at=ago(50))])
        self.assertEqual(rc.decide(rest)[0], 'beta')
        self.assertEqual(rc.decide(rest, True, 'v0.0.16', [], NOW)[0], 'stable')


class Cli(unittest.TestCase):
    def run_decide(self, data, *extra):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'release.json'
            path.write_text(json.dumps(data) if data is not None else '')
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = rc.main(['decide', '--release', str(path), '--now', NOW.isoformat(), *extra])
            return code, out.getvalue().strip(), err.getvalue()

    def test_decide_prints_the_channel(self):
        self.assertEqual(self.run_decide(release())[:2], (0, 'beta'))
        self.assertEqual(self.run_decide(release(pre=False))[:2], (0, 'stable'))

    def test_decide_refuses_with_exit_1(self):
        code, out, err = self.run_decide(release(published=10), '--promote', '--latest', 'v0.0.16')
        self.assertEqual((code, out), (1, ''))
        self.assertIn('promotion refused', err)

    def test_early_promotion_is_a_workflow_warning(self):
        code, out, err = self.run_decide(release(published=10), '--promote', '--early', 'one-line fix')
        self.assertEqual((code, out), (0, 'stable'))
        self.assertIn('::warning::EARLY PROMOTION', err)

    def test_missing_release_is_refused(self):
        self.assertEqual(self.run_decide({})[0], 1)


class Wiring(unittest.TestCase):
    """The two ways a beta could reach every player stay closed: the page deploy and the online server minimum."""

    def job(self, name):
        text = (ROOT / '.github/workflows/release.yml').read_text()
        start = text.index(f'\n  {name}:\n')
        end = min([i for i in (text.find('\n  ' + j + ':\n', start + 1) for j in ('build', 'deploy', 'publish'))
                   if i > start] or [len(text)])
        return text[start:end]

    def test_deploy_only_for_stable(self):
        self.assertIn("if: needs.build.outputs.channel == 'stable'", self.job('deploy'))
        self.assertIn('channel: ${{ steps.channel.outputs.channel }}', self.job('build'))

    def test_channel_is_decided_before_the_tag_checkout(self):
        build = self.job('build')
        self.assertLess(build.index('release_channel.py decide'), build.index('git checkout --detach'))

    def test_publish_keeps_a_beta_a_prerelease(self):
        publish = self.job('publish')
        self.assertIn("needs.build.outputs.channel == 'beta'", publish)
        beta = publish[publish.index('if [ "$CHANNEL" = beta ]'):publish.index('elif')]
        self.assertIn('--prerelease', beta)
        self.assertNotIn('--latest', beta)
        self.assertIn('--prerelease=false --latest', publish[publish.index('elif'):])

    def test_release_py_beta_is_a_prerelease_and_skips_the_online_install(self):
        import release
        self.assertEqual(release.beta_flags(SimpleNamespace(beta=True)), ['--prerelease'])
        self.assertEqual(release.beta_flags(SimpleNamespace(beta=False)), [])
        source = (ROOT / 'tools/release.py').read_text()
        publish = source[source.index("if a.publish:\n        with r.step('Push owner tag"):]
        self.assertLess(publish.index("if getattr(a, 'beta', False):"), publish.index('online_update('))
        self.assertLess(publish.index("if getattr(a, 'beta', False):"), publish.index('publish_engine_tree('))


if __name__ == '__main__':
    unittest.main()
