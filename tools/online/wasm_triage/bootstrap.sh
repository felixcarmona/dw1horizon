#!/bin/sh
# Rebuilds the whole scratch tree and b2.wasm. Usage: bootstrap.sh DECOMP_DEV_TREE SCRATCH
#   DECOMP_DEV_TREE: a built mod tree (build/decomp-dev of a worktree) of the same commit as the reference exe.
#   SCRATCH: empty/new directory (e.g. /tmp/wasm-triage); everything here is regenerable. Needs docker image dw-wasm:triage.
set -e
D=$(cd "$1" && pwd); S=$2; T=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$S/ref/decomp-dev" "$S/ll" "$S/src" "$S/inc" "$S/gen" "$S/out5" "$S/shim"
cp -r "$D/include" "$D/external" "$S/ref/decomp-dev/"
mkdir -p "$S/ref/decomp-dev/build/us/psx" && cp -r "$D/build/us/psx/generated" "$S/ref/decomp-dev/build/us/psx/"
cp -r "$D/src" "$S/ref/decomp-dev/"
cp -r "$D/src/." "$S/src/"
python3 "$T/fix_sigs.py" "$S/src"
# decomp quirk: these functions end in a call and return its value only through the MIPS v0 register
sed -i -e 's/^void BTL_runEFESlotScript(int32_t/int32_t BTL_runEFESlotScript(int32_t/' -e 's/^\tBTL_runEFEScript((int32_t)EFE_DATA_PTR\[idx\].startScript);/\treturn BTL_runEFEScript((int32_t)EFE_DATA_PTR[idx].startScript);/' -e 's/^\tBTL_runEFESlotScript(i);/\treturn BTL_runEFESlotScript(i);/' "$S/src/btl/battle_effect.c"
sed -i 's/__asm__ volatile *(/WASM_ASM(/' "$S/src/main/smooth_runtime.inc"
# the online fight (the referee): main's combat area is chosen by the harness (the PlayStation patches its code), and
# main's sparkles draw from the drawing stream (the PlayStation routes them by return address)
sed -i 's/^int32_t entityCheckCombatArea(Entity \*entity, VECTOR \*target, int32_t w,$/int32_t entityCheckCombatArea_psx(Entity *entity, VECTOR *target, int32_t w,/' "$S/src/main/map.c"
grep -q '^int32_t entityCheckCombatArea_psx(' "$S/src/main/map.c"
python3 "$T/deco_rand.py" "$S/src"
cp "$T/inline_n.h" "$T/decl3.h" "$S/inc/"
cp "$T"/gen/*.h "$S/gen/"; cp "$D"/build/us/psx/generated/*.h "$S/gen/" 2>/dev/null || true
printf '#include <stddef.h>\n#include <stdint.h>\nvoid *memcpy(void*,const void*,size_t);void *memset(void*,int,size_t);size_t strlen(const char*);int memcmp(const void*,const void*,size_t);\n' > "$S/shim/string.h"
cp "$T"/*.c "$T"/*.mjs "$S/" 2>/dev/null; mkdir -p "$S/run"; cp "$T"/*.mjs "$S/run/"
cat > "$S/inner.sh" <<'EOF'
cd /w/ref/decomp-dev
F="-O0 -fwrapv -fno-strict-aliasing -fsigned-char -w -DVERSION_US -DLANGUAGE_C -std=gnu99 -Wno-int-conversion -Wno-error=implicit-function-declaration -DWASM_ASM(...)=((void)0) -Ibuild/us/psx/generated -I/w/inc -I/w/gen -Iinclude/gcc -Iinclude -Iexternal/psyq_headers/mw_lib41/include"
# the fight dressed in the match's Digimon (online_dress.c) is linked into the module as it is
for f in /w/src/main/*.c /w/src/btl/*.c /w/src/dget/online_dress.c; do
  # mod_lab.c is the lab/cheats menu: no battle code, and clang rejects its late prototypes (learnMove, setDigimonRaised)
  case $f in */font.c|*/mod_lab.c|*_jp*|*_eu*|*_trial*|*_bombom*|*_rev1*|*chinese*|*_psstart*) continue;; esac
  n=$(echo ${f#/w/} | tr / _); X=""; case $f in */mod_species.c) X="-include /w/inc/decl3.h";; esac
  # the R3000's division (mips_div.py): through IR, every division by a variable calls __mips_* (stubs_wasm.c)
  { clang --target=wasm32 -S -emit-llvm $F $X $f -o /w/ll/$n.ll 2>/dev/null && python3 /t/mips_div.py /w/ll/$n.ll &&
    clang --target=wasm32 -c -w /w/ll/$n.ll -o /w/out5/$n.o; } || echo "FAILED $f"
done
for f in libgte_c libc_stub; do clang --target=wasm32 -c $F -I/w/shim /t/$f.c -o /w/out5/$f.o; done
for f in stubs_wasm harness_wasm; do clang --target=wasm32 -c $F /t/$f.c -o /w/out5/$f.o; done
cd /w/out5
/usr/lib/llvm-18/bin/wasm-ld --no-entry --wrap=renderFXParticle --wrap=BTL_stopEFESubEffect --wrap=BTL_removeMoveEffect --wrap=modPresent --no-gc-sections --export-all --export-table --growable-table --allow-undefined --global-base=2155872256 --initial-memory=2181038080 -z stack-size=262144 -Map=/w/b.map -o /w/b2.wasm *.o 2>&1 | grep -A2 "error"
EOF
docker run --rm -v "$S":/w -v "$T":/t dw-wasm:triage sh /w/inner.sh
ls -la "$S/b2.wasm"
