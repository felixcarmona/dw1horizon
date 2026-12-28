#!/usr/bin/env python3
"""Release channels: a cut goes out first as a beta that only testers take, then the same release, with the same
assets, is promoted to stable (docs/release/releasing.md "Beta, then stable").

A beta is the real annotated tag vX.Y.Z published as a GitHub prerelease. The version is baked into the discs, the
package and the update manifest, so a renamed beta tag could not be promoted without a new cut. Every client that looks
for "the latest release" (the desktop patcher, Horizon Play's updater on every platform, desktop.yml's redeploy) asks
GitHub's releases/latest, which never returns a draft or a prerelease: a beta reaches nobody who does not ask for it.
Two things would leak it, and both follow the channel: release.yml deploys the page only for a stable release, and
release.py --beta leaves the online server's minimum version alone.

A promotion needs a published prerelease, no open issue labelled `blocker`, a version not older than the current
stable release and BETA_HOURS since the beta's last change: its publication or the newest upload of any of its assets,
so an asset replaced during the beta starts the wait again. A promotion before that names its reason (`early`), which
the workflow log keeps. A beta that needs a fix is withdrawn (its title ends in "(withdrawn)"; it stays published
for the update edges through it) and never published again or promoted: the fix is a new beta.

  release_channel.py decide --release R.json [--latest TAG] [--blockers B.json] [--promote] [--early REASON] [--now ISO]
      prints `beta` or `stable` (release.yml); exit 1 with the reasons when a promotion is refused
  release_channel.py promote vX.Y.Z [--early REASON] [--dry-run] [--repo OWNER/NAME]
      the same checks with gh, then starts release.yml on the tag with promote=true (it checks again)
"""
import argparse
import datetime as dt
import json
import re
import shlex
import subprocess
import sys

BETA_HOURS = 48
TAG = re.compile(r'^v(\d+)\.(\d+)\.(\d+)$')


class Refused(Exception):
    pass


def vkey(tag):
    m = TAG.match(tag or '')
    if not m:
        raise ValueError(f'not a release tag: {tag!r}')
    return tuple(map(int, m.groups()))


def when(text):
    """An ISO 8601 time as GitHub writes it (2026-12-27T10:00:00Z), or None."""
    if not text:
        return None
    return dt.datetime.fromisoformat(text.replace('Z', '+00:00'))


def normal(release):
    """The fields used here, from `gh release view --json ...` (camelCase) or the REST API (snake_case)."""
    get = lambda *names: next((release[n] for n in names if n in release), None)   # noqa: E731
    return dict(tag=get('tagName', 'tag_name'), name=get('name') or '', draft=bool(get('isDraft', 'draft')),
                prerelease=bool(get('isPrerelease', 'prerelease')), published=when(get('publishedAt', 'published_at')),
                assets=[dict(name=a['name'], updated=when(a.get('updatedAt') or a.get('updated_at')
                                                          or a.get('createdAt') or a.get('created_at')))
                        for a in get('assets') or []])


def open_blockers(issues):
    """Open issues (not pull requests) of the GitHub issues API list."""
    return [i for i in issues or [] if 'pull_request' not in i and i.get('state', 'open') == 'open']


