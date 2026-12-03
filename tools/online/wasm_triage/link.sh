cd /out
wasm-ld-18 --no-entry --export-all --allow-undefined --unresolved-symbols=ignore-all -o /out/battle.wasm /out/*.o 2>&1 | head -20 || true
