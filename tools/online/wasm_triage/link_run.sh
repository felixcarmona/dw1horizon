cd /w/out5
/usr/lib/llvm-18/bin/wasm-ld --no-entry --no-gc-sections --export-all --export-table --growable-table --allow-undefined --global-base=2155872256 --initial-memory=2181038080 -z stack-size=262144 -Map=/w/b.map -o /w/b2.wasm $(ls *.o | grep -v -E "_psstart|file_table_jp|_jp|_eu|_trial|_bombom|_rev1|chinese") 2>&1 | grep -A2 "error"
