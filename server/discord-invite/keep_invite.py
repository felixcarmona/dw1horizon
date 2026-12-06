#!/usr/bin/env python3
"""Keeps a working Discord invite behind a fixed address, with no page deployment.

    keep_invite.py --token-file FILE --channel ID --dir DIR [--on-change COMMAND]

Run it from a timer. It asks Discord about the invite remembered in DIR/code. When Discord says that invite no longer
exists (or it has an expiry date), the bot makes a new permanent one in the channel, and DIR/redirect.conf is rewritten:
an nginx fragment with `location = /discord` (a 302 to the invite) and `location = /discord.json` (the same address
for the page, readable from any origin). COMMAND then makes the web server read it again; when COMMAND fails, the
former fragment is put back (the next run tries again). Nothing is changed when Discord cannot be reached or answers anything else: only its own
"unknown invite" decides. The bot needs Create Invite in the channel.

Exit status: 0 the invite works (kept or replaced), 1 could not check or replace.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = 'https://discord.com/api/v10'
CODE = re.compile(r'[A-Za-z0-9-]{2,32}')

FRAGMENT = '''# Written by keep_invite.py: do not edit.
location = /discord {{
    add_header Cache-Control "no-store" always;
    return 302 https://discord.gg/{code};
}}
location = /discord.json {{
    default_type application/json;
    add_header Access-Control-Allow-Origin "*" always;
    add_header Cache-Control "no-store" always;
    return 200 '{{"invite":"https://discord.gg/{code}"}}';
}}
'''


def call(token, method, path, body=None):
    """(status, json) of one API call; waits out a rate limit twice."""
    for _ in range(3):
        req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                     headers={'Authorization': f'Bot {token}', 'Content-Type': 'application/json',
                                              'User-Agent': 'DiscordBot (keep-invite, 1)'})
        try:
            with urllib.request.urlopen(req, timeout=20) as got:
                return got.status, json.load(got)
        except urllib.error.HTTPError as error:
            try:
                answer = json.load(error)
            except ValueError:
                answer = {}
            if error.code != 429:
                return error.code, answer
            time.sleep(min(float(answer.get('retry_after', 5)), 30) + 1)
    return 429, {}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--token-file', required=True, type=pathlib.Path)
    ap.add_argument('--channel', required=True, help='the channel a new invite opens')
    ap.add_argument('--dir', required=True, type=pathlib.Path, help='holds code and redirect.conf')
    ap.add_argument('--on-change', help='shell command run after redirect.conf changed')
    args = ap.parse_args()
    token = args.token_file.read_text().strip()
    code_file, fragment_file = args.dir / 'code', args.dir / 'redirect.conf'
    code = code_file.read_text().strip() if code_file.exists() else ''

    if code:
        status, invite = call(token, 'GET', f'/invites/{code}?with_expiration=true')
        works = status == 200 and not invite.get('expires_at')
        gone = status == 404 or (status == 200 and invite.get('expires_at'))
        if not works and not gone:
            print(f'could not check the invite {code}: HTTP {status} {invite.get("message", "")}', file=sys.stderr)
            return 1
        if works and fragment_file.exists() and f'discord.gg/{code};' in fragment_file.read_text():
            return 0
        if gone:
            print(f'the invite {code} no longer works ({invite.get("message") or invite.get("expires_at")})')
            code = ''

    if not code:
        status, invite = call(token, 'POST', f'/channels/{args.channel}/invites',
                              {'max_age': 0, 'max_uses': 0, 'temporary': False, 'unique': True})
        code = invite.get('code', '')
        if status != 200 or invite.get('expires_at') or not CODE.fullmatch(code):
            print(f'could not make an invite: HTTP {status} {invite.get("message", "")}', file=sys.stderr)
            return 1
        print(f'new invite {code}')

    args.dir.mkdir(parents=True, exist_ok=True)
    code_file.write_text(code + '\n')    # kept even when COMMAND fails: the next run retries with this invite
    before = fragment_file.read_text() if fragment_file.exists() else None
    fragment_file.write_text(FRAGMENT.format(code=code))
    if args.on_change and subprocess.run(args.on_change, shell=True).returncode:
        fragment_file.write_text(before) if before is not None else fragment_file.unlink()
        print('the --on-change command failed: former redirect.conf restored', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
