# WebAssembly triage of the battle code (spike 0.1)

The scripts run inside the docker image `dw-wasm:triage` (Ubuntu 24.04, clang 18 with the wasm32 target, `wasm-ld` from
lld 18, python3; `Dockerfile` here). Build it once, from the repository root:

    docker build -t dw-wasm:triage tools/online/wasm_triage

Nothing is copied into it: `bootstrap.sh` mounts the scratch tree at `/w` and this folder at `/t`. The scripts need no
`-u root` (the notes about it were for installing packages by hand, which the Dockerfile now does).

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

## The online referee (phase 2.5)

The server's referee runs the game's own online loop (`battle_main.c`: `BTL_onlineRefSeed/Before/After/Result`,
compiled only under `__wasm__`) through `hw_ol_tick` in `harness_wasm.c`; `bootstrap.sh` also renames main's
`entityCheckCombatArea` (the harness picks the online box or the original) and runs `deco_rand.py` (main's sparkles
draw from the drawing stream, as the PlayStation routes them by return address). Every file goes through LLVM IR and
`mips_div.py`: a 32-bit division or remainder by a value that is not a non-zero constant calls `__mips_sdiv`
(`stubs_wasm.c`), which gives what the R3000 gives on a zero divisor or INT_MIN / -1 instead of a wasm trap (screen
138's Yanmamon divides by zero at tick 30). One start state per arena:

    gen_libgte_tables.py build/decomp-int/asm/us/main        # gen/*.h, once (git-ignored, from the disc)
    bootstrap.sh build/decomp-dev SCRATCH                     # b2.wasm, b.map
    online_battle.py pair DISC --exe EXE --out RUN --clients A --match M.hex --ram0   # RUN/A/ram0.bin at tick 0
    snapshot_symbols.py EXE.elf RUN/A/ram0.bin SCRATCH/ref/syms.json
    node online_image.mjs SCRATCH RUN/A/ram0.bin DIR/b2p       # DIR/b2p.wasm, DIR/b2p.img

`DIR/b2p.img` copied as `start.img` is what `go test ./referee -run TestOnlineFightIsTheGames` (DW_REFEREE_DIR=DIR,
DW_REFEREE_RUN=RUN/A), `TestLoopFight` and `TestMatchOverWebSocket` read; for `online-server -referee-dir DIR` it is
named `arena-HASH.img`, HASH the FNV-1a (hex, 8 digits) of bytes +15..+101 of M.hex.

A kit: the same image named `kit-KEY.img` serves every fight with the same screen, species and techniques (KEY the
FNV-1a of the screen and, per fighter, its species and four technique bytes: `referee.KitKey`). The server uses
`arena-HASH.img` when it has one, else the kit, and sets the fight up on it (`Fight.Setup`: the match frame in the
mailbox, then `BTL_onlineRefSetup` puts this match's places, stats, commands and arena box on the kit's tick 0). The
test does the same with `DW_REFEREE_SETUP=1`; a pair run made with `--match` was hosted with the pair tool's `--seed`,
not the frame's, so give it as `DW_REFEREE_SEED=0x1234567`. `DW_REFEREE_DUMP=FILE` writes the referee's tick 0 image
when tick 0 differs.

## Running the module in Go (wazero)
`PATCH=/tmp/wasm-triage/b2p NOSTUB=1 node run/run_tick.mjs OUT.ram LINE N` also writes `b2p.wasm` (the module with the
function-table entries and the 554 signature adapters appended, because wazero cannot grow a table from the host) and
`b2p.img` (the rewritten RAM as 4 KB page records). `wazero_bench/` loads both: `go mod tidy && go build`, then
`./wz tick 400 GAMES` runs GAMES fights in parallel and prints the tick the fight ends and the time per tick;
`./wz 1000` is the memory benchmark. Phase 1 should put the table entries and adapters in the C source instead.
