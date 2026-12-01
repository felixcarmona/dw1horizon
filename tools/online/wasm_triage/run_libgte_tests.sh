#!/bin/sh
# Regenerates the tables (needs the decomp asm dir, see gen_libgte_tables.py) and runs both native tests.
set -e
cd "$(dirname "$0")"
python3 -I gen_libgte_tables.py "$@"  # first arg: decomp asm dir (or DW_DECOMP_ASM)
OUT=${TMPDIR:-/tmp}
cc -std=gnu99 -O1 -Wall -Wno-unused-function -o "$OUT/libgte_prop" test_libgte_c.c -lm
cc -std=gnu99 -O1 -Wall -Wno-unused-function -o "$OUT/libgte_oracle" test_libgte_asm_oracle.c
"$OUT/libgte_prop"
"$OUT/libgte_oracle"
