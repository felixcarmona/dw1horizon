#!/usr/bin/env python3
"""Builds the optional C module dwnative (tools/native/dwnative.c + CORE-MATH's sin, cos, atan2) next to tools/mmd.py.

  python3 tools/native/build.py [--cc CC] [--include DIR ...] [--out DIR] [--pyodide PYODIDE_ROOT]

Linux: gcc. macOS: clang, both architectures when this Python is universal2. Windows: clang (LLVM, its MSVC target:
CORE-MATH needs 128-bit integers and GCC builtins that MSVC's cl lacks), linked against this Python's libs/.
The web engine (Pyodide): --pyodide, the pyodide-root of the Pyodide version's cross-build environment, and its
Emscripten's emcc (web/enginebuild/native.py fetches both): a side module for that Pyodide's Python, whose headers and
extension suffix come from the cross-build environment.

The module is optional: without it every function runs in Python (the reference). With it, the functions it covers
give the same bits (tools/native/test_equivalence.py). Floating point: -O2 -ffp-contract=off and nothing that lets
the compiler reorder or fuse float operations. Python's headers: sysconfig's include folder, or --include (a CPython
source tree's Include/ and the folder of its configured pyconfig.h) when the system has none. Standard library only.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SOURCES = ['dwnative.c', 'coremath/sin.c', 'coremath/cos.c', 'coremath/atan2.c']
FLAGS = ['-O2', '-shared', '-ffp-contract=off', '-fno-fast-math', '-fno-strict-aliasing', '-Wall',
         '-Wno-unknown-pragmas', '-Wno-unused-function']


def platform_flags():
    """(flags before the sources, flags after them) for this system's compiler and this Python."""
    if sys.platform == 'win32':
        return ['-D_CRT_SECURE_NO_WARNINGS'], ['-L' + os.path.join(sys.base_prefix, 'libs')]
    if sys.platform == 'darwin':
        arch = ['-arch', 'arm64', '-arch', 'x86_64'] if sysconfig.get_platform().endswith('universal2') else []
        least = sysconfig.get_config_var('MACOSX_DEPLOYMENT_TARGET')     # (the oldest macOS this Python runs on)
        arch += ['-mmacosx-version-min=' + least] if least else []
        return ['-fPIC', *arch], ['-undefined', 'dynamic_lookup', '-lm']
    return ['-fPIC'], ['-lm']


# WebAssembly (Emscripten), as Pyodide's own side modules are built (pyodide-build: SIDE_MODULE=2 with only the module's
# init exported, wasm exceptions and longjmp as Pyodide's Python). WebAssembly has no floating-point exception flags:
# Emscripten's fenv.h defines no FE_INVALID/FE_INEXACT/FE_UNDERFLOW/FE_OVERFLOW, and CORE-MATH only raises, tests or
# clears them for the flags' and errno's sake (sin/cos: the invalid flag of Inf/NaN; atan2: the underflow it reports
# through errno, which is compiled out), never for a result: 0 makes those calls no-ops.
WASM_FLAGS = ['-fPIC', '-fwasm-exceptions', '-sSUPPORT_LONGJMP=wasm', '-sSIDE_MODULE=2',
              '-sEXPORTED_FUNCTIONS=_PyInit_dwnative', '-sWASM_BIGINT', '-Wno-ignored-pragmas',
              '-DFE_INVALID=0', '-DFE_INEXACT=0', '-DFE_UNDERFLOW=0', '-DFE_OVERFLOW=0']


def pyodide_target(root):
    """(include folder, extension suffix) of the Python in a Pyodide cross-build environment's pyodide-root."""
    pythons = sorted(glob.glob(os.path.join(root, 'cpython', 'installs', 'python-*')))
    if len(pythons) != 1:
        raise SystemExit(f'{root}: expected one cpython/installs/python-*, found {len(pythons)}')
    inc = glob.glob(os.path.join(pythons[0], 'include', 'python3.*'))
    data = glob.glob(os.path.join(pythons[0], 'sysconfigdata', '_sysconfigdata_*.py'))
    if len(inc) != 1 or len(data) != 1:
        raise SystemExit(f'{pythons[0]}: no single include/python3.* and sysconfigdata/_sysconfigdata_*.py')
    with open(data[0], encoding='utf-8') as f:
        suffix = re.search(r"'EXT_SUFFIX': '([^']+)'", f.read())
    if not suffix or 'emscripten' not in suffix.group(1):
        raise SystemExit(f'{data[0]}: no emscripten EXT_SUFFIX')
    return inc[0], suffix.group(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cc', default=os.environ.get('CC'), help='default: gcc on Linux, else clang; emcc for --pyodide')
    ap.add_argument('--include', action='append', default=[])
    ap.add_argument('--out', default=TOOLS)
    ap.add_argument('--extra', action='append', default=[], help='one more compiler flag (e.g. -mfma)')
    ap.add_argument('--pyodide', help='pyodide-root of a Pyodide cross-build environment: a side module for its Python')
    a = ap.parse_args()
    if a.pyodide:
        include, suffix = pyodide_target(a.pyodide)
        inc, name = a.include or [include], 'dwnative' + suffix
        cc = a.cc or 'emcc'
        # (the engine publishes the module: the headers' assert() texts name their files relative, not this machine's)
        flags = [f for f in FLAGS if f != '-shared'] + WASM_FLAGS + [
            '-ffile-prefix-map=%s=python' % inc[0], '-ffile-prefix-map=%s=native' % HERE]
        pre, post = [], []
    else:
        inc = a.include or [sysconfig.get_paths()['include']]
        name = 'dwnative' + sysconfig.get_config_var('EXT_SUFFIX')
        cc, flags = a.cc or ('gcc' if sys.platform.startswith('linux') else 'clang'), FLAGS
        pre, post = platform_flags()
    out = os.path.join(a.out, name)
    sys.path.insert(0, TOOLS)
    from derive.crmath import source_hash
    with tempfile.TemporaryDirectory() as tmp:       # (Windows' linker writes an import library and .exp beside it)
        cmd = [cc, *flags, *pre, '-DDW_SOURCE_HASH="%s"' % source_hash(TOOLS), *a.extra, *('-I' + i for i in inc),
               *(os.path.join(HERE, s) for s in SOURCES), '-o', os.path.join(tmp, name), *post]
        print(' '.join(cmd))
        subprocess.check_call(cmd)
        os.makedirs(a.out, exist_ok=True)
        shutil.copyfile(os.path.join(tmp, name), out)
    print(out)


if __name__ == '__main__':
    sys.exit(main())
