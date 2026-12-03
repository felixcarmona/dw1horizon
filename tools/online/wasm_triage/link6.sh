#!/bin/sh
# Link attempt used in pass 4. Runs inside docker image dw-wasm:triage (clang 18 + wasm-ld, see README.md).
# Mounts: /tmp/wasm-triage -> /w ; objects in /w/out5 (71 .o from run5.sh) + libgte_c.o + libc_stub.o.
cd /w/out5
/usr/lib/llvm-18/bin/wasm-ld --error-limit=0 --no-entry --gc-sections --export=BTL_battleTickFrame \
 --global-base=2147483648 --initial-memory=2155872256 --max-memory=2155872256 -z stack-size=65536 \
 -o /w/b.wasm $(ls *.o | grep -v -E "_psstart|file_table_jp|_jp|_eu|_trial|_bombom|_rev1|chinese") > /w/link6.log 2>&1
grep "undefined symbol" /w/link6.log | sed "s/.*undefined symbol: //" | sort -u > /w/reach_un.txt
