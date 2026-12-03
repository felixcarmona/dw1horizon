#!/usr/bin/env python3
"""Is the online referee package the server runs made from the battle code of this source?

The game's battle stamp is a CRC (`cksum`) of every C source and header of the patched decompilation tree
(`find src include -name '*.[ch]' | LC_ALL=C sort | xargs cat | cksum`, the Makefile's online_stamp.h). The server's
installed package (`manifest.json`) carries the stamp of the build it was made from, and a game with another stamp has
every online fight ended at once (reason 4). When battle code changes, the package must be rebuilt, installed and the
server restarted; this script is the check that catches a forgotten one.

  tools/online/check_deploy.py                       HEAD's sources against ~/online/referee/manifest.json
  tools/online/check_deploy.py --ref v0.0.13         a tag or commit's sources (read with git, no checkout)
  tools/online/check_deploy.py --tree build/decomp-dev     an already patched tree (what a build used)
  tools/online/check_deploy.py --stamp 79229001      an expected stamp you already know
  ... --url http://127.0.0.1:8300/status             also the RUNNING server (its /status; loopback only)
  ... --version 0.0.13                               also its minimum version (a tag in --ref gives it)

Exit 0: all given deployments match; 1: a mismatch (the message says what to do); 2: could not compute or read.
The sources of a ref are the pinned decomp submodule's src/ and include/ plus the series in mods/patches applied with
`git apply` in a temporary folder: nothing in any checkout is touched. A change that only the build's generators make
to src/ (fonts, the city roster) is not seen: pass --tree to compare a built tree exactly.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = Path.home() / 'online/referee/manifest.json'
RESTART = 'battle code changed: rebuild the package (python3 -m tools.dev build / tools/online/make_kits.py), install it ' \
          '(online-server -install PKG -referee-dir DIR) and restart the server'

# POSIX cksum: CRC-32 with polynomial 0x04C11DB7 (MSB first), the length appended as little-endian bytes, complemented.
_TABLE = []
for _i in range(256):
    _c = _i << 24
    for _ in range(8):
        _c = ((_c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if _c & 0x80000000 else (_c << 1) & 0xFFFFFFFF
    _TABLE.append(_c)


def cksum(data):
    c = 0
    for b in data:
        c = ((c << 8) & 0xFFFFFFFF) ^ _TABLE[(c >> 24) ^ b]
    n = len(data)
    while n:
        c = ((c << 8) & 0xFFFFFFFF) ^ _TABLE[(c >> 24) ^ (n & 0xFF)]
        n >>= 8
    return ~c & 0xFFFFFFFF


def tree_stamp(tree):
    """The battle stamp of a patched decompilation tree: the Makefile's CRC over src/ and include/'s .c and .h."""
    tree = Path(tree)
    files = sorted((str(p.relative_to(tree)) for d in ('src', 'include') if (tree / d).is_dir()
                    for p in (tree / d).rglob('*') if p.is_file() and p.suffix in ('.c', '.h')),
                   key=lambda s: s.encode())
    if not files:
        raise SystemExit(f'{tree}: no src/ or include/ with C files')
    return cksum(b''.join((tree / f).read_bytes() for f in files))


def git(*args, cwd=None, text=True, input=None):
    r = subprocess.run(['git', *args], cwd=cwd or ROOT, capture_output=True, text=text, input=input)
    if r.returncode:
        raise SystemExit(f'git {" ".join(args[:3])}: {(r.stderr if text else r.stderr.decode()).strip()}')
    return r.stdout


# Headers the build generates inside src/ from the player's disc (git-ignored, so no ref holds them) but that the stamp
# covers. They change only when the font data does; ref mode borrows them from a built tree (--seed, or the first of
# these under the main checkout) and says so.
GENERATED = ['src/main/font_compact.h']
SEEDS = ['build/decomp-int', 'build/decomp-dev']


def find_seed(seed=None):
    if seed:
        return Path(seed)
    main = Path(git('rev-parse', '--path-format=absolute', '--git-common-dir').strip()).parent
    for base in (ROOT, main):
        for s in SEEDS:
            if all((base / s / g).is_file() for g in GENERATED):
                return base / s
    return None


def ref_stamp(ref, seed=None):
    """The battle stamp of REF's sources: decomp pin's src/include with the patch series applied, in a temp folder,
    plus the generated headers borrowed from a built tree."""
    pin = git('rev-parse', f'{ref}:decomp').strip()
    common = Path(git('rev-parse', '--path-format=absolute', '--git-common-dir').strip())
    objects = common / 'modules/decomp'
    if not objects.is_dir():
        raise SystemExit(f'{objects}: the decomp submodule is not cloned; run git submodule update --init decomp')
    names = git('show', f'{ref}:mods/patches/series').splitlines()
    with tempfile.TemporaryDirectory(prefix='check-deploy-') as tmp:
        tmp = Path(tmp)
        arc = subprocess.run(['git', f'--git-dir={objects}', 'archive', pin, 'src', 'include'], capture_output=True)
        if arc.returncode:
            raise SystemExit(f'git archive {pin[:9]}: {arc.stderr.decode().strip()}')
        subprocess.run(['tar', '-x', '-C', tmp], input=arc.stdout, check=True)
        for name in names:
            patch = git('show', f'{ref}:mods/patches/{name}', text=False)
            r = subprocess.run(['git', 'apply', '--include=src/*', '--include=include/*', '--whitespace=nowarn', '-'],
                               cwd=tmp, input=patch, capture_output=True)
            if r.returncode:
                raise SystemExit(f'patch {name} does not apply: {r.stderr.decode().strip()}')
        seed = find_seed(seed)
        for g in GENERATED:
            if seed and (seed / g).is_file() and not (tmp / g).exists():
                (tmp / g).write_bytes((seed / g).read_bytes())
            elif not (tmp / g).exists():
                print(f'check_deploy: no built tree with {g}: the stamp may differ from the real one (--seed TREE)',
                      file=sys.stderr)
        return tree_stamp(tmp)


def manifest_stamp(path):
    try:
        return int(json.loads(Path(path).read_text())['stamp'])
    except (OSError, ValueError, KeyError) as e:
        raise SystemExit(f'{path}: cannot read the package manifest: {e}')


def live_status(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return json.load(r)
    except (OSError, ValueError) as e:
        raise SystemExit(f'{url}: cannot read the running server: {e}')


def vtuple(v):
    return tuple(int(x) for x in v.lstrip('v').split('.'))


def check(want, manifest=None, status=None, version=None):
    """Problems (list of strings) of the deployed package/server against the expected stamp and release version."""
    bad = []
    if manifest is not None and manifest != want:
        bad.append(f'installed package has battle stamp {manifest}, the sources {want}: {RESTART}')
    if status is not None:
        if int(status.get('stamp', -1)) != want:
            bad.append(f'the running server has battle stamp {status.get("stamp")}, the sources {want}: '
                       f'{RESTART} (a restart is needed even when the package is already installed)')
        mv = status.get('min_version') or ''
        if version and (not mv or vtuple(mv) < vtuple(version)):
            bad.append(f'the server accepts versions from {mv or "any"} but {version} is the release: '
                       f'echo {version} > ~/online/min-version (read again within seconds, no restart; DEPLOY.md)')
    return bad


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--ref', help='git ref whose sources to stamp (default HEAD)')
    g.add_argument('--tree', type=Path, help='a patched decomp tree (src/ and include/)')
    g.add_argument('--stamp', type=int, help='the expected stamp')
    p.add_argument('--manifest', type=Path, default=DEFAULT_MANIFEST, help='installed package manifest (default %(default)s)')
    p.add_argument('--no-manifest', action='store_true', help='do not read the manifest file')
    p.add_argument('--url', help='the running server\'s /status (http://127.0.0.1:8300/status)')
    p.add_argument('--version', help='release version the server must accept (default: from a vX.Y.Z --ref)')
    p.add_argument('--seed', type=Path, help='built decomp tree to borrow generated headers from (font_compact.h)')
    p.add_argument('--repo', type=Path, help='the repository whose ref to read (default: the one this script is in); only read')
    p.add_argument('--stamp-only', action='store_true', help='print the expected stamp and nothing else (scripts)')
    p.add_argument('-q', '--quiet', action='store_true')
    a = p.parse_args(argv)
    global ROOT
    if a.repo:
        ROOT = a.repo.resolve()
    try:
        if a.stamp is not None:
            want, src = a.stamp, 'given'
        elif a.tree:
            want, src = tree_stamp(a.tree), str(a.tree)
        else:
            ref = a.ref or 'HEAD'
            want, src = ref_stamp(ref, a.seed), ref
            if not a.version and re.fullmatch(r'v\d+\.\d+\.\d+', ref):
                a.version = ref
        manifest = None if a.no_manifest or a.stamp_only else manifest_stamp(a.manifest)
        status = live_status(a.url) if a.url else None
    except SystemExit as e:
        print(f'check_deploy: {e}', file=sys.stderr)
        return 2
    if a.stamp_only:
        print(want)
        return 0
    bad = check(want, manifest, status, a.version)
    if bad:
        print(f'DEPLOY CHECK FAILED (sources {src}: stamp {want})', file=sys.stderr)
        for b in bad:
            print(f' - {b}', file=sys.stderr)
        return 1
    if not a.quiet:
        print(f'deploy ok: battle stamp {want} ({src})' + (f', minimum version covers {a.version}' if a.version and status else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