def decide(release, promote=False, latest=None, blockers=(), now=None, early=None):
    """('beta' | 'stable', notes) for publishing `release`; raises Refused for a promotion that is not allowed."""
    if not release:
        raise Refused('no GitHub release for this tag: stage its draft first')
    r = normal(release)
    notes = []
    if 'withdrawn' in r['name'].lower():
        raise Refused(f'{r["tag"]} is a withdrawn beta ({r["name"]}): it is neither published again nor promoted; '
                      'its fix is a new beta with the next version')
    if not r['prerelease']:
        if promote:
            notes.append(f'{r["tag"]} is already a stable release: this run only deploys it again')
        return 'stable', notes
    if not promote:
        return 'beta', notes
    problems = []
    if r['draft']:
        problems.append(f'{r["tag"]} is still a draft: the beta must be published (its tag pushed) and tested first')
    if latest and vkey(r['tag']) < vkey(latest):
        problems.append(f'{r["tag"]} is older than the stable release {latest}: a withdrawn beta is never promoted')
    for issue in open_blockers(blockers):
        problems.append(f'open blocker #{issue.get("number")}: {issue.get("title", "")}')
    if not r['draft']:
        now = now or dt.datetime.now(dt.timezone.utc)
        changes = [(r['published'], 'publication')] + [(a['updated'], a['name']) for a in r['assets'] if a['updated']]
        changes = [c for c in changes if c[0]]
        if not changes:
            problems.append(f'{r["tag"]} has no publication time')
        else:
            since, what = max(changes, key=lambda c: c[0])
            hours = (now - since).total_seconds() / 3600
            if hours < BETA_HOURS:
                wait = (f'the beta has been out {hours:.1f} h since its last change ({what}, {since:%Y-%m-%d %H:%M} UTC); '
                        f'{BETA_HOURS} h are needed')
                if early:
                    notes.append(f'EARLY PROMOTION: {wait}. Reason given: {early}')
                else:
                    problems.append(wait + ' (or give the reason for promoting early)')
    if problems:
        raise Refused('\n'.join(problems))
    return 'stable', notes


def gh_json(argv, missing=None):
    p = subprocess.run(['gh', *argv], capture_output=True, text=True)
    if p.returncode:
        if missing is not None and ('404' in p.stderr or 'not found' in p.stderr.lower()):
            return missing
        raise RuntimeError(f'gh {shlex.join(argv)} failed: {p.stderr.strip()}')
    return json.loads(p.stdout) if p.stdout.strip() else missing


def fetch(tag, repo=None):
    """(release, latest tag, blocker issues) of `tag` from GitHub."""
    where = ['--repo', repo] if repo else []
    release = gh_json(['release', 'view', tag, *where, '--json', 'tagName,name,isDraft,isPrerelease,publishedAt,assets'],
                      missing={})
    prefix = f'repos/{repo}' if repo else 'repos/{owner}/{repo}'
    latest = gh_json(['api', prefix + '/releases/latest'], missing={}).get('tag_name')
    blockers = gh_json(['api', prefix + '/issues?state=open&labels=blocker&per_page=100'])
    return release, latest, blockers


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('decide')
    d.add_argument('--release', required=True, help='gh release view --json tagName,name,isDraft,isPrerelease,publishedAt,assets')
    d.add_argument('--latest', default='')
    d.add_argument('--blockers', help='the issues API list of open issues labelled blocker')
    d.add_argument('--promote', action='store_true')
    d.add_argument('--early', default='')
    d.add_argument('--now')
    pr = sub.add_parser('promote')
    pr.add_argument('tag')
    pr.add_argument('--early', default='')
    pr.add_argument('--dry-run', action='store_true')
    pr.add_argument('--repo')
    a = p.parse_args(argv)
    try:
        if a.cmd == 'decide':
            with open(a.release, encoding='utf-8') as f:
                text = f.read().strip()
            release = json.loads(text) if text else {}
            blockers = json.load(open(a.blockers, encoding='utf-8')) if a.blockers else []
            channel, notes = decide(release, a.promote, a.latest or None, blockers, when(a.now), a.early or None)
            for line in notes:
                print('::warning::' + line, file=sys.stderr)
            print(channel)
            return 0
        vkey(a.tag)
        release, latest, blockers = fetch(a.tag, a.repo)
        if not normal(release or {'tagName': a.tag})['prerelease'] and release:
            raise Refused(f'{a.tag} is not a beta (not a prerelease): nothing to promote')
        channel, notes = decide(release, True, latest, blockers, early=a.early or None)
        for line in notes:
            print('!! ' + line)
        run = ['gh', 'workflow', 'run', 'release.yml', '--ref', a.tag, '-f', f'tag={a.tag}', '-f', 'promote=true',
               *(['-f', f'early={a.early}'] if a.early else []), *(['--repo', a.repo] if a.repo else [])]
        print(('would run: ' if a.dry_run else 'running: ') + shlex.join(run))
        if not a.dry_run:
            subprocess.run(run, check=True)
        print('After the run deploys the page and marks the release latest, by hand: the online server install, '
              'the engine tree and the #updates post (docs/release/releasing.md "Beta, then stable").')
        return 0
    except Refused as e:
        print('promotion refused:\n' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
