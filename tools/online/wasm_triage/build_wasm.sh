#!/bin/sh
# Pass 5 build, run inside docker image dw-wasm:triage (see README.md).
# Mounts: /w = scratch (src/ = copy of build/decomp-int/src with fix_sigs.py applied, inc/ = inline_n.h, out5/ objects),
#         /src = build/decomp-int (headers), /t = this directory.
set -e
cd /src
for f in /w/src/main/*.c /w/src/btl/*.c; do
  case $f in */model.c) continue;; esac
  n=$(echo ${f#/w/} | tr / _)
  clang --target=wasm32 -c -O0 -fwrapv -fno-strict-aliasing -fsigned-char -w -DVERSION_US -DLANGUAGE_C -std=gnu99 \
    -Wno-error=implicit-function-declaration '-DWASM_ASM(...)=((void)0)' -Ibuild/us/psx/generated -I/w/inc -I/w/gen -I/src/src \
    -Iinclude/gcc -Iinclude -Iexternal/psyq_headers/mw_lib41/include $f -o /w/out5/$n.o 2>/dev/null || echo "FAILED $f"
done
