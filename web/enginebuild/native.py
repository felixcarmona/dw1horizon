#!/usr/bin/env python3
"""The web engine's C module: tools/native (dwnative.c and CORE-MATH) built for the Pyodide the engine vendors, and
checked against the Python functions it replaces in that Pyodide before web/build-engine.sh ships it
(build_engine.py --native).

  python3 web/enginebuild/native.py --pyodide PYODIDE_DIR --cache DIR --out DIR [--random N]

The first time, into --cache: the Pyodide version's cross-build environment (its Python's headers and extension suffix;
the archive's SHA-256 is pinned below) and the Emscripten SDK of the version that Pyodide was built with (emsdk, ~1.7 GB).
Then tools/native/build.py --pyodide, and native_check.mjs (node): tools/native/test_equivalence.py --random N in that
Pyodide, the module loaded from its memory file system as a worker loads it. Any difference, or a module that does not
load, stops here. Prints the module's path last. Standard library only (and git, node).
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
# Pyodide version -> SHA-256 of its cross-build environment (pyodide.github.io/pyodide/api/v2/pyodide-cross-build-environments.json)
XBUILDENV = {'314.0.7': '682bc46d63b860cbc17af17531718dd741d0b9e68de598874280f06706f7d58d'}
XBUILDENV_URL = 'https://github.com/pyodide/pyodide/releases/download/{0}/xbuildenv-{0}.tar.gz'
EMSDK_URL = 'https://github.com/emscripten-core/emsdk.git'


def say(*a):
    print(*a, file=sys.stderr, flush=True)


def pyodide_info(pyodide):
    """(Pyodide version, Emscripten version) of an npm Pyodide folder."""
    version = json.load(open(os.path.join(pyodide, 'package.json')))['version']
    platform = json.load(open(os.path.join(pyodide, 'pyodide-lock.json')))['info']['platform']   # emscripten_5_0_3
    if not platform.startswith('emscripten_'):
        raise SystemExit(f'{pyodide}: unexpected platform {platform}')
    return version, platform[len('emscripten_'):].replace('_', '.')


def xbuildenv(version, cache):
    """The pyodide-root of the version's cross-build environment, downloaded and checked the first time."""
    if version not in XBUILDENV:
        raise SystemExit(f'no pinned cross-build environment for Pyodide {version}: add its SHA-256 to XBUILDENV')
    dest = os.path.join(cache, f'xbuildenv-{version}')
    if not os.path.isfile(os.path.join(dest, '.ok')):
        shutil.rmtree(dest, ignore_errors=True)
        url = XBUILDENV_URL.format(version)
        say(f'native: {url}')
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            archive = os.path.join(tmp, 'xbuildenv.tar.gz')
            with urllib.request.urlopen(url, timeout=300) as r, open(archive, 'wb') as f:
                shutil.copyfileobj(r, f)
            digest = hashlib.sha256(open(archive, 'rb').read()).hexdigest()
            if digest != XBUILDENV[version]:
                raise SystemExit(f'{url}: SHA-256 {digest}, expected {XBUILDENV[version]}')
            with tarfile.open(archive) as t:
                t.extractall(os.path.join(tmp, 'x'), filter='data')
            os.replace(os.path.join(tmp, 'x'), dest)
        open(os.path.join(dest, '.ok'), 'w').write(XBUILDENV[version] + '\n')
    roots = glob.glob(os.path.join(dest, '**', 'pyodide-root'), recursive=True)
    if len(roots) != 1:
        raise SystemExit(f'{dest}: expected one pyodide-root, found {len(roots)}')
    return roots[0]


def emcc(version, cache):
    """emcc of Emscripten `version` (emsdk in the cache, installed and activated the first time)."""
    sdk = os.path.join(cache, 'emsdk')
    if not os.path.isfile(os.path.join(sdk, 'emsdk.py')):
        shutil.rmtree(sdk, ignore_errors=True)
        subprocess.check_call(['git', 'clone', '--quiet', '--depth', '1', EMSDK_URL, sdk])
    tool = os.path.join(sdk, 'upstream', 'emscripten', 'emcc')

    def current():
        try:
            out = subprocess.run([tool, '--version'], capture_output=True, text=True, timeout=300).stdout
        except OSError:
            return None
        m = re.match(r'emcc \(.*?\) (\d+\.\d+\.\d+)', out)
        return m.group(1) if m else None
    if current() != version:
        say(f'native: Emscripten {version} (emsdk)')
        for step in ('install', 'activate'):
            subprocess.check_call([sys.executable, os.path.join(sdk, 'emsdk.py'), step, version], cwd=sdk,
                                  stdout=sys.stderr)
        if current() != version:
            raise SystemExit(f'{tool}: not Emscripten {version} after emsdk install')
    return tool


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pyodide', required=True, help='the npm Pyodide folder the engine vendors')
    ap.add_argument('--cache', required=True, help='where the toolchain is kept between runs')
    ap.add_argument('--out', required=True)
    ap.add_argument('--random', type=int, default=2000, help='random inputs per function in the check')
    a = ap.parse_args()
    pyodide = os.path.abspath(a.pyodide)
    os.makedirs(a.cache, exist_ok=True)
    version, em = pyodide_info(pyodide)
    root = xbuildenv(version, os.path.abspath(a.cache))
    cc = emcc(em, os.path.abspath(a.cache))
    out = os.path.abspath(a.out)
    shutil.rmtree(out, ignore_errors=True)
    subprocess.check_call([sys.executable, os.path.join(REPO, 'tools', 'native', 'build.py'), '--pyodide', root,
                           '--cc', cc, '--out', out], stdout=sys.stderr)
    module, = glob.glob(os.path.join(out, 'dwnative.*'))
    say(f'native: checking {os.path.basename(module)} against Python in Pyodide {version} ({a.random} random inputs)')
    r = subprocess.run(['node', os.path.join(HERE, 'native_check.mjs'), pyodide, REPO, module, '--random',
                        str(a.random)], stdout=sys.stderr)
    if r.returncode:
        raise SystemExit(f'native: {os.path.basename(module)} differs from Python in Pyodide (or does not load)')
    print(module)


if __name__ == '__main__':
    main()
