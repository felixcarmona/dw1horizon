# WebAssembly triage of the battle code (spike 0.1)

Compiles every `src/main/*.c` and `src/btl/*.c` of a built mod tree (`build/decomp-dev`, which holds the generated
headers) to `wasm32` objects with clang 18 in a container that also has `lld`, and lists the symbols left undefined.
`inline_n.h` here replaces the GTE inline-assembly macros by calls to `wgte_*` functions (to be written bit-exact).
Flags: `-O0 -fwrapv -fno-strict-aliasing -fsigned-char -DVERSION_US -DLANGUAGE_C -std=gnu99`, include paths
`build/us/psx/generated`, this directory first, `include/gcc`, `include`, `external/psyq_headers/mw_lib41/include`.
`model.c` and `smooth_runtime.inc` need their `__asm__ volatile(` replaced by a no-op macro (render interpolation only).
Results are in `docs/handoff/online-battles-plan.md` ("Phase 0 results").

## Running a tick (step 3)

`snapshot_symbols.py ELF RAM OUT.json` lists functions/objects of the build; `link_run.sh` links everything (no gc,
`--export-all --export-table`, data at 0x80800000); `run_tick.mjs RAM LINE N` loads an emulator RAM dump (taken with
`battlecheck.py ... DUMPAT=K:FILE`), copies globals by symbol (wasm addresses from the `-Map`), rewrites pointers,
runs `hw_post` + `hw_tick` N times and compares with `ref.log`. Paths in the scripts point at the scratch folder
`/tmp/wasm-triage` (sources copied there with `fix_sigs.py`, objects in `out5/`, reference in `ref/`). Needs
`compile_one.sh` for `model.c` after `__asm__ volatile(` is replaced by `WASM_ASM(` in `smooth_runtime.inc`.
`decl3.h` is force-included for `mod_species.c` (`free3`/`malloc3` implicit declarations disagree).

## Running the module in Go (wazero)
`PATCH=/tmp/wasm-triage/b2p NOSTUB=1 node run/run_tick.mjs OUT.ram LINE N` also writes `b2p.wasm` (the module with the
function-table entries and the 554 signature adapters appended, because wazero cannot grow a table from the host) and
`b2p.img` (the rewritten RAM as 4 KB page records). `wazero_bench/` loads both: `go mod tidy && go build`, then
`./wz tick 400 GAMES` runs GAMES fights in parallel and prints the tick the fight ends and the time per tick;
`./wz 1000` is the memory benchmark. Phase 1 should put the table entries and adapters in the C source instead.
