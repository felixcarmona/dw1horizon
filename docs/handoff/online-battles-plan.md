# Online battles: plan

Status: plan, written 2026-12-01. Nothing is implemented. Phase 0 decides two open choices before any game change.

## Goal

Battles between players over the internet in Horizon Play, on a base that later carries 2 vs 2, raids of many players
against a boss, rule sets (items allowed or not) and features with no live opponent (rankings, a shared boss, fights
against another player's team run by the AI). The first mode is 1 vs 1.

## Decisions taken

- **Messages, not shared pads.** The game talks to the player program, the player program talks to a server. Each
  player stays in their own game, language and save.
- **The server decides.** No player's machine is the master. The server keeps the tick clock, orders every command and
  owns the result.
- **Server in Go**, light: no emulator runs on it.
- **Battle logic in C, one source** for the game and the server. The server runs it as WebAssembly (one instance per
  match).
- **The normal field battle** (map, normal battle camera, the player's current partner), not the VS arena.
- **Horizon Play only**, with 8 MB assumed. The game on an original 2 MB console is unchanged: with no player program
  answering, online entries say there is no connection.
- **The latest release is required** to go online.
- **20 logic ticks per second, drawn at 60 fps** as today. The tick rate is a field of the mode, never a constant of
  the protocol or the server.

## What the code says (read 2026-12-01)

Read in the patched tree (`battle_main.c`, `battle_effect.c`, `main/btl.c`, `battle_tick.c`, `anim.c`, `map.c`).

In favour:

- No floating point anywhere in the battle; fixed step (`VSync(3)`).
- The 60 fps work already made extra render passes leave the logic alone, and `tools/dev/fps/battlecheck.py` replays a
  battle from a state with per-tick input and compares fighters, HP, random seed and the effect engine at every tick.

Against: **the battle logic is not a separable module as written.**

| Entanglement | What it means |
|---|---|
| Every hit is queued by effect bytecode | The hit moment and place come from the effect script of each technique, run by the effect interpreter, not from a table |
| Hit positions read bone matrices | Those matrices are computed by the model renderer; a headless run needs the same skeleton maths |
| The battle area is a screen rectangle | Movement limits, fleeing and "is on screen" project through the camera; two players with different cameras get different logic |
| One random stream for logic and decoration | Particles, HUD shake and sounds gated on visibility consume the same numbers as damage and AI |
| HP and MP are applied by HUD drawing | The drain runs in render callbacks |
| Durations are clip lengths, movement is root motion | A headless run needs each species' clips, skeleton and parameters |
| Loading gates | The battle waits on effect and sound files; a cold animation can pause a clip |
| Fixed sizes | 4 fighters per battle, 10 entities; fighter 0 is hard-wired as the partner (about 250-300 globals) |

Size: about 5,000-6,000 lines of real logic across battle, effects, animation and collision, plus per-species and
per-technique data (skeletons, clips, effect scripts).

Also found:

- Horizon Play has no network library today (updates use the system `curl` on desktop and Java on Android).
- A player's disc hash depends on the base disc they own, so the version check cannot use it.

## Consequences for the design

1. **The server module is the game's battle code compiled for WebAssembly with stand-ins for the console libraries**,
   not a hand-separated clean module. Drawing, sound and disc calls become empty; the fixed-point transform routines
   get plain C versions. WebAssembly is 32-bit little-endian like the console, so structures and data files keep their
   layout. This keeps "one C source" without rewriting 5,000 lines apart from the story battle.
2. **Online battles are built from the same sources with an online flag**, as a separate overlay loaded only when
   online. The story battle keeps its behaviour and its memory budget; balance tables stay shared.
3. **What the online build changes** (needed whatever runs on the server, because two players already differ):
   - a session random generator for logic; decoration keeps the old one;
   - a match camera for logic (battle area, visibility), fixed by the room; each player draws with their own;
   - HP and MP applied in the tick, the HUD only shows them;
   - everything a match needs is loaded before tick 0; no cold loads during the match;
   - each fighter has a team and a controller (local orders, remote orders, AI); no "fighter 0 is the partner";
   - sizes (fighters, entities) are constants of the mode. 1 vs 1 and 2 vs 2 fit today's 4; raids raise them later.
4. **Version check**: game version plus a hash of the battle module and its data package, not the disc hash.
5. **Server data package**: the release build exports, for the server, the species parameters, skeletons, clips,
   effect scripts and collision grids of the online maps. It is built from the same discs as a release and stays on
   the server; it is never published.

## Pieces

```
game (overlay ONLINE)  <->  queues in RAM  <->  Horizon Play  <->  WebSocket/TLS  <->  server (Go)
                                                                                         |- rooms, identity, version gate
                                                                                         |- tick clock, order relay
                                                                                         |- referee: battle module (WebAssembly)
                                                                                         '- storage (results, rankings later)
```

- **Queues**: two small ring buffers at fixed symbols in the main executable (out and in), read and written by Horizon
  Play once per frame through the core's system RAM. Main-executable cost is the queues and a dispatcher only.
- **Messages**: commands with a reply (create room, join, upload team, fetch results), events by topic (`room/<id>`,
  `user/<id>`, `global/...`) and battle orders stamped with their tick. Binary, versioned, small.
- **Room start**: rules (mode, teams, items, time limit, map, ticks per second), seed and each fighter's data. The same
  message configures every client and the referee.
- **Orders**: a client sends an order; the server stamps it a few ticks ahead and sends it to everyone, itself
  included. A tick does not run on a client until the server has closed it.
- **Referee**: the server steps the module with the same orders. Clients send a state hash every few ticks; on a
  mismatch the server's state is sent and adopted. The result is the server's.
- **Team data**: comes from the player's save; the server checks limits (stats, techniques valid for the species).

## Phases

### Phase 0. Spikes (no change to the game ships)

| # | Question | How | Decides |
|---|---|---|---|
| 0.1 | Does the battle code run headless in WebAssembly and match the emulator tick for tick? | Build the battle with stand-ins, feed a state and the input of a `battlecheck.py` trace, compare the hashes | Whether consequence 1 holds. If it does not, the referee falls back to validating with a headless emulator, or to a hand-separated module at much higher cost |
| 0.2 | How far do two clients drift today with different cameras? | Same state and input, two camera settings, `battlecheck.py diff` | Confirms and sizes the list in consequence 3 |
| 0.3 | Can Horizon Play read and write game RAM every frame on the four platforms? | `RETRO_MEMORY_SYSTEM_RAM` on the core in use | The queue transport |
| 0.4 | Which network library for a persistent TLS connection on Windows, macOS, Linux and Android? | Build one candidate in the player's CI | Player networking |
| 0.5 | What does a match cost on the server? | Step the 0.1 module at 20 ticks per second, measure CPU and memory | Capacity, and whether live refereeing or end-of-match replay |

Output: this file updated with the results and a worst-case estimate per phase taken from them.

### Phase 1. Server and transport (no battle yet)

Go server with identity (anonymous key per install), version gate, rooms with a code, topics, a staging instance for
development builds. Player program: connection, queues, reconnect. Game: dispatcher and an entry that opens a room and
shows who joined. Test: two players (PC and Android) see each other in a room.

### Phase 2. Deterministic online battle in the game

The online overlay with the list in consequence 3, played locally first: two controllers on one machine, orders passing
through the same queue format. Test: `battlecheck.py` traces identical for two instances with different cameras,
languages and frame rates.

### Phase 3. Referee

The module and data package built by the release pipeline, loaded by the server; conformance traces recorded in the
emulator and replayed on the server in CI; hash comparison and state correction.

### Phase 4. 1 vs 1 end to end

Order relay with tick stamps, wait and resume on late orders, disconnection and surrender, time limit, result screen,
rules (items on or off). In-game entry (where and how is a design choice to make then). Tests on a real network between
PC and Android, with added latency and loss.

### Phase 5. Release

Server deployed with the cut, version gate on, monitoring, a way to close online for a broken release without a new
build.

### Later, on the same base

2 vs 2 (matchmaking and HUD), raids (larger sizes, boss as an AI fighter in its own team, drawing limits measured
first: video memory, sound memory, polygons), rankings, shared boss, AI-run teams of other players.

## Risks

- **0.1 fails or costs too much**: the stand-in build may hit console-specific code (fixed addresses, inline
  coprocessor code, BIOS calls). Known fallback above; decided at the end of phase 0, before anything else is built.
- **The online overlay drifts from the story battle**: same sources and shared balance tables limit it; conformance
  traces catch it.
- **Editing saves**: only limits can be checked while progress lives on the player's machine.
- **Every base and language must behave the same in a match**: text and names must not reach logic; covered by the
  phase 2 test.
- **Many distinct Digimon on screen** (raids): unmeasured; not needed before raids.

## Phase 0 results

### 0.1 triage: can the battle code be built for WebAssembly? (2026-12-01, first pass)

Method: the patched decomp tree of the main checkout (`build/decomp-int`, read-only snapshot; it may lag the patch
series), the build image `dw-build` (clang 18 with the `wasm32` target; no `wasm-ld`, so objects only), flags
`--target=wasm32 -c -O0 -fwrapv -fno-strict-aliasing -fsigned-char`, stub files for the headers the mod build generates
(`lang_build.h`, `font_sel.h`, `partner_mmd_max.h`, `fps.h`). 17 files of the battle path
(`btl/battle_*`, `main/btl.c`, `battle_tick`, `anim`, `map`, `map_collision`, `model`, `efe`, `math`, `utils*`, `aabb`,
`graphics`, `particle`, `rng`).

| Measured | Result |
|---|---|
| Functions left as assembly (`INCLUDE_ASM`) in the whole source tree | **none**: every game function is C |
| Files that compile as they are | 8 of 17 (`battle_setup`, `battle_tick`, `map_collision`, `efe`, `math`, `aabb`, `particle`, `rng`) |
| Failures that are not about the console | generated headers (`text/*`, `version_text.h`, the `FPS` value form), one undeclared function: build setup, no code change |
| Failures that are about the console | inline MIPS assembly: the GTE macros of `inline_n.h` (`gte_ldv0/ldv3`, `gte_rtps/rtpt`, `gte_stsxy/stsxy3`, `gte_stszotz`) and `SetRotMatrix`/`SetTransMatrix`, in `battle_main` (3 uses), `btl` (3), `utils` (3), `graphics` (2) and above all `map.c` (23, the screen projection of the battle area) |
| Fixed addresses written in the C | 3 (the heap limit before the battle overlay at `0x80052ae0`, in the effect code); the other matches are bit masks |
| SDK libraries called from the battle path | `libgte` (about 22 functions: matrix apply/rotate/compose/transpose, `RotTransPers*`, `rsin`, `rcos`), a few `libgs` (`GsSetLsMatrix`, `GsGetLs`, `GsSetProjection`), and drawing, disc and sound calls to stub (`AddPrim`, `GsSortSprite`, `LoadImage`, `DrawSync`, `Cd*`, `Pad*`). In this tree the SDK exists only as assembly, so these need C versions |

Reading: no assembly has to be decompiled, and the console-specific surface is bounded: **a bit-exact C version of the
GTE (7 operations) plus about 22 `libgte` functions**, then empty stubs. The three structural questions of the plan
(memory model, function pointers in RAM, stand-in surface) are still open: this pass compiled files one by one and did
not link, so the list of unresolved symbols and the data layout questions are the next measurement.

Still to do in 0.1: a bit-exact GTE and `libgte` in C, link with undefined symbols allowed (needs `wasm-ld`, not in the
image), the address and function-pointer layer, then the tick-for-tick comparison against `battlecheck.py`.
0.2 to 0.5 not started.

### 0.1 second pass: the whole `main/` and `btl/` of a real mod build (2026-12-01)

Same method on `build/decomp-dev` of a current worktree (real patched tree with the generated headers), clang 18
`wasm32` plus `lld` in a throwaway image. Files and the stand-in header: `tools/online/wasm_triage/`.

| Measured | Result |
|---|---|
| The 17 battle-path files | **17 of 17 compile** (with the GTE macros redirected to `wgte_*` functions, and the render interpolation file `smooth_runtime.inc`, which only draws, with its assembly removed) |
| All of `src/main` and `src/btl` | **71 of 81 compile**. The 10 that do not: boot code (`_psstart`), four Japanese file tables, `font`, `main_menu`, `mod_lab`, `mod_species` (a pointer conversion), and `vecmath` (more GTE assembly) |
| Symbols defined by those 71 files | 3,926 |
| Symbols still undefined | 384, almost all in four groups: **libgs/libgpu drawing** (about 90: `Gs*`, `Set*`, `AddPrim`, `LoadImage`...), **sound** (`Ss*`, `Spu*`), **disc and memory card** (`Cd*`, `MemCard*`), and **entry points of other overlays** (`FISH_*`, `KAR_*`, `TRN_*`, menus, shops). They are stubs, not logic |
| Undefined with logic inside | **`libgte`**: `ApplyMatrixLV/SV`, `RotMatrix*`, `TransMatrix`, `TransposeMatrix`, `ScaleMatrix`, `MulMatrix0`, `CompMatrix`, `RotTransPers*`, `rsin`, `rcos`, `ratan2`, plus the 7 GTE operations. About 25 functions. `libgs` camera calls (`GsSetLsMatrix`, `GsGetLs`, `GsGetLw`, `GsSetProjection`, `GsSetRefView2`) are also needed by the screen-based battle area |

Conclusion so far: **spike 0.1 does not hit a wall.** Nothing has to be decompiled and nothing needs an interpreter. The
stand-in surface is a bit-exact `libgte` (about 25 functions, the GTE), a few `libgs` camera functions, and stubs.

Still open in 0.1, in order:

1. Write the C `libgte` and GTE, and link the 71 objects (needs deciding what the stubs return and where each
   global lives; **the memory model and the function pointers kept in RAM have not been examined yet**).
2. Run the battle in the wasm module from a captured state and compare with `battlecheck.py` tick for tick. Until this
   passes, 0.1 is not proven, only not refuted.
3. Replace `libgte` with the real routines' behaviour where the PlayStation's rounding and saturation differ.

0.2 to 0.5 not started.

### 0.1 third pass: linking (2026-12-01)

Linked the 71 objects (without the Japanese, European and trial variants of the same files) with `wasm-ld`,
`--allow-undefined`, `--global-base=2147483648` (so data starts at `0x80000000`, the PlayStation's RAM base) and a 2 GB +
8 MB linear memory. The link accepts the layout; the Japanese variants define the same globals, so one language
variant per module (the battle code does not depend on it).

- **22 function signature mismatches** across files, plus `memcpy` (a compiler built-in declared differently). Examples:
  `renderString` (returns a value in one file, nothing in another), `addObject`, `handlePraiseScold` (no argument in one
  file, one in another), `isSoundLoaded`, `BTL_addAuraProjectile`, `getEntityScreenPos`. On the console these calls work
  because MIPS ignores the difference; **in WebAssembly a call through a mismatched type traps**. Each one has to be
  settled by reading both sides (some may be real bugs in the game); it is mechanical but it is a list of 23 to close
  before the module can run.
- **Memory model**: placing the module's data at `0x80000000` keeps every address in a RAM snapshot valid, so a captured
  state can be loaded into the module as is and pointers inside structures need no translation. Function pointers
  kept in RAM (object tick and render callbacks, the effect opcode tables) are indices into the module's function
  table, not PlayStation addresses; they are code, never compared with disc data, and a state hash must skip them.
  Only 3 addresses are written in the C (the heap limit before the battle overlay).

### 0.3 can Horizon Play read and write game RAM every frame? **Yes, already done.**

`horizon_play.c` already gets the console's RAM from the core (`RETRO_MEMORY_SYSTEM_RAM`) and talks to the game through
a mailbox in RAM: the game writes a magic word, the player finds it, reads and writes requests every frame, the game
answers (the quick saves, #842). It is the same C code on Windows, macOS, Linux and Android. The message queues are
this pattern with two ring buffers instead of one request word. Nothing to prove here.

### 0.4 network library (paper choice, untested)

The player has no TLS code: desktop updates run the system `curl`, Android uses Java. A persistent connection needs a
library in the C host. Recommendation: **libcurl with its WebSocket support, linked statically against mbedTLS**, built in
the player's CMake like SDL and zstd, so the four platforms share one stack. Fallback if its WebSocket support turns
out to be too young: HTTPS requests with long polling on the same library (the protocol messages are the same). To
verify when phase 1 starts: a build on the four CI platforms and reconnection over a mobile network.

### 0.2 and 0.5

Not started. 0.5 (server cost) needs the module running, which waits on the C `libgte` (in progress) and the 23
signature fixes.

The 23 signature mismatches, sorted (from the link log):

- **16 differ only in the return value** (a header says `void`, the definition returns an `int`): `renderString`,
  `loadMapSounds`, `loadMapSounds2`, `loadVLALL`, `isSoundLoaded`, `addObject`, `removeObject`, `removeBuffModelObject`,
  `initializeBuffModelObject`, `BTL_addBuffDiskEffect`, `BTL_addBuffRingsEffect`, `BTL_addAuraProjectile`,
  `handleSpecialEvolutions`, `modPlateRect`, `getEntityScreenPos`, `memcpy`. Harmless once the prototype is made to
  agree; the battle code calls `addObject` and `removeObject` and ignores the result.
- **7 differ in the number of arguments** and need reading: `handlePraiseScold`, `checkFishingMap`,
  `triggerSeadramonCutscene`, `setActiveAnim`, `setupMap`, `BTL_tickBattleEndText`, `BTL_initializeFinisherChargeup`.
  The last two are HUD code (drawing); `setupMap` and `setActiveAnim` are called by the script interpreter; none sits in
  the combat tick, so for the referee they can be stubs.

### Phase 0.1, fourth pass: link (2026-12-01)

- `libgte_c.c` (independent C port, 20 000 random cases per function against the real MIPS code, 0 unsupported GTE commands) compiles to wasm32 (55 symbols, 37 KB) and covers 33 of the 384 undefined symbols.
- The only hard link error left was `memcpy` called with different signatures from implicit declarations; a small libc stand-in (`libc_stub.c`: memcpy/memmove/memset/memcmp/strlen) removes it.
- With the 68 objects of main/ + btl/ (JP/EU/trial variants, `chinese`, `_psstart` out) the link now reports only **41 undefined symbols** (`link_undefined.txt`): disc/CD (7), GPU/OT drawing (about 15, to stub), SPU/pad/VSync (5), strings (4), data from the files that do not compile yet (`digimonPara`, `POSITION`, `SPECIES_RECRUITED_BITS`, `MOD_FONT`, `GsWSMATRIX*`, `GsLIGHTWSMATRIX`) and two libgs functions with real logic: **`GsGetLws`, `GsSetRefView2`** (to port next, with the same oracle test).
- Still open before 0.1 is proven: close those 41, run `BTL_battleTickFrame` in node from a captured emulator state, compare per tick with `battlecheck.py`.

### Phase 0.1, fifth pass: the tick runs in node and matches the emulator (2026-12-01)

**Result: `BTL_battleTickFrame` plus the rest of the battle loop body, compiled to wasm32 and run in node from a RAM
dump of the emulator, reproduces 37 of 37 reference ticks** (every tick until the battle ends). Per tick, compared with
`battlecheck.py`: rand seed, partner HP/MP, `BATTLE_FRAME_COUNT`, finisher progress, and the hash of all of `COMBAT_DATA`
(1 668 bytes, no pointers inside, so it is comparable). Two ticks after the dump the hash first diverged, which led to
the two loader bugs below; with them fixed it matches to the end, through the enemy fainting.

**Limits of this proof, so nobody over-reads it.** The reference is one fight (Native Forest, a Digimon of the partner's
level against ModokiBetamon whose HP is already 0), no input. The rand seed never changes in those ticks, nobody gets hit,
no technique or effect bytecode runs. So this proves the loading method, the memory model, the function-pointer
handling, the libgte port on the paths used, and the tick order; it does **not** prove damage, RNG consumption, effects
or finishers. A trace with a real exchange (and one with input) is the first thing to record in Phase 3 and, cheaply,
before it (see estimate below).

How it is run (all in `tools/online/wasm_triage/`):
1. Reference: PCSX-Redux headless (`tools/dev/emulator.py`, `EMU_ARGS="-interpreter -debugger"`, `DW_SYMS` = the exe, not
   the `.map`) with `battlecheck.py run STATE 2 0 N "NONE:2000" LOG DUMPAT=K:FILE`. It dumps the 2 MB RAM at the entry of
   `modPresent` of tick K (logic of tick K done); the run is deterministic (two runs gave identical logs). The exe and disc
   must be the same build as the harness' `src/` (a gate build; a different build gives different addresses).
2. `run_tick.mjs RAM LINE N`: instantiate `b2.wasm`, load the RAM, copy data, rewrite pointers, then `hw_post()` (rest of
   tick K after `modPresent`) and `hw_tick()` (tick K+1 up to, not including, `modPresent`), compare with reference line K+1.
3. `harness_wasm.c` is the loop body of `BTL_battleMain` (tick part only) and the BIOS `rand`; `stubs_wasm.c` the
   CD/GPU/SPU/pad stand-ins; `link_run.sh` the link; `compile_one.sh` compiles one source with the same flags.

**Memory model: the plan's "data at 0x80000000 keeps snapshot addresses valid" is only true for dynamic memory.**
wasm-ld lays out globals itself, so none of them sits at its PlayStation address. The loader therefore:
- links with `--global-base=0x80800000` and 33 MB of memory, loads the RAM image at 0x80000000 (heap blocks, the BIOS rand
  seed at 0x80008464 and every pointer to heap stay valid);
- copies each global by symbol: PSX address from the ELF symbol table (`snapshot_symbols.py`), wasm address from the
  `-Map` output (`.data.NAME` / `.bss.NAME`; the map columns are hexadecimal, a decimal-only regex silently dropped a
  third of the symbols, the first bug). 1 990 of 3 870 objects are mapped; the rest are SDK/other-overlay data the tick
  does not touch (none of them mattered in 37 ticks, but an unmapped one that does matter reads zeros: check this list
  when a trace diverges);
- rewrites, in the whole RAM image outside function code, every word that points into a mapped global (new address) or is
  the exact start of a function (a **table index**: function pointers are indices in wasm). 168 function pointers and
  1 175 data pointers were rewritten. The words are found by value, so a number that happens to look like a RAM address
  would be rewritten too: acceptable for a test, not for the real snapshot format (see Phase 2/3: the server module
  should keep these in its own layout from the start and never load a PlayStation image).
- puts every exported function into the table (`--export-all --export-table --growable-table`, `table.grow` from JS).

**Second bug: indirect calls.** The decomp declares `void f(void)` for object tick/render callbacks that the engine calls
with the instance id. On MIPS that is harmless; wasm traps with "function signature mismatch". Nine such callbacks sit in
the snapshot. The loader wraps every `()->void` function put in the table in a generated `(i32)->void` adapter. For the
product this must become a source fix (declare them with the argument), not a loader trick.

**Linking, honestly.** The earlier "0 undefined symbols" was true only under `--gc-sections` from one entry point, and so
hollow: callbacks in RAM tables are not reachable statically. The full link (nothing garbage-collected) has 206 imports
left, graphics (`Gs*`, `Set*`, `drawString`, ...: no-op in the loader), file/menu/fishing/new-game code that is not in the
tick, and a few with real logic. Closed in this pass: `GsGetLws`, `GsSetRefView2`, `GsGetLw` (+helpers) in C, tested
against the MIPS code with 20 000 random cases each; `vecmath.c` (GTE `ldlzc/stlzc`); `mod_species.c`; `model.c` (its
smooth-transition asm turned into a no-op; presentation only); the 23 incompatible signatures (`fix_sigs.py`, run on a
copy of `src/`). Five argument-count mismatches remain, none in the tick (`handlePraiseScold`, `checkFishingMap`,
`triggerSeadramonCutscene`, `setActiveAnim`, `setupMap`); `malloc3`/`free3` are a bump allocator in the loader.
Imports the tick reached in 37 ticks: `MoveImage` only (no-op). Logic-bearing imports are made to throw by name, so a
run that reaches one says which.

**Known limits of the C libgte.** `SquareRoot0` reads its table with the input as an index: a negative or >= 2^31 input
reads outside the table (the MIPS code does the same read, but of ROM-neighbour memory, so the value differs): must be
clamped or proven unreachable when a trace uses it. Everything else in libgte_c.c matched the oracle bit for bit.

**What this changes in the plan.**
- Consequence 1 holds for the paths run so far. The risk moved from "can it run" to "does it stay equal on a real
  fight" (RNG, damage, effects, finishers) and to the snapshot format.
- The module must own its memory layout. A server that loads PlayStation images and patches pointers is a test rig;
  the shipped module should be built so that state is a flat, pointer-free (or index-based) block, with `rand` and the
  heap inside it. That is part of Phase 2 (online overlay), because the game must produce the same block.

**Worst-case estimate per phase** (one developer working with Claude, working days, counted from the measured pace of
this spike: steps of the size "load + compare" took about a day each, the surprises about a day each):

| Phase | Worst case | Why this number |
|---|---|---|
| 0 (remaining: 0.2 drift, 0.4 library, 0.5 cost, two more traces with a real exchange and input) | 5 days | Traces need an emulator run per scenario; 0.5 is now easy since the module runs |
| 1 Server and transport | 15 days | Four platforms for the connection (0.4 unmeasured), reconnects, the staging instance |
| 2 Deterministic battle in the game | 30 days | Largest: camera/language/fps independence of the logic (consequence 3), flat state block, fixing the callback signatures at source, N fighters instead of 4; any divergence found by the traces costs about a day each |
| 3 Referee | 15 days | Module and data package in the release pipeline, conformance traces in CI, correction |
| 4 1 vs 1 end to end | 20 days | Late orders, disconnection, rules, result screen, tests with latency and loss on PC and Android |
| 5 Release | 7 days | Deployment, version gate, kill switch, monitoring |
| Total | 92 days | Not a sum of optimistic cases: Phase 2 and 4 carry most of the risk |

### Phase 0.1, sixth pass: scratch rebuilt from a script, second trace with RNG (2026-12-01)

- The scratch folder was lost (a disassembly dump filled the disk; it is regenerable, and not to be dumped again).
  `tools/online/wasm_triage/bootstrap.sh DECOMP_DEV_TREE SCRATCH` now rebuilds everything (copy of the headers/sources,
  `fix_sigs.py`, every object with the same flags including `-fsigned-char`, link) in about 10 seconds. The reference exe
  and disc must be the same commit as the tree (here the Nov 30 gate build).
- Second reference: a wild fight started from a field state (`game_state.py trigger 1 1` + `warp 0 0`, walk to the
  Digimon, CIRCLE through the intro), dumped at tick 2 of the battle loop. **46 of 46 ticks match, from the start of the
  fight to the end of the loop**, now with the rand seed changing three times (the module's own `rand` against the
  emulator's BIOS one), the finisher gauge jumping, and the `COMBAT_DATA` hash equal on every tick. This answers half of
  the limit of the first trace (RNG consumption). Still not covered: a fight with an actual exchange of damage (in both
  references the enemy's HP column reads 0 from the first tick) and any pad input during the fight.
- Next, in order: (1) a reference with real damage and input (pick a stronger wild, feed CIRCLE from the pad schedule;
  `hw_pad` is already there), (2) 0.2, 0.4, 0.5.

### Phase 0.1, seventh pass: third trace with a fight, and what it showed (2026-12-01)

Third reference: the same battle with the enemy's HP poked to 300 (so the fight is real), 170 ticks, from a RAM dump at
tick 2. Result: 63 ticks match the emulator exactly (rand seed, partner HP/MP, frame count, finisher gauge and the
`COMBAT_DATA` hash on every tick), then the wasm run stops at the first enemy attack.

Findings that change the plan:

- **The camera is part of the combat logic (spike 0.2, answered).** `BTL_tickEnemyAI` projects the enemy with the GTE and
  `isOffScreen` decides whether it rolls `randomLimit(2)` for its charge mode. The first run diverged at tick 17: the GTE
  control registers (H, offset) are not in a RAM dump, the projection was wrong and one `rand` call went missing, which
  moves the whole stream afterwards. With `H = VIEWPORT_DISTANCE` and the offset `160 - DRAWING_OFFSET_X`,
  `120 - DRAWING_OFFSET_Y` (the centre `isOffScreen` measures from) tick 17 and the 46 after it match. So the server has to
  carry the camera (`GsWSMATRIX`, the view distance and the drawing offset) as combat state, set identically on both
  sides; "two camera settings, same input" would give two different fights, because camera position decides on-screen.
  The harness now sets H and the offset itself (`hw_gte_init`).
- **Effect scripts come from the disc.** The stop at tick 64 is `BTL_runEFEScript` indexing its 18-entry opcode table with
  a byte outside it: the effect bytecode of the attack is loaded from the disc at the start of the move (those loads are
  no-ops here) and is not in a RAM dump taken before the move. The module has to be given those files: either the server
  reads the moves' effect data (a list of files by move, from the build) or the load functions are replaced by a table
  of blobs. Not done yet; it is a Phase 1 task with a small, measurable size (the files of the attacks in use).
- **Effects and particles share the rand stream** (seen earlier with the emulator's call-site log): the particle emitters
  and `modRenderRand` consume rand in the ref. A match only stays in step if the server runs the same effect code, or the
  client separates the streams (a code change in the game, not only the build). This must be decided before Phase 1.
- **Cost per match (spike 0.5, first measure).** 63 ticks of the module take under 0.1 s of node time including the
  comparison, so about 1 ms per tick or less at -O0; at 20 ticks/s that is around 2% of one core per match, with a linear memory
  that is reserved at 2 GB per instance (the build keeps the PSX addresses, so the module's memory has to reach them) but
  committed lazily: measured in node, 20 instances that each touch 4 MB add about 5 MB of resident memory each (48 MB to
  150 MB), i.e. about 5 MB per match for that synthetic test; counting the pages a real match leaves non-zero (dump loaded, 60 ticks of the fight) gives 2.3 MB (594 pages), so 2 to 3 MB per match. The reservation is virtual address space only; the same lazy behaviour in wazero is
  not yet checked. Moving the addresses down to 0 would remove the 2 GB reservation but is not needed for the cost. An optimised build
  would be faster still. Not measured: many instances at once, and wazero (the Go runtime I would use, pure Go, no cgo)
  instead of node.
- **Network library (spike 0.4), on paper only.** Plain WebSocket over TLS (`github.com/coder/websocket`, pure Go) for the
  player to server link, one connection per player, binary frames with the protocol's own message ids. Needs no
  connection-level reliability work of our own and passes proxies; nothing was built or run for this.

Left for Phase 1, in order: effect data for the moves, the stream question above, then a trace with pad input
(`hw_pad`), which was not done.

### Phase 0.1, eighth pass: 90 ticks of a real fight match, the first hit lands 9 ticks early (2026-12-01)

Same third reference (battle with the enemy at 300 HP, 170 ticks). Four loader and harness fixes, each a finding:

- **Jump tables sit inside the text range.** The loader skipped every word in the exe's text range when rewriting function
  pointers, and the effect bytecode's opcode table (`BTL_jtbl_80073604`) lives there, so it kept raw PSX addresses and the
  first effect script trapped. Now only words outside known objects are skipped.
- **Two kinds of function pointer.** The game declares object callbacks as `void f(void)` but the engine calls them with
  the instance id; the opcode tables are called with no argument. A function in both roles needs two table entries (raw and
  with the adapter). A real build should fix the declarations instead.
- **The CD is a handful of primitives.** The game's own file queue is compiled in; `CdControl(CdlSetloc)`, `CdRead` and
  `CdReadSync` now copy the sectors from the disc image (`hw_cd_read` in the loader). Effect files were already in the
  dump in this fight (no read happened), so this is in place but not yet exercised. A server would preload them anyway.
- **HP and MP are applied by the HUD renderers.** `BTL_renderPartnerStatusBars` and `BTL_renderEnemyHPBars` drain
  `hpDamageBuffer`/`mpDamageBuffer`. The harness now calls those two after each tick (the prims they build go to the
  discarded packet area), and the partner's MP and the `COMBAT_DATA` hash match through the first attack. Running the whole
  `modPresent` (every renderer) does not work yet: it needs more GTE/GPU stand-ins than are worth building (a divide by zero
  in the dropped-item renderer). The logic needs a list of "renderers that change the fight", not the picture.

Result: from the dump at tick 2, **90 ticks match** (seed, partner HP/MP, frame count, finisher gauge and the hash on
every tick), covering the start of an attack, its particles and effect bytecode (the effect script's own `rand` calls too),
MP spending and the finisher gauge. At tick 91 the enemy's hit lands in wasm and the seed changes; in the reference the seed
changes 9 ticks later, to the same value. So the logic and the random stream are identical and only the **time of the hit**
differs. That is the dependency the plan already listed: the hit test reads bone matrices that the renderer computes
(model animation under `modPresent`), and the wasm run keeps the stale ones from the dump. Phase 1 has to run the part of
the model renderer that writes those matrices (animation + coordinate chain, no drawing) as part of the tick; this is the
last unknown of spike 0.1 and it has a clear test: the first hit must land on tick 100 of this trace (the same tick as the
reference), and the rest of the fight follows.

The `rand` finding of the sixth pass is closed in the same way: the particle and effect code that the ref runs inside the
tick (`BTL_tickParticleEmitters`, `modRenderRand` from the effect scripts) runs here too, from `tickObjects`, and
matches; what is not run is the renderers' own particles, which only matter if they call `rand`.

### Phase 0.1, ninth pass: a whole fight matches to its last tick (2026-12-01)

Two causes were behind the early hit, neither in the fight rules themselves:

- **Bone matrices.** The model renderer rebuilds every bone's world matrix (`GsGetLws`) after resetting each bone's cache
  flag (`modFlagBones`); the harness did the walk but kept the flags, so `GsGetLws` found a valid cache and recomputed
  nothing. Now `hw_post` clears the flags first, then walks the bones of the fighters. The hit lands on the reference tick.
- **A return value that only exists in a MIPS register.** `BTL_startEFE` ends with a call to `BTL_runEFESlotScript` and
  returns that call's result (the MIPS `v0`); the C source has no `return`, so wasm returned garbage and the fighter kept
  sub-effect index 48 instead of 0. When the hit tried to stop the attack effect it stopped nothing, the emitter kept
  running (3 extra `rand` calls a tick) and later it trapped out of bounds. The bootstrap now patches the two functions
  (`return` added). A scan with `-Wreturn-type` over `btl/`, `btl.c`, `model.c`, `object.c` and `efe.c` found no other case
  that matters (the other hits are the opcode handlers, whose result nobody reads, and `setEFEFlashOffset`). Phase 1 has
  to fix these in the source, and run the same scan on every file the server builds.

Also added: the pad (`hw_pad`, a schedule like `ticks_input.py`, read by the stand-in `PadRead`), the end of the fight
(`BTL_isBattleFinished` checked before each tick, as `BTL_battleMain` does), and a debugging aid (`--wrap` plus `LOG2=1` to
log calls of any function).

**Result: from the dump at tick 2, all 160 ticks of the fight match the emulator on every column (seed, partner HP/MP,
frame count, finisher gauge, `COMBAT_DATA` hash), and the wasm run reports the end of the fight on the tick where the
reference log stops advancing. The same from the dump at tick 60 (102 ticks) and at tick 20 with a pad schedule
(142 ticks).** Spike 0.1 is answered: the combat logic of the normal battle runs outside the game, from the game's own
sources, and reproduces the emulator tick for tick, rand stream included.

What this does not show, and Phase 1 must cover:

- One fight, one Digimon, one set of moves. Other effects may call `rand` from renderers that are not in `hw_post`; the
  guard is the same comparison on more fights (a list of fights is a Phase 1 test, not new research).
- The pad had no effect on logic in this fight (the AI plays both sides). Pause (`handlePause`) is the only pad read in the
  tick; online the orders come as messages, so this is not needed for the server.
- Time limit (`PSTAT_BATTLE_TIME_LIMIT`) and the timed-out exit are not run; the rest of `BTL_battleMain` (intro,
  `BTL_initializeCombat`, clean-up) is not run: the server starts from a state, not from the intro.
- Cost: still 2.3 MB of touched memory per match and about 1 ms a tick at -O0; many instances and wazero are untested.

Second fight (the earlier `battle2` state, a different opening of the same matchup: the partner against the 700 HP
enemy, which ends at the first hit of the finisher): 46 ticks match from the dump at tick 2 and the end is reported on
the tick where the reference stops. So two fights agree; both use the same two Digimon, so a different species, another
set of moves and a state taken in another place remain Phase 1 tests (each needs a new emulator state).

Three more variants of the first fight, changed in the state (the same poke on the same tick in the emulator through
`battlecheck.py`'s `POKE=` and in the harness through `POKE="N:SYM+OFF:VALUE"`): partner HP set to 600, partner HP set to
200, partner MP set to 0. Result: 158, 158 and 298 ticks match on every column, and the two fights that end do so on the
tick where the reference stops (the lower HP ends the fight 2 ticks earlier than the unchanged one, so the poke changes the
fight and the wasm follows it). This is the nearest thing to "other fights" available without playing to a new state.

### Phase 0.5, wazero cost (2026-12-01)

The combat module (`b2.wasm`, 2.2 MB, 197 imports stubbed) loaded in wazero 1.12 (compiler backend), instances
created in one process, each touching about 2.3 MB:

| instances | create + touch | resident memory |
|---|---|---|
| 10 | 79 ms | 79 MB (30 MB base) |
| 200 | 1.0 s | 1.0 GB |
| 1000 | 5.3 s | 5.0 GB |

- One-off compile 0.6 s (share the compiled module). Each instance takes about 5 ms and about 5 MB resident, linear.
  The 2 GB of linear memory is virtual only: wazero commits lazily, so 1000 instances reserve 2 TB of address space
  and only the touched pages count.
- Not measured: tick speed in wazero (needs the harness imports ported to Go; node gave about 1 ms per tick at -O0).

### Phase 0.5, tick speed in wazero (2026-12-01)

The module runs a fight in Go: the table entries (and the 554 signature adapters) are appended to the wasm binary by
`patch.mjs` because wazero cannot grow a table from the host, and the rewritten RAM goes in as page records. The second
opening (46 ticks) ends at tick 47 in Go, the same tick as in node and in the emulator.

- One game: about 175 us per tick (node: about 1 ms), so a game at 20 ticks per second uses about 0.35 % of a core.
- 16 games in parallel on 16 cores: about 530 us per tick each (first-touch page faults and instantiation included).
- 1000 games started in parallel: 4.8 s wall, 5.1 GB.
- Not done: a new fight with another species or attacks. It needs a new emulator state reached by playing, and the
  other states on the machine come from other builds and cannot be compared with this exe.

### Phase 1, first pieces (2026-12-01)

`server/online/` (own Go module, `go test -race ./...` passes): wire format, hub (identity from an install key, version
gate with a `dev` switch for staging, rooms with a 5-letter code, room-state events, leave on disconnect), WebSocket
handler and `online-server` command, and a `referee` package that runs a fight in wazero (the 46-tick fight ends where
the emulator says, twice from one module). Test: two WebSocket clients meet in a room, one disconnects and the other
sees it. Still open in Phase 1: the player side (queues in Horizon Play, reconnect), the game-side dispatcher and entry,
TLS/deploy, and the source fixes for the table and `void f(void)` adapters.

### Phase 3/4 server side (2026-12-01)

`server/online/match` and the hub's match start: the server closes ticks on its clock and broadcasts each tick's pad
words (clients never wait on each other; a late order counts from the next tick), keeps a hash history and answers a
client's mismatching hash with `TDesync`, handles surrender, leaving the room (= surrender), time limit, disconnect with
a grace period (pad reads 0, then forfeit) and reconnect with the same install key. A test plays the 46-tick fight
between two WebSocket clients with the real module as referee and gets 46 ticks and a KO.
Known gaps: the module has one pad (fighter 0's), `Winner()` is a draw until the module reports who is ahead, the hash
covers module memory while clients will hash their own combat state (the two must be defined together with the game
overlay), and state correction after a desync is not built (needs the flat state block of Phase 2).

### Phase 1 player side: the queues (2026-12-01)

`tools/player/online_queue.{h,c}` define the mailbox the game keeps in RAM (magic "HZON") with two byte rings of
frames (game to host, host to game), one writer and one reader each, freestanding so the same file builds into the game.
The host side finds the mailbox, never trusts the game's indices, and `oq_pump` moves frames between the rings and a
transport (two callbacks) without losing a frame the transport refused. `test_online_queue.c` (ASan/UBSan, run line in
its first comment) covers wrap-around, fullness, a damaged ring, find and the pump.

Not done, and why:
- The real transport (libcurl WebSocket + mbedTLS in the player's CMake): the machine has no libcurl headers and the four
  platform builds cannot be tried here. The callback shape is what it must fill.
- The game side (dispatcher in the main exe, the online overlay, determinism independent of camera, language and frame
  rate, the flat state block, one pad per fighter in the module): Phase 2 is the largest risk and needs emulator traces
  per change; the main executable's byte and heap budget is nearly spent, so the dispatcher needs a measured place first.
- Phase 5 (deploy, version gate on, kill switch): the server has the version gate and `-allow-dev` for staging; TLS is
  `-cert/-key` or a proxy in front.

## Phase 2 results

### 2.1 the mailbox and the game side (2026-12-02)

Patch `Online-battles-a-field-fight-in-lockstep-with-the-se.patch` (game) and `include/dw/online.h`:
- The mailbox (`tools/player/online_queue.h` layout, 2076 B) sits at the fixed address 0x80700000, in the extra RAM of an
  8 MB machine. Nothing in the game touches it unless the RAM probe found 8 MB (`MOD_COLD_CACHE_TYPE >= 0`; with 2 MB the
  address mirrors low RAM), so a 2 MB PlayStation is unchanged: no online, nothing written.
- The host writes the header (magic, version, zero heads and tails), not the game: the first try wrote it from the
  title's notice code, and EVL grew past a sector into FISH (`EVL overlay (in whole sectors) overlaps FISH`). The host
  is the side that knows it gave the machine 8 MB, so this is also the right owner. Consequence for Horizon Play: write
  the header at 0x700000 of the 8 MB RAM instead of `oq_find`ing one.
- Everything else is battle-overlay code and bss: BTL_onlineStart (a TMatchStart in the in ring arms the next one
  against one field battle; me, fighters, tps, seed), BTL_onlineBegin (srand with the server's seed through the BIOS A0
  0x30 call, since `rand` is the BIOS's; hash of tick 0), BTL_onlineWaitTick (lockstep: the loop runs a tick only once
  its TTick is in; stale ticks are skipped; the real pad goes out as TOrder when it changes), BTL_onlineRemote (fighter 1
  takes the other fighter's pad word instead of BTL_tickEnemyAI: TRIANGLE/CIRCLE/CROSS techniques 1-3, SQUARE the
  finisher when the gauge is full) and BTL_onlineHash (THash after each tick: FNV-1a over `CombatData` without the HP
  bars' draw cache, as battlecheck.py, and each fighter's stats, position, rotation and animation frame). The tamer's
  pad is the tick's pad word, never the real pad (START and TRIANGLE masked: no pause, no item menu online).
- Exits: a TResult, or no host link for 600 refreshes (10 s), hands the fight back to the AI and the real pad.

Cost, measured on the full 8-language build: `main_BSS_END` 0x801c15b8 before and after, heap 239936 B before and
after (tightest screen 207, margin 13712 B, unchanged): **0 bytes of heap**. The battle overlay grows 2040 B
(`btl_END` 0x8007b0ac to 0x8007b8a4; 6200 B left under STD's end 0x8007D0DC).

### 2.2 the emulator host, and determinism (2026-12-02)

`tools/dev/playtest/online_host.lua` plays the server inside PCSX-Redux (8 MB): header, TMatchStart, one TTick per tick
from two pad schedules (the tamer moving the command cursor, confirming and asking for the finisher; the remote fighter
cycling its three techniques and the finisher), a few ticks ahead of the game or in bursts. `online_battle.py run`
walks a native-Agumon card into the forest's wild Digimon, saves the state when the game has sent tick 0's hash, then
runs the same fight from that state in variants and writes each variant's THash list. `online_battle.py diff` compares
two.

Result (seed 0x1234567): the fight ends in 1009 ticks with the partner winning, and every variant's
1009 hashes are identical to the base run, line by line:
- stall: ticks held 5 s at tick ~100; `BATTLE_FRAME_COUNT` did not move (lockstep holds);
- jitter: ticks in bursts of up to 12 ahead;
- lang: `MOD_LANG` poked to the next language;
- camera: `MOD_CAM_CFG` poked so the scroll frames the pair; the drawing offset mid-fight was (328, 320) against
  (342, 320) in the base run, so the camera really differed;
- fast: battle speed x2 on (identical only after the fix below).
- idle (remote pads all 0 for 600 ticks): the partner's HP stayed 1500/1500 (830 at the end of the base run), so
  fighter 1 obeys the pad and not the AI; then a TResult handed the fight to the AI, which finished it.
- unlink (host link dropped and ticks stopped at tick ~116): the game went offline 11 s later and the AI finished.
- press (the real pad pressed 44 times during the fight: CROSS, TRIANGLE, START, R2, CIRCLE, SQUARE, R1, LEFT): 84
  TOrder frames went out and the hashes are identical to base: the real pad does not reach an online fight.
- `online_battle.py offline` (same walk-in, no host, 2 MB): the AI fights (partner 1343/1500) and the partner wins; the
  battle overlay's bss is inside BTL_REL.BIN, so the online state is zero on every overlay load.

The lang variant pokes `MOD_LANG` at runtime in the English executable; a build of another language (exe-es, ...)
differs at compile time in text and overlay layout and was not compared. The runs used the build of the patch series
as committed in 9541ff60c (built from the working tree just before that commit).

Failed and fixed: at battle speed x2 the hashes differed from tick 46 (x2 renders ticks in pairs, the second one
thrown away, and counts a finisher press twice). Patch `Online-battles-an-online-fight-is-held-at-battle-spe.patch`
holds an online fight at x1, as the item menu does; the server sets the pace anyway (+32 B in the overlay, 0 heap).

### 2.3 what is not proven, and what is left

- **Two clients.** The variants run one machine against a scripted server. Between two real clients, client B is the
  wild Digimon's side only in the server's terms: in B's game B's Digimon is fighter 0. Hashes are then mirrored by
  fighter order, and the battle itself is asymmetric (the partner has a tamer, fighter 1 has the AI's stats and place).
  Phase 4 needs a symmetric start (both Digimon as data from the server, fixed start positions) and a hash in server
  order.
- **Known sources of divergence not exercised here** (read in the code, not measured): the enemy AI's `isOffScreen`
  depends on the camera (online fighter 1 skips that AI, but the partner's AI may read similar tests); the combat area
  bounds are in screen space (`COMBAT_AREA_X = MOD_SCREEN_HALF - DRAWING_OFFSET_X`, `hasMovedOutsideCombatArea` in
  map.c), so wide view (Horizon Play only) or a different scroll could change where a fighter is stopped; the camera
  variant above did not hit that bound. CONFIRM's button follows each client's controls option, so the server's pad
  words must be in one layout (the host sent CIRCLE because the test card uses it). `rand` is the BIOS's: Horizon Play
  runs OpenBIOS, whose `rand` must be checked to be the same LCG before two clients on different BIOSes can agree.
- **Fight start.** The fight's start depends on how the player walked in (where both stood, the wild Digimon's
  state); only runs from one saved start were compared (two runs on two builds, each from its own walk-in, ended on
  different hashes, de75d1cc and 294735ef, as expected). A real match needs the start state set by the match, not by
  the field.
- **Remote fighter's movement**: online fighter 1 only picks techniques; its approach is what the queued move does.
  With no orders it stands, and a fight between two passive players does not end: the server's time limit must end it.
- Horizon Play: write the header at 0x700000, set and clear the host-link flag, run `oq_pump` against the real
  WebSocket transport: done, see "Phase 1 player link" below.
- Not tried: the tick rate. The game ran 20 ticks a second at x1 (3 refreshes a tick); the server's `tps` is read but
  not used by the game. (The server honours `-tps` end to end since 2026-12-02: its clock, `TMatchStart`, the
  disconnect grace and the time limit in ticks; measured at 10 and 50 ticks a second.)

### 2.4 two clients, a symmetric start (2026-12-02)

Patch `Online-battles-a-symmetric-start-the-session-s-rand-.patch` (battle overlay only).

**TMatchStart v2** (type 70, 101 bytes, big-endian like every frame): `[1, 70, reqid u16]`, me u8 (+4: which fighter
this client's pad drives), fighters u8 (+5, = 2), tps u8 (+6), seed u32 (+7), tick limit u32 (+11, 0 = none), screen
u16 (+15: the map the fight is on), arena half sizes x, z u16 (+17, +19), then two 40-byte fighter records from +21:
species u16, x/y/z s32, off/def/speed/brain/hp/mp/currentHP/currentMP s16 (+14..+28), moves[4] u8 (+30), movesPrio[4]
u8 (+34), discipline u8 (+38), team u8 (+39). The game takes the match only when the screen and both species are the
loaded ones (older or other frames are dropped). Fighter i obeys pad word i of every TTick on every client: the server
order, never "mine and theirs".

**TEnd** (type 9, game to server): tick u32, winner u8 (0/1, 255 a draw), reason u8: 0 KO, 1 surrender (a TResult
from the server), 2 disconnect (10 s without the host link), 3 the tick limit. At the limit the higher share of HP
left (current HP minus the pending damage, per mille of max HP) wins; equal shares are a draw.

**The canonical combat state.** After each tick the game writes an image of 1800 bytes at 0x80710000 + (tick & 63) *
0x800 (extra RAM, the last 64 ticks, for the server or a debugger to read) and sends THash(tick, FNV-1a 32 of the
image). All little-endian, the game's own layout:
- `CombatData`, 1668 bytes, with the four `PlayerDataSub.pos` (HP bars' screen places) zeroed;
- per fighter (0 then 1), 60 bytes: `Stats` 32 (vabId at +28 zeroed), location 16 (x, y, z, pad), rotation 6 + 2 zero
  bytes, animFrame 2, frameCount 2 (fighter 0's location at 1700, fighter 1's at 1760);
- `BATTLE_FRAME_COUNT` 4 (1788), the session's logic rng 4 (1792), tick 4 (1796).

`server/online/referee/hash.go` (`StateHash`) is the same function; its test hashed an image dumped from the game and got
the game's own THash (0x98f4b969, tick 0). The referee (wasm build) must write the same bytes from its own state; `CombatData`, `FighterData`,
`PlayerData`, `PlayerDataSub` and `Stats` hold no pointers (checked in include/dw), so nothing in the image depends on
where the structs sit in memory. Not yet run: the referee writing an image.

**What was made the same on every client** (each a measured or read source of divergence):
- *Set-up order*: the match's stats and options go in before `BTL_initializeCombat`, which derives finisher goals,
  buffs and the HARD scaling from them. First try put them after it: tick 0 differed in fighter 1's finisherGoal and
  buff timers (client B has HARD on).
- *Per-client options set aside*: the partner's condition (sick) and discipline (the match's), difficulty and the late
  normal-attack HP setting are replaced for the fight and given back at its end (checked: B's 64/5/2 are back).
- *rand*: main's `rand` (a BIOS A0 0x2F stub) is patched for the fight to jump to the session's LCG (the BIOS's
  formula on the match seed); drawing (`modPresent`) and main's sparkles around a Digimon (efe.c, which only pick a
  bone and a sprite, and whose number follows the length of each client's intro) draw from a second stream. The stub
  is restored at the end (checked: first word 0x240a00a0 after the fight). Proof that no BIOS rand is left: a
  breakpoint on the BIOS's A0 entry counts calls while the stub is patched: 0 on both clients, through the whole fight;
  outside it the same breakpoint counts about 2 300 (field and intro), so it works. Client B also starts with another
  BIOS seed.
- *Combat area*: `entityCheckCombatArea` (screen-space bounds from `MOD_SCREEN_HALF` and the scroll) is patched to a
  box in the world around the two start places (the match's half sizes): wide view and the camera no longer move it.
- *AI off-screen test*: read in the code, not measured on its own: the battle's only `isOffScreen` call is in
  `BTL_tickEnemyAI`, after the point where an online fighter takes its pad and skips the rest; the partner's AI has
  none. The camera variant of the pair (above) is the measurement that covers it.
- *Controls/confirm*: no pad reaches the fight's menus (`POLLED_INPUT` is 0 online); the fighters read only their pad
  words, which are in one fixed layout (TRIANGLE/CIRCLE/CROSS techniques 1-3, SQUARE the finisher).
- *The intro*: its length, the quick start and the walk-in differ by client; at its end both fighters are put on the
  match's places, facing each other, idle, `BATTLE_FRAME_COUNT` = 1, then tick 0 is hashed.

**Measured** (`online_battle.py pair`, PCSX-Redux 8 MB, the `--w` build of this patch): client A = English, quick start,
default options; client B = language 1, no quick start, condition sick, discipline 5, HARD, swapped buttons, another
camera (`MOD_CAM_CFG`), wide view poked (`MOD_SCREEN_W` 424), another BIOS rand seed, a different walk-in, and its real pad
pressed during the fight (CROSS, TRIANGLE, START, R2, CIRCLE, SQUARE, R1, LEFT, SELECT; the presses only landed in the
limit run below). Same match frame and tick stream for both. The two clients run one after the other on the same match file, then their THash lists are
compared.
- No tick limit: both 694 hashes identical line by line (last 693 ec9a8afe), both send `TEnd 633 winner 1 reason 0`
  (a KO). B's drawing offset was (380, 265) against A's (342, 320), so the camera really differed.
- Tick limit 400, arena half sizes 300 x 250 (small enough that the box stops a fighter: A's hashes leave the
  unbounded run's at tick 6): both 401 hashes identical, both `TEnd 400 winner 0 reason 3`. B's real pad was pressed
  19 times and sent 35 TOrders; none reached the fight.
- Both runs: BIOS rand during the fight 0 on both clients, the rand stub restored, the mailbox free after, B's
  condition, discipline and difficulty back to 64/5/2, the partner's HP back to its pre-fight 1500.
- One client against the scripted server, an earlier build of this patch (`run --variants base,idle,unlink`, earlier in this pass): idle
  pads then a TResult end `TEnd 603 winner 255 reason 1`; the host link dropped ends `TEnd 107 winner 255 reason 2`
  11 s later.

Cost: `main_BSS_END` 0x801c15b8 before and after, heap 239936 B: **0 bytes of heap**. Battle overlay +2972 B (`btl_END`
0x8007b8a4 to 0x8007c440; 3228 B left under 0x8007D0DC). A build from the committed patch series gives the same
SLUS_010.32 and BTL_REL.BIN, byte for byte, as the tested one. 2 MB offline check (`online_battle.py offline`, that
build): the AI fights and the partner wins as before (partner 1343/1500), the mailbox untouched.

Failed on the way: the set-up order (above); removing the sparkles the intro left at the start of the fight did not
help (their spawner, an EFE script, adds one every tick and their timers still differed); routing their rand by
return address did. Two B emulators run at the same time died together twice (connection reset, no crash record);
B alone runs.

**Still open:**
- Both clients must load the same two species on the same screen (the match is checked against them, not loaded from
  it): a lobby or a fixed arena screen has to make that so.
- Client B sees its own Digimon as the wild one: the HUD, the camera's tamer and the partner model are fighter 0's on
  both clients (only the pad mapping is per `me`).
- Wide view was only poked (`MOD_SCREEN_W`/`HALF`), not run in Horizon Play; OpenBIOS was not run (its rand is no
  longer called in a fight, but the intro before tick 0 still uses it); per-language executables (exe-es, ...) were not
  compared, only `MOD_LANG` in the English one.
- The pair ran the compiled executable (`--exe`), as all phase 2 runs did; the disc's own SLUS_010.32 has the
  game's tables re-encoded from JSON (8535 bytes differ) and was not run online.
- Only one screen (the forest) was tried; other screens' intros may leave other state behind.

### 2.5 two games, the real server, its referee (2026-12-02)

**Result:** two emulators, each through its own relay, played one fight through the real Go server over ws, and the
server's referee (the game's combat code in wazero) agreed with both on every tick.

| fight | ticks | A and B | referee | end (both games) | server |
|---|---|---|---|---|---|
| KO, limit 3600 | 850 | 851 hashes, identical (last `850 cd5f24ee`) | 0 desyncs | `TEnd 790 winner 0 reason 0` | `TResult` winner 0 reason 0, client ends agreeing |
| time limit 300 | 300 | 301 hashes, identical (last `300 afa8af1e`) | 0 desyncs | `TEnd 300 winner 0 reason 3` | `TResult` winner 0 reason 3, client ends agreeing |

Each fight had a new random seed from the server. In the limit fight the relays counted the pads: 32 and 45 `TOrder`s
sent, a pad held on 44 of fighter 0's ticks and 31 of fighter 1's, so both players' presses were in the fight (the
KO run was before the relay counted them).

`tools/dev/playtest/online_battle.py live` does it: `online-server -referee-dir DIR -tps 20 -time-limit`, two
PCSX-Redux instances (8 MB, the compiled executable), `online_bridge.lua` in each (the mailbox: the in and out rings
from Lua), and `server/online/cmd/online-relay` per game (ws to the server, the frames to and from the bridge through
the emulator's web server). A creates the room and sends `TStartMatch` with the fight; B joins by code; both walk to
the arena's Digimon and confirm, the game sends `TReady`, the server starts the clock, and each game is pressed with
its own buttons during the fight. The server's per-match log line ("N ticks, winner, reason, desyncs D, client ends
disagreeing E") is the referee's verdict.

What the referee needed to agree (the offline pairs of 2.4 against `go test ./referee -run TestOnlineFightIsTheGames`,
both the KO run, 693 ticks, and the limit run, 300 ticks, now identical on every tick with the same `TEnd`):
- The hash is the game's own: the module runs `BTL_battleMain`'s online loop (`BTL_onlineRef*` in `battle_main.c`,
  compiled only for the module) and writes the same 1800-byte state image as the game; the whole-memory hash is gone.
  Winner and reason come from the game's `TEnd` (the KO, or the HP share at the limit).
- `PSDCNT` (libgs' frame counter) advanced per frame in the module as `GsSwapDispBuff` does on the console. At 0, a
  bone marked dirty (flg 0) read as "cached this frame", the bones' world matrices stayed at tick 0, and the first hit
  reaction (it faces the attack from those matrices) turned the other way: the first desync, tick 77.
- The start image (`online_image.mjs`) no longer moves words inside model files unless they point into the same file:
  animation words such as 0x8012ff87 looked like pointers to globals and were moved, so an NPC's looping animation
  ended instead: the second desync, tick 206.

Bugs the live run found in the test tools (not in the game or the server): PCSX-Redux's web server answers 404 to a
request line over about 255 bytes, so the relay packs at most 200 hex digits a call; a partner that fell asleep during
the set-up never entered the fight (the set-up wakes it again after the warp).

**The start state, and what is missing to start from `TMatchStart` alone.** The referee starts from an image of a game
held at tick 0 on the same arena (`online_battle.py pair --ram0`, `snapshot_symbols.py`, `online_image.mjs`). The
server picks it by the arena bytes of `TStartMatch` (`-referee-dir DIR/arena-HASH.img`, HASH the FNV-1a of the 86
bytes; README in `tools/online/wasm_triage`, "The online referee"). That is the bridge: one image per arena (screen
and both species, their stats and positions). To build the start from the match frame alone, the module would have to
do what the game does between the field and tick 0 without a disc: load both species' models (MMD: TMD and animation
streams) and the screen's collision, the EFE effect scripts and their tables, set up the entities, `COMBAT_DATA` and
the fighters, and run the battle intro to the same state. The models and scripts are files read from the disc, and
the intro leaves state behind (2.4), so this means shipping per-species data with the server (from the player's disc
it cannot, the server has none) or one image per species pair and screen made by a tool. The image route is what
works now; an image is 2.3 MB (564 pages; 0.95 MB gzipped), and most pages are the same between pairs.

**Fighter index on screen.** On B the HUD, the camera's tamer and the partner model are still fighter 0's (2.4): only
the pad mapping follows `me`. Showing B its own Digimon means swapping which entity is the partner on the client
(model, HUD bars, camera target, the tamer beside it) while the fight state stays in fighter order; the battle overlay
has 3128 B left and every swapped path is drawing code in main. Not done in this pass; left as its own job.

**Room screens.** Not done: `--online-room new|CODE` stands in. Budget: they belong in the player (Horizon Play), not
in the game, since the player owns the network; the game only needs the fight. In the game a room screen would cost
main bytes (text, a code entry), and main has none to spare (heap rule).

**Cost on the console** (patch `Online-battles-TReady-after-tick-0-a-repeated-TMatch`): `main_BSS_END` 0x801c15b8 before
and after (8-language build), **0 bytes of heap**; battle overlay +100 B (3228 B left before, 3128 B after).

### 2.6 own fighter on screen, the version gate, kits, a second arena (2026-12-02)

**Each player sees their own Digimon.** The HUD (bars, portrait) follows `me`: on B it shows fighter 1, the fight
state stays in fighter order (patch `Online-battles-each-player-s-HUD-shows-their-own-fig`). Proof: forest pair with a
varied match (other seed, arena box 800x700, moved places, other stats, reversed technique priorities), A with `me` 0
and B with `me` 1, both on the new HUD: 148 hashes identical, both `end 87 winner 0 reason 0`. The forest limit run
(A) still ends on `300 5aa898bb`, its hash from before the change, and its B rerun is identical to A over 301 ticks.
Not done: the camera's tamer and which model the camera follows stay fighter 0's on B.

**Version gate.** The game's `TReady` carries the battle stamp, a CRC of the battle code's C sources and headers
made by the Makefile (`online_stamp.h`, the same in all 9 language trees); the module returns the same value
(`BTL_onlineStamp`, `referee.Stamp`). The server logs its referee's stamp at start and ends a match whose game sends
another (or none) at once, `TResult` 255 reason 4. `DEPLOY.md`, "Version gate". Shown live (below): the rebuilt
games sent `TReady` with stamp 2174627209 and the server with the matching module played the fight; the same run
against the module of the build before (stamp 1092708250) ended at the first `TReady`: `0 ticks, winner 255 reason 4`
to both games.

**Kits: one image for every fight with the same screen, species and techniques.** The referee no longer needs an
image of the very fight. `kit-KEY.img` (KEY = `referee.KitKey`: FNV-1a of the screen and both fighters' species and
technique bytes) is any game's tick 0 on that screen with those species; `Fight.Setup` puts the match frame in the
module's mailbox and calls `BTL_onlineRefSetup` (wasm only, `battle_main.c`), which reruns `BTL_onlineStart` (places,
stats, arena box from the frame), recomputes what `BTL_initializeCombat` takes from the stats (initial stats, buffs,
priority timer, finisher goal), the tamer's commands (`BTL_initializeCommands`, moved out of `BTL_initializeCombat`
in `battle_setup.c` for this, same code) and the starting HP. Calling all of `BTL_initializeCombat` again failed
(tick 1 trapped: "indirect call type mismatch", its re-added objects carry raw function pointers, not the module's
adapters). The server takes `arena-HASH.img` first, else the kit.

| arena (screen) | fighters | kit made from | fight checked | result |
|---|---|---|---|---|
| forest (0) | Agumon vs ModokiBetamon | the forest limit run, A | varied match (39 bytes of 86 differ), A and B | 147 ticks identical to both, same `TEnd` |
| jungle (11) | Agumon vs Aruraumon | its own limit run, A | its own run | 300 ticks identical, `end 300 winner 0 reason 3` |
| jungle (11) | Agumon vs Aruraumon | the same kit | varied match (39 bytes differ), A | 300 ticks identical, same `TEnd`; without `Setup` tick 0 differs |

So two species pairs on two arenas. The screen 11 rows ran on the disc and module before the commands refactor
(same fight code); after the rebuild only the forest was run again (its own run, the varied pair, and live below). Still not `TMatchStart` alone: one kit per screen, species pair and technique
set has to be made by a tool run (`online_battle.py pair --ram0 --screen S --species N`, then `snapshot_symbols.py`
and `online_image.mjs`), about 0.95 MB gzipped each. A whole-roster table is screens x species^2 x technique sets; the
next step would be one kit per screen with the species' files loaded by the module (2.5, "what is missing").

**Arenas tried, and what failed** (`--screen`, slot 0 must be a wild fight; candidates from each screen's `on_load`):

| screen | slot 0 | result |
|---|---|---|
| 0 forest | ModokiBetamon | works (2.4, 2.5) |
| 11 jungle | Aruraumon | works, above |
| 3 forest | Etemon | PCSX-Redux died at the encounter (Lua breakpoint exceptions, then "terminate"); again without the rand breakpoints: the walk-in reached no fight in 5 minutes (Etemon's scripted recruit walk) |
| 13 jungle | Yanmamon | a fight started but not online (the encounter before the match frame was taken, or another Digimon touched on the walk); the player ended at Jijimon's |
| 14 jungle | RedVegiemon | no encounter in 10 minutes, the clock ran |
| 15 mangrove | Betamon (partner Gabumon) | twice PCSX-Redux died at the encounter; a third run reached no encounter in 15 minutes |

The emulator deaths are the test host's, not the game's: PCSX-Redux logs "Lua Breakpoint invoker threw an exception"
for the two breakpoints on the BIOS's rand (the host counts rand calls) and then terminates in an event listener. It
happened also on client B of screen 11 twice, while A of the same fight (and every forest run) went through. With
`--no-rand-count` (new: no rand breakpoints) B of screen 11 did not die, but reached no fight in 20 minutes: its
partner is set sleepy (condition 64, a B variant) and the clock ran into the night beside Aruraumon. So on screen
11 only client A (`me` 0) is proven; the `me` 1 proof is the forest's.

**Through the real server, on a kit, at 10 ticks a second.** `online_battle.py live --tps 10` (new option) with the
varied forest match: the referee folder held only `b2p.wasm` and the forest kit `kit-d1493fe1.img` (made from another
fight's tick 0), so the server took the kit and set the fight up itself. Both games 125 hashes identical (last
`124 bc0f2663`), both `end 64 winner 0 reason 0`, server `124 ticks, winner 0 reason 0, desyncs 0, client ends
disagreeing 0`. The server logged the referee's stamp 2174627209, the game's, so the gate let it through. **Ticks per
second:** 10 works (the game waits for each `TTick`, lockstep). Above 20 the game cannot follow (it draws 3 refreshes a
tick at 60 Hz), and the hub already caps a fight with an arena at 20 (`hub.GameTPS`): the same run with `-tps 30` ran at
20 (`TMatchStart` tps 20, its time limit counted at 20), 201 hashes identical, 0 desyncs. So 20 is the maximum, and
slower clocks are fine.

**Cost on the console** (8-language build with both patches: HUD per `me` + stamp, and `BTL_initializeCommands`):
`main_BSS_END` 0x801c15b8 in all 9 trees, as before: **0 bytes of heap**. Battle overlay `btl_END` 0x8007c4a4 before
the HUD patch, 0x8007c5e4 after it (+320 B), 0x8007c618 after the commands refactor (+52 B): 2756 B left under
0x8007D0DC. The forest limit run on the rebuilt disc still ends on `300 5aa898bb`, and the 2 MB offline check
(`online_battle.py offline`, a normal wild fight on a 2 MB console) passes: battle, won, free after.

### 2.7 each player's view, live on the LAN, a handheld (2026-12-02)

**The view follows the tamer.** `BTL_onlineBegin` moves the tamer onto the arena, but the field scroll stayed where
the encounter happened, so in a live run both fighters were off screen. New patch (`Online battles: the scroll follows
the tamer onto the arena`): `BTL_olScroll` projects the tamer's old and new places through `GsWSMATRIX` and moves the
scroll by the difference, clamped as `modCamBattleStep` clamps it. The battle loads no background tiles, so the scroll
can only move inside the tile window already in VRAM (4x3 tiles of 128 px, non-wide): when the wild Digimon stands far
from the arena, the arena is only partly on screen (top of the picture in the forest). Arenas should be placed near
where their wild Digimon stands, or the window has to be loaded for the arena (not done). The battle lift
(`MOD_CAM_CFG[6]`, which frames fighter 0, the partner) is switched off for the client that plays fighter 1 and put
back at the end. Render only: the forest limit pair (A `me` 0, B `me` 1, 300 ticks) has 301 hashes identical and still
ends on `300 5aa898bb`, `end 300 winner 1 reason 3` on both.

Cost (8-language build): `main_BSS_END` 0x801c15b8 in all trees, **0 bytes of heap**; `btl_END` 0x8007c618 to
0x8007c89c (+644 B), 2112 B left under 0x8007D0DC. New stamp 2329675797; the referee and the forest kit were made again
from it (an old referee refuses the new game, reason 4, as it should).

**Live through Horizon Play.** Two PC players (Horizon Play always runs OpenBIOS, so this is also the OpenBIOS check),
resumed beside the forest's ModokiBetamon, a room made on screen by A, joined by code by B, the real server with the
referee and the kit, 10 ticks a second, 120 s limit: both `result, winner 0, reason 3`. No orders were given, so the
fighters stand and the clock ends it.

**A handheld.** The Android APK built with the online code (`build_apk.py --version X`: without it the version code
is 0 and an installed build refuses it as a downgrade) on an Android handheld as player B, over plain `ws://` on the LAN
to the server on the PC, against a PC player A: joined by code from `options.txt` (`online=`, `online_room=`), walked
in, the online fight ran, both `result, winner 0, reason 3` ("YOU LOSE - TIME LIMIT" on the handheld).
Tooling notes: a PC resume snapshot works on Android only with the Android header (version, embedded disc size) and
the core state's own title and media path rewritten to the APK's `embedded.cue` (the core refuses a state whose disc
path it cannot open); on that handheld's pad confirm is `BTN_SOUTH`.

**Keep-alive fix.** Waiting for the other player is quiet: pongs did not count as heard, so after 45 s the link was
called dead. `ows_heard_ms` (any frame, pongs included) now feeds the dead check.

**Other platforms.** The online sources cross-compiled with zig for Windows x64, macOS arm64/x64, Linux arm64 and
Android arm64 with `-Werror`, 0 warnings; `test_online_net` links on both macOS targets, Linux arm64 and Android
(Windows needs `-lws2_32 -lbcrypt`, and the test is POSIX only). CI (4a73afeec) builds them on Linux, macOS and
Windows (MSVC) and runs the C tests under ASan/UBSan. The Android build was also run (above); Windows and macOS
binaries were not run.

### 2.8 the whole arena on screen, kits for more screens, a live KO (2026-12-02)

**The arena on screen.** The tile window (the background tiles in VRAM) is now moved to the arena before the scroll
follows the tamer: its tiles are read from the screen's TFS into VRAM once, before tick 1, so both clients see the
whole arena wherever the encounter happened (027a4286e; battle overlay +1004 B, main heap 0 B).

**Kits.** Three fixes made the kit exporter (`tools/online/make_kits.py`) work beyond the forest: the partner's and the
tamer's model buffers count as model files again (a size rule had dropped them, and the Agumon kit's attack animation
read a moved word as a bone index and wrote past the momentum table, 0fd8f6db8); the combat data starts clean except
both fighters' effect slots, which the field's loader fills before or after the battle starts (a fight before this
one left fighters 2 and 3 in it, so two clients with different histories differed at tick 0, d519297ba); the state
hash leaves out the fighters' entity slots (a game with another Digimon loaded has the wild one in slot 3, the
referee's kit in 2, 3c1a05c61). `online_battle.py` gives up after 6 re-walks with no encounter (an emulator left
waiting longer dies of the Lua listener leak).

Proven end to end (both clients and the referee agree on every tick of a 300-tick match, then `end 300`):

| screen | Agumon (3) | Gabumon (17) |
|---|---|---|
| 0 Native Forest (ModokiBetamon) | yes | yes |
| 11 Tropical Jungle (Aruraumon) | yes | yes |
| 36 Great Canyon entrance (Goblimon) | yes | yes |
| 37, 41, 69, 70 | no encounter in the test host | not tried |

On 37, 41 and 70 the test host's walk ends at the same point (x -7, z 345) whatever the screen, so the warp from its save
most likely never reached those screens: a test-host limit, not shown to be a kit failure. `tools/player/online_arenas.h` lists the six
proven arenas (written by `make_kits.py`).

**A live KO.** Two Horizon Play players on this PC, through the real server, its referee and the forest kit, pressing
techniques through Horizon Play's pad path (`tools/online/live_pair.sh`): the fight ended in a KO at tick 66 with
0 desyncs, the referee agreeing on every tick. The server's match log names the first desync when there is one (tick,
fighter, the server's hash, the client's).

Cost: main heap 0 B (`main_BSS_END` unchanged); battle overlay +1152 B over 2.7.

### 2.9 the room menu in the game, the player's room screens removed (2026-12-02)

Rooms are made, joined and started from the game: Hagurumon in the Arena lobby (screen 208, and 223 after the ending by
day: 223's heap holds Hagurumon or the night's Myotismon, not both) runs the online link. Horizon Play only carries the
network and the fight.

**The lobby block.** 52 bytes at 0x80700C00, beside the mailbox (`OnlineLobby` in `tools/player/online_queue.h` and the
game's `include/dw/online.h`). The host writes its magic and the room's status every frame (`on_lobby`: linked, phase,
members, owner, code, me, winner, reason, results, the last error and an error count); the game writes a command
(create, join with a code, start, leave) and a new sequence number; the host carries each command out once and answers
with the same number. The `g_` fields are the game's scratch, never written by the host. A word the game wrote is
checked by the host like the rings' indices.

**The game side.** Routine 0x12 (`tournament_calendar`, in the DGET overlay that both lobby screens read) runs the menu
when pstat 240 has bit 0x80 set (`onlineLobbyTick` in `src/dget/dget.c`): 0 the state, 1 make a room, 2 join one (a code
entry box: up and down change a letter, left and right move, the room code's 31 letters), 3 start, 4 leave, 5 show the
room's code and members until something changes (or cancel; only while the room waits for a second tamer or for its
start, else it answers at once: a tamer who joined before the box opened would otherwise be waited for again), 6 the
result was told. It answers in pstat 240: 0 off (a 2 MB
machine, or a player with online off: the magic is not there), 1 no link, 2 in no room, 3 waiting for a second tamer, 4 a
full room of one's own, 5 a full room one joined, 6 the match is on, 7 won, 8 lost, 9 a draw, 10 refused or no answer,
11 cancelled. Cost: main heap 0 B (`main_BSS_END` unchanged, 8-language build); DGET grows and stays under the tournament
overlay's base (asserted in `config/us/main.ld`).

**The story side.** `city/arena-lobby.py` places Hagurumon (the smallest model that fits 223) and jumps to the library
script 203 (`city/online-link.py`): the menu is about 5 KB a speaker and script 168, both lobby screens' script, had
5 KB free. Its lines are in all nine languages. With a match on, Hagurumon sends the player to the Native Forest (entry
1) to walk into the wild ModokiBetamon; both players must bring the same partner, Agumon or Gabumon: the host picks the
forest arena whose fighter is the partner the game names with each room command (the lobby block's `partner`, written
by `olSend`; `lobby_arena` in `horizon_play.c`; `--online-arena` overrides it). The library's file must be in the
recipe's story sources (`tools/derive/recipes/everything.json`): a source missing there is left out of the disc, and a
jump to a section the script does not have runs nothing (the talk then repeats every frame, silently).

**Removed from Horizon Play** (ad2024cc2 and what drove it): the ONLINE card, the arena and code screens, the room line
over the game, their quick-script operations and `test_online_rooms.sh`. Kept: the network pump, `--online URL` and the
`options.txt` keys (`online`, `online_ca`), and for tests only `--online-room`, `--online-arena` and the `until:` and
`sleep:` script operations (no player sees them).

**Proven.** `test_online_net.c` plays a whole room through the lobby block against the real server (a bad code refused,
join, start, a 200-tick match with equal hashes, the same winner on both, leave). Live through the game's own menu (`tools/online/live_pair.sh`, the everything build of 2026-12-02, two Horizon
Play players on one PC against the real server and its referee): A talks to Hagurumon and makes a room, B joins it with
the code typed in the code box on the pad, A starts, both are sent to the Native Forest and walk into its ModokiBetamon,
the fight runs online (room 35SSX: 400 ticks, winner 0 by the time limit, 0 desyncs, both games' ends the same), and
back in the lobby Hagurumon tells A "You won your online battle!" and B "You lost your online battle." and marks it
seen. The referee kit has to come from the same build (its battle stamp; an older kit ends the match at once, winner 255
reason 4).

Wide view and client B (2026-12-02): the "no fight in the forest" seen once with `online_battle.py`'s client B came
from the test tool, not the game. The tool poked `MOD_SCREEN_W`/`MOD_SCREEN_HALF` to 424/212 in PCSX-Redux, which has
no wide picture (Horizon Play's core keeps all of a map's tiles in 1024 lines of VRAM; PCSX-Redux does not), a state no
game is ever in. In Horizon Play's real wide picture (848x480, width 424) the same card walks into the forest's
ModokiBetamon and the fight starts exactly as at 4:3; earlier poked runs had also fought on screens 0, 11 and 36, so
the one miss was a flake of that impossible state. The wide view is in `main` after v0.0.11, so no released player
had it either. The poke and `--no-wide` are removed; `live_pair.sh` runs client B in the real wide picture (`WIDE_B`).

### 2.10 the arena framed on both clients, fourteen arenas, stamped kits in the build, a live KO wide (2026-12-02)

**The view.** The fight's scroll now centres on the arena's middle (its centre in x and z, the fighters' mean height),
not on the tamer's spot from the encounter, and the tile window is moved around that point; the battle lift (the
camera's raise for the battle HUD) is off for both fighters online. Both clients project the same point, so A and B
frame the arena alike whoever walked into the wild Digimon (`BTL_olScroll`, `OL_VIEW_Y` 148 lines from the top). Render
only: the tick hashes did not change (pair run on the forest, 903 ticks, A, B and the referee equal). Cost: main heap
0 B (`main_BSS_END` 0x801c15b8 in all nine languages, before and after), battle overlay +72 B.

**Fourteen arenas.** `tools/online/arenas.txt` lists the arenas a build makes; proven end to end (both clients and the
referee agree on every tick) and written to `tools/player/online_arenas.h`:

| screen | Agumon (3) | Gabumon (17) |
|---|---|---|
| 0, 11, 36 (2.8) | yes | yes |
| 72, 90, 116, 128 | yes | yes |
| 12, 79, 106 | no encounter in the test host | not tried |
| 17 | the test host's warp does not load it | not tried |
| 138 | the referee's module traps at tick 49 (integer divide by zero) | not tried |

138's trap is in the referee's combat module; not chased further, it is left out of the list.

**Kit stamp.** Every kit ends with 32 bytes: `DWKIT1`, the battle stamp (`OL_STAMP`, a checksum of the decomp's
sources) and the SHA-1 of the combat module (`b2p.wasm`). `make_kits.py` writes it and removes kits of another build from
the package. The server checks every kit at start and refuses to start while any is stale (`N of M kits ... are not of
this build's combat module`), checks a kit again when a match opens it, and `online-server -print-stamp` prints the
module's stamp (`referee/kit.go`, `DEPLOY.md`).

**In the build.** `python3 -m tools.dev build` has a last stage, "online kits": it runs `make_kits.py` for the arenas of
`arenas.txt` and leaves the referee folder in `build/NAME-online` (`online-server -referee-dir build/NAME-online`).
The package is cached under the executable's SHA-1, the battle sources and the arena list, and kept only when every
arena passed; an arena that fails is reported, not fatal. `--no-online-kits` skips the stage. Measured here (jobs 4, 14 arenas): about 17 to 23 min when it has to make the kits (one fresh try each for arenas whose test-host walk fails), a copy when cached. Open: 116 with Agumon proved once, then twice in a row the two clients differed from tick 215 (ends equal, hashes not): an intermittent desync to chase before that arena is offered; the build reports it and does not cache the package while it fails. (Found and fixed in 2.11: a hidden bystander in a technique's reach.)

**A live KO, one player wide.** `live_pair.sh` with player B in Horizon Play's wide picture (`WIDE_B=1`), through the game's
own menu (A makes the room at Hagurumon, B types its code, A starts, both walk into the forest's ModokiBetamon), both
pressing techniques: room K892S, 1007 ticks, winner 0 by KO (reason 0, not the time limit), 0 desyncs, the referee and
both games ending on the same state; back in the lobby Hagurumon tells A "You won your online battle!" and B that it
lost. The handheld was not used in this round.

**Windows and macOS.** Not runnable here. CI now runs `tools/online/player_online_smoke.sh` on Linux, Windows and macOS
(the built Horizon Play boots OpenBIOS with no disc, connects to the Go server and makes a room; run here on Linux,
room made); the online C tests already ran on all three.

**Tests of this round.** `go test -race ./...` and `go vet` (server/online); `test_online_queue` and `test_online_net`
under ASan/UBSan against the real server; `tools/test_make_kits.py`, `tools/test_native_build.py`, `tools/test_dws.py`
(196) and the story regressions (`story/mods/what-the-island-forgot/test`, 52): all pass.

### 2.11 screen 116's desync, twenty arenas, a referee package (2026-12-03)

**116's desync at tick 215.** Two clients differed from tick 215 now and then (A: `88303efb`, B: `77ce07ed`), and a
traced run never did. The referee started from A's tick-0 RAM agreed with A, from B's with B: the cause was in the
start state. Bisecting B's RAM into A's page by page left one page, then 16 bytes: entity 3's place, a MoriShellmon
the fight had hidden (`isOnMap` 0) wherever each client's walk-in had left it. A technique's hit box
(`findAABBHitEntity`, main) looks at every entity's place whether it is on the map or not, so on one client the
technique hit the hidden bystander. Patch `Online-battles-the-screen-s-other-Digimon-wait-out-th.patch`: the screen's
other Digimon (entities 2 to 9 but the wild fighter) wait out the fight at one place far off (x, z -30000) on both
clients and the referee, and go back to where they stood at the end (kept in the extra RAM at `0x80708080`, which bits
at `0x80708100`). A second start-state difference showed in the kit run that followed: the place's padding word
(`VECTOR.pad`, hashed with the place) of 116's wild fighter held whatever the map load left (`06c1437a` on one client,
`0e003000` on the other), so every hash differed from tick 0 while the fight itself agreed; the same patch clears both
fighters' padding at the start. Cost: main heap 0 B (`main_BSS_END` 0x801c15b8 in all nine languages), battle overlay
+208 B.

**138's trap.** The referee's module trapped at tick 30 to 49 (Yanmamon's EFE script divides by a register holding 0,
`BTL_divideInt32Variable`): wasm's `i32.div_s`/`rem_s`/`div_u`/`rem_u` trap on a zero divisor (and `div_s` on INT_MIN
/ -1), the R3000 does not (LO -1 or 1, HI the dividend). `bootstrap.sh` now compiles every file through LLVM IR and
`wasm_triage/mips_div.py` turns each 32-bit division or remainder whose divisor is not a non-zero constant into a call
of `__mips_sdiv` and the rest (`stubs_wasm.c`), which give the console's results.

**The screens the test host did not reach.**
- 12 (Piximon): the map head places him on 3 loads in 100 (and only until he is recruited). `online_battle.py`'s
  `ENCOUNTERS` loads the screen again on other BIOS rand seeds until he stands there (53 loads in one run), then the
  touch talk and its question (yes) start the fight.
- 79 (the guard Tyrannomon): a step tile's scene while trigger 144 is unset; `ENCOUNTERS` clears the trigger and runs
  that section (script 76, section 51) as the step would. Its fights end by KO (tick 271 to 275).
- 17 (Amida Forest): its warp loads once trigger 137 (the arrival's warning) is set (`gs trigger 137 1`), but it holds no field fight: its placed
  Centarumon only talks (script 18 has no `fight`). 106 (Beetle Land): its only Digimon is the tournament desk's
  Tentomon (script 102, no `fight`). Neither can be an arena.

**Twenty arenas.** `tools/online/arenas.txt` adds 12, 79 and 138 with both partners; one `make_kits.py` run on this
round's build (6 arenas at once) proved all twenty (both clients and the referee equal on every tick and on the end)
and `tools/player/online_arenas.h` lists them:

| screen | wild | Agumon (3) | Gabumon (17) | end |
|---|---|---|---|---|
| 0, 11, 36, 72, 90, 128 (2.8, 2.10) | | yes | yes | time limit |
| 116 | MoriShellmon | yes | yes | time limit |
| 12 | Piximon | yes | yes | time limit |
| 79 | Tyrannomon | yes | yes | KO, tick 275 / 271 |
| 138 | Yanmamon | yes | yes | time limit |

116 after the fix, fresh pairs (each client walking in on its own, B with every per-client setting different): with
Agumon 5 of 5 identical plus the kit run, with Gabumon 5 of 5 plus the kit run, no difference at any tick. Six runs
started beside the kit run found no encounter, all at one spot (the walk-in gave up, no fight began); run again alone,
all six were identical.

**The referee package.** The server cannot make a start state from `TMatchStart` alone: it is the player's disc's data
(map, models, animations, techniques) run through the game, which neither the repository nor the server may carry. So
the build's package travels as a unit: `make_kits.py` writes `manifest.json` (format
`dw1horizon-referee-package/1`, the battle stamp, `b2p.wasm` and every kit with its SHA-256 and screen, species and wild
species). `referee/package.go`: `VerifyPackage` (checksums, the module's stamp, every kit named after its key and
stamped for this module, no unlisted kit) runs at every server start when the folder has a manifest (a failure stops
the start); `online-server -install PKG -referee-dir DIR` checks the package, copies it beside DIR, checks the copy and
swaps it in (the old one stays as `DIR.previous`); a match on an arena the package has no kit for is refused when it
starts. Tests: `referee/package_test.go` (a whole package, eight ways of spoiling one, a stale kit, install and a
refused install), `tools/test_make_kits.py` (the manifest, the division rewrite). `DEPLOY.md` has the steps.

**The handheld: a live fight through Hagurumon, the code typed on its pad.** This build's APK (`build_apk.py
--version 0.0.11-dev.300+online3` in the Android image, then `tools/patcher/apk.py` with the disc, 898 MB) installed
over the handheld's older build. Player B was put in this disc's Arena lobby with a PC resume state: the PC player
(`tools/player/build.py --version` the APK's) ran the APK's own disc (its `assets/horizon.bin` copied out as
`embedded.bin` beside an `embedded.cue`, so the core's title is the same), loaded a field save, was warped to screen
208 (live_pair.sh's pokes) and kept the moment (`--suspend-at`); `tools/online/android_resume.py` rewrites it for the
app (header version and disc size, the core's media path to the app's `files/disc/embedded.cue`; test
`tools/test_android_resume.py`). The app resumed it in the lobby. Then everything went through the game's own room
menu: A (PC, `--pace-test` so that it keeps the console's pace against a real device) made a room; on the handheld
`tools/online/handheld_pad.sh` (sendevent on the controller: hat 0, CIRCLE = `BTN_SOUTH`) walked into Hagurumon,
chose "Join a room", typed the code in the code box (each letter up or down from A, right to the next) and
confirmed; the server (LAN, `ws://`, 10 ticks a second, this build's package installed with `-install`) started the
match, both were sent to the Native Forest and walked into its ModokiBetamon, and the fight ran on both screens:
`match: 840 ticks, winner 0 reason 0, desyncs 0, client ends [[780 0 0] [780 0 0]]` (a KO at tick 780, the
referee and both games agreeing on every tick).

**What the first try caught: a stale referee in the package.** The first live match ended at once with
`winner 255 reason 4` (ReasonVersion): the package's `b2p.wasm` carried the battle stamp of the sources before this
round's padding fix (2932993440), the disc 79229001. `make_kits.py` reused a combat module left in `PKG/scratch` by an
earlier run; its kits still proved (the referee starts from the kit, not from `BTL_onlineBegin`), so only a real
server showed it. `make_kits.py` now builds the module again when `PKG/scratch/module/gen/online_stamp.h` differs from
the decomp tree's (`tools/dev/build.py` removes the scratch after its run, so its builds were not affected). The
package was made again: 20 of 20 arenas proven, stamp 79229001, `online_arenas.h` unchanged (same kit keys).

**Tests of this round.** `go test -race ./...` and `go vet` (server/online); `test_online_queue` and `test_online_net`
under ASan/UBSan against the real server; `tools/test_make_kits.py` (4, the manifest and the division rewrite new),
`tools/test_native_build.py`, `tools/test_dws.py` (196, 2 skipped) and the story regressions
(`story/mods/what-the-island-forgot/test`, 52): all pass. `online-server -install` of the build's package (20 arenas)
into a fresh folder, the server started on it ("referee package: 20 arenas"), and refused to start once a kit was
changed. `main_BSS_END` 0x801c15b8 in all nine languages.

### 2.12 the room code on a keyboard grid (2026-12-03)

**The keyboard.** Joining a room no longer has the player roll each letter up and down. Hagurumon's "Join a room"
opens a keyboard grid like the name keyboard. The code typed so far shows on top, five cells wide. Under it are the
room-code alphabet's 31 characters in rows of eight (`ABCDEFGH`, `JKMNPQRS`, `TUVWXYZ` and a delete cell `«`,
`23456789`), and an OK cell under them. OK is grey until all five characters are in. Patch
`Online-lobby-the-room-code-is-typed-on-a-keyboard-grid.patch`.
- The D-pad moves the cursor in two dimensions and wraps on every side. Moving down from the digits goes to OK, and
  moving up from OK goes back to the column it came from.
- CIRCLE types the cell's character. After the fifth character the cursor jumps to OK.
- CROSS or the delete cell takes back the last character. CROSS on an empty code leaves, as before.
- OK or START sends the code once five characters are in. Otherwise the buzzer sounds.

The original name keyboard lives in SHOP, which loads into the slot DGET holds in the lobby, so its routines cannot be
called there. DGET draws the grid itself with the same calls (`renderString`, `renderSelectionCursor`, the text area
of a five-row box). The grid's glyphs are drawn once, when the entry opens; only the code row is drawn every frame.
The host protocol and the queue are unchanged: the typed code goes out as `g_code` and the `JOIN` op, as before.

Hagurumon's join line now reads "Enter your friend's room code: pick each letter, then OK." in all nine languages.
`live_pair.sh` types B's code on the grid: for each letter it takes the shortest wrapped way from the current cell,
then CIRCLE. KB_SHOTS keeps a frame of B's keyboard after the second letter. `handheld_pad.sh` does the same on the
handheld's hat.

**Cost.** Main heap 0 B (`main_BSS_END` 0x801c15b8 in all nine languages). DGET grew from 0x2294 to 0x25c4 bytes
(+816 B) in all nine. It ends at 0x80082dc4, under the TRN base 0x80088000.

**Live.** This round's nine-language build (`python3 -m tools.dev build`, online kits stage: 20 of 20 arenas proven) and
`tools/online/live_pair.sh` with the build's package (`build/dev-online`) and the real server. A made a room; B chose
"Join a room" and typed its code `WBCAC` on the grid (the shortest wrapped way to each cell, CIRCLE, then OK); the
server put B in the room, A started, both walked into the Native Forest's ModokiBetamon and fought to the time limit:
`match WBCAC: 400 ticks, winner 0 reason 3, desyncs 0, client ends disagreeing 0`. Both then heard the result from
Hagurumon. Tests: the story regressions (52), `tools/test_dws.py` (196, 2 skipped), the patch series check (613).

### 2.13 rooms on a chosen map, a preview, the rival named, a line for players without Horizon Play (2026-12-03)

**The map list.** "Make a room" now opens a list of the eight walk-in arenas (Native Forest, Tropical Jungle, Great
Canyon Entrance, Gear Savanna, Freezeland, Misty Trees, Great Canyon, Geko Swamp: screens 0, 11, 36, 72, 90, 116, 128,
138). Each is named by the game's own area caption (`MAP_NAME_PTR[MAP_ENTRIES[screen].loadingName]`), so each
language shows its own names with no new text. Under the list, "VS" and the cursor map's rival: its wild Digimon,
the kits' fighter 1, named by `DIGIMON_NAME`. Up and down move and wrap; CIRCLE or START makes the room; CROSS backs
out (state 11, no line). The list's box stands on the left of the screen, clear of Horizon Play's preview. Patch
`Online-lobby-a-room-is-made-on-a-chosen-map.patch`, in DGET; its two 8-entry tables are one 16-byte table, because an
8-byte table goes to `.sdata`, which the overlay's link drops.
- The room's box (both members) gets two more rows: the map's caption, then "VS" and its rival.
- Op 7 answers 16 + the room's map's place in the list. `online-link.py`'s section 3 warps there (entries chosen near
  each wild Digimon); no map, or a map from an older server, is the Native Forest, as before. `online_match` jumps to
  section 3 instead of holding the warps: it is inlined at each of its calls, and eight copies of the chain made script
  203 16682 bytes, over the 16384 it holds.
- Not in the list: 12 (Piximon is placed on 3 loads in 100) and 79 (a step-tile scene), which the kit tool reaches
  by hand; 3 and 15 (story NPCs in slot 0); 13 and 14 (their caption is "Tropical Jungle" again, beside 11, and their
  kits were never made). A map-only choice: the partner is whichever of Agumon or Gabumon the pair brings (both have
  kits on every listed screen).

**The protocol** (`proto.go`, version still 1: the change is additive like the time limit of 2.10, and a version bump
would make every existing client's frames fail to decode):
- `TCreateRoom` takes an optional body, the map's screen (u16). A server whose referee package holds no kit on that
  screen refuses with `ErrNoMap` (22); `Hub.HasMap` is `Manifest.HasScreen`.
- `TRoomCreated` and `TRoomState` end with the map (u16) when the room has one, after every older field.
- `TStartMatch` with a fight on another screen than the room's is refused with `ErrNoMap`.
- An older client (no body) gets a room with no map, replies in the older layout, and any arena starts
  (`TestRoomNoMap`); a newer client on an older server reads no map and falls back to the forest.

**Horizon Play.** The lobby block's `pad0` is now `map` (the room's screen + 1, from the server's reply, so both members
read the same) and a `view` field follows the scratch (the game's map list cursor, screen + 1; the block is 56 bytes on
both sides). The CREATE command carries 'M' and the screen in `cmd_code`. `lobby_arena` takes the arena of the room's
map with the partner both bring. `--online-previews DIR` (settings key `online_previews`) draws
`DIR/screen-NNN.bmp` in the top right corner while the list is open, through quick-save thumbnail slot 7 (the
quick-save menu reads its own thumbnails back when it opens, and no preview is drawn while a menu is open).
`tools/online/previews.py` makes the pictures from the player's own disc data at build time (the screen's
background, day palette, fitted to 256 x 192): stage "online previews" of `python3 -m tools.dev build`, into
`build/NAME-previews`. They are never committed.

**The rival on the map.** A different species on each side is blocked: a kit is one start state keyed by the screen
and both fighters' species and techniques, the game loads only the partner's model and the screen's placed models,
and fighter 1 is the screen's placed wild Digimon 0, which player B controls. So the rival is that wild Digimon, and
what was made is its name in the list and the room's box.

**Hagurumon without Horizon Play.** In state 0 (another emulator, a real PlayStation, or Horizon Play with online
off) he now says "Online battles only work in the Horizon Play player, with online turned on." in all nine
languages; `test_arena_lobby.py` checks the line and its nine translations.

**Cost.** Main heap 0 B (`main_BSS_END` 0x801c15b8 in all nine languages). DGET grew from 0x25c4 to 0x2b40 bytes
(+1404 B) in all nine; with 2.14's keyboard it is 0x2cf0 and ends at 0x800834f0, under the TRN base 0x80088000. Script
203 fits its 16384 bytes in every language with the warp in section 3. Any source change gives a new battle stamp
(the version gate), so a DGET change needs the build's referee package again: a game of the new build against the
older package ends at once with reason 4 (seen on this round's first try).

**Live.** This round's build (`python3 -m tools.dev build`, online kits: 20 of 20 arenas proven) and `live_pair.sh` with
the build's package, the real server and `MAP=4`. A picked Freezeland in the list, with the preview drawn beside it; the
server made room YZWZW on map 90. B joined on the keyboard and its room box showed "Freezeland" and "VS SnowAgumon".
Both were sent to Freezeland and fought SnowAgumon to the time limit: `match YZWZW: 400 ticks, winner 1 reason 3,
desyncs 0, client ends disagreeing 0`. Then both heard the result from Hagurumon. `live_pair.sh` takes `MAP` (the
list row), `A_PREV` (the previews) and `APPROACH="X Z ROT"`: on another map than the forest, the tamer is put in front
of the wild Digimon at arrival, with `game_state.py approach`'s pokes, as the kit tool does, because a free walk there
drifts. A room on Tropical Jungle (`MAP=1`, room RX3YQ) also started and sent both players there.
The line without Horizon Play: a plain run of the disc in Horizon Play without `--online` (no mailbox header): walking
into Hagurumon gives his greeting and then the new line, on three rows in English. Tests: the story regressions (53,
with `OnlineLinkOff`), `tools/test_dws.py` (196, 2 skipped), `python3 -m tools.localize.check` (0 errors, box fit
included), `go vet` and `go test ./...`, `test_online_net` against the server, `test_online_queue`, the patch series
check (615).

### 2.14 every key on the room code keyboard, digits in yellow (2026-12-03)

The keyboard of 2.12 showed only the room-code alphabet's 31 characters. It now shows every key, as the game's name
keyboard does: rows of ten, `ABCDEFGHIJ`, `KLMNOPQRST`, `UVWXYZ` and the delete cell `«`, `0123456789`, and OK under
them. The digits are drawn in text colour 4 (`TEXT_COLORS`, the yellow of the speakers' names), the letters white, in
the grid, in the typed code above it and in the room's box, so 0 and O, 1 and I read apart. The first try's light blue
(colour 2) was too close to the box's blue frame and cursor. Patch
`Online-lobby-the-keyboard-shows-every-key-the-digits-in-yellow.patch`.
- The third row has 7 cells. A move up or down into it from a column past them lands on the delete cell; left and
  right wrap within its 7 cells.
- The typed characters go to the host as they are, not as alphabet places. The server still makes codes from its 31
  characters (`hub.go codeAlphabet`, no 0 O 1 I L), takes a typed code in any case, and answers a code it never made
  with "no room has that code" (`ErrNoRoom`). A look-alike map would not help, because neither 0 nor O (or 1, I, L) is
  in any code. `TestRoomFlow` checks a code made of them. Existing codes are unchanged.
- `live_pair.sh` and `handheld_pad.sh` walk the new grid: rows first, then the shortest wrapped way along the row.
- The map names in the map list and in the room's box start at the box's left edge, like a menu list, as the `VS`
  line already did. The US area captions are centred with spaces in the game's text (`text/main/map.yaml`, `en_us`);
  `olMapName` skips the leading spaces when it draws them. The other languages' names have none. The longest names in
  the nine languages are at most 154 px (French, font A) against the row's 184 px.
- DGET is 0x2d30 bytes (ends at 0x80083530, under 0x80088000); the main heap is unchanged (`main_BSS_END`
  0x801c15b8 in all nine languages).

### 2.15 each player's own partner (2026-12-03)

Until now both players had to bring the species the kit was made for (Agumon or Gabumon), and a kit was made per
screen, species pair and technique set. Now each player fights with the partner they have: its species, stats and
techniques. The two sides may differ.

**The options weighed.** The referee has to run the same fight as both games, from data the server may not publish or
hold from a disc of its own.

| | what the server holds | size | server RAM, 1000 rooms | determinism | cheating and checks | 2 MB game |
|---|---|---|---|---|---|---|
| (a) a kit per species pair | one tick-0 image per screen, pair and technique set | 363 partners: 131,769 pairs x 10 screens x about 2.4 MB, about 3 TB; cannot be made (each needs two emulator runs) | the same as (d) per fight | proven per kit | the server picks the kit: strong | untouched |
| (b) a kit per screen and species, joined at start | one image per (screen, species) and code that merges two | 3,630 kits, about 8.7 GB | as (d) | the merge is new code the games do not run: a second path to keep equal | strong | untouched |
| (c) the client sends its partner's data | nothing per species | none | each fight keeps the blob it was sent (about 0.2 to 0.5 MB) | as (d) | weak: a client sends whatever model and effects it likes, and the server cannot check them against a disc it does not have | untouched |
| (d) dress the fight, as the games do (chosen) | one kit per screen, the combat module, `disc.sectors` (the partners' model, texture and effect files from the builder's own disc) | 10 kits of about 2.4 MB, `disc.sectors` 46.8 MB (146 files), module 2.3 MB | the fight's written pages; `disc.sectors` once for all rooms | the games and the referee run the same code (`online_dress.c`) on the same files | the server checks each partner against the package's list (species, techniques it has, stats within the game's caps, HP and MP full) | untouched: the code runs from the 8 MB RAM |

(d): the game dresses the loaded fight in the match's two fighters before the set-up (`BTL_onlineStart` calls
`olDress`): fighter 0 (the partner entity) takes the first record's species as a partner model, fighter 1 (the wild
Digimon the encounter brought) the second's as a field model; their techniques' effects are loaded again, stats and
techniques written in. After the fight both are their own species again. `olDress` lives in
`src/dget/online_dress.c`, linked in DGET_REL (the lobby's overlay) and copied to `0x80760000` (8 MB RAM) at each
lobby call with a host; the patch changes no source of the main executable (main heap 0 B; the battle overlay only gains the
`OL_DRESS` calls). The referee links the same file and runs it on the screen's kit at every match
start (`Fight.Setup`), reading the files from `disc.sectors`.

**The game and the protocol.** Each game sends its partner as it walks into the fight (`TFighter`, a 40-byte fighter
record, with each room command; `online_net.c on_fighter`). The server composes the fight: the creator's screen, half
sizes and places, each fighter's species, stats, techniques, priorities and discipline from its player's `TFighter`
(`hub.go composeFighter`). With a referee package it refuses a partner the package does not list (`ErrBadFighter`,
`Manifest.CheckFighter`). Hagurumon's line no longer asks for the same partner.

**The package.** `make_kits.py` makes one kit per screen (a kit pair) and checks a second pair of other species on the
same screen (the cross pair), which only proves anything once the dress runs in the referee: the kit's own species are
not dressed again (`olSwap` returns when the species is the one there). It then lists every partner the module takes
(`TestListPartners`: `olDressPartner`, the game's own test), dresses each with each of its techniques on every kit,
logs every disc read, and writes the sectors read into `disc.sectors` (format `HZSECT01`) and the partners into
`manifest.json`. A species the module cannot dress is left out and named in `arenas.json` (`exceptions`).

**What the module lacked, found by the cross pairs.**
- `malloc3` and the CD reads of the model and effect loads (`hw_cd_read` from `disc.sectors`), the effects' engine
  adapter, and the animation words `online_image.mjs` must keep pointing at the model files.
- `GsLinkObject4` and `GsMapModelingData` were imports that did nothing: a model loaded in the module kept its TMD
  offsets, and its bones kept the objects of the model before (or none). `GsGetLws` only moves bones with an object,
  so the techniques' hit boxes (which read the bones' world matrices) were off: screen 79's cross pair differed at
  tick 50 (fighter 1 turned the wrong way after a hit), 72's at tick 89. Both are now in `stubs_wasm.c`, as libgs
  does them (the object pointer, and each run of primitives of one mode and flag counted in its first header).
  `make_kits.py` builds the module again when a harness source is newer than it.

**Results.** `make_kits.py` on the ten screens (0, 11, 12, 36, 72, 79, 90, 116, 128, 138): every one proven, each with
two pairs of different species (the kit pair and the cross pair, for example Greymon against Brachiomon and AeroVeedramon
against Betamon on screen 0), both clients agreeing on every hash and on the end (300 match ticks) and the
referee agreeing with both, for both pairs: 0 desyncs in 40 referee runs. 116's second pair had walked past its wild
Digimon once; such a walk is now tried again for the second pair too. The package: 363 partners, ten kits of 2.36 to
2.44 MB, `disc.sectors` 46.8 MB (146 files), `b2p.wasm` 2.3 MB. Live (`live_pair.sh`, the real server with this
package and two Horizon Play players, each with another partner, on the Native Forest): 400 ticks, 0 desyncs, both
clients' ends equal.

**Server memory.** A fight is its kit's written pages plus what the dress loads (two models and their effects, a few
hundred KB); `disc.sectors` is read once at start and shared by every room. The load test of Phase 5 (200 matches
659 MB with the 1800-byte hash) does not send partners yet; by that figure 1000 rooms are about 3.3 GB plus 47 MB.
Not measured with dressed fights.

**Exceptions.** Two species the game takes as partners cannot be dressed: 156 (the second Centarumon) and 177 (the
second Myotismon), field-only models with five animations and no battle ones (the referee traps in
`startAnimation`; the game would read past the table). The package leaves them out, so the server refuses them
(`ErrBadFighter`). Every other partner of the build (363) can fight, with any of its techniques, on every screen.

Cost (patch `Online-battles-each-player-fights-with-their-own-par.patch`): main heap 0 B (`dw/online.h`, the one
header that grew, is included only by `battle_main.c`, `dget.c` and `online_dress.c`; no main-executable object changes,
so `main_BSS_END` stays; the full-language build was not rebuilt for this). DGET is 0x38d0 bytes on the dev build, four
sectors, under the 0x80088000 its link script asserts. The dress's undo words (0x80708110 to 0x8070811b) follow
`OL_AWAY`, which ends at 0x80708100; `online_dress.c` (0x9a0 bytes) lives in the DGET overlay and the 8 MB RAM, and the 2 MB game never runs it.

## Phase 1, 3, 4 and 5 results: the player's link, the server, load (2026-12-02)

### Protocol changes

- `TMatchStart` body: fighter index (u8), fighters (u8), ticks per second (u8), seed (u32), and **at the end** the
  time limit in ticks (u32, 0 none): 11 bytes. The game checks a frame length of at least 11 and reads the first 7
  body bytes, which did not move, so it is not broken by the longer body. Documented in `server/online/proto/proto.go`.
- On reconnect the server sends `TMatchStart` again and then the `TTick` frames of the last 256 ticks it kept, oldest
  first; the game (and the test player) skip ticks they already ran. Before, a fighter that came back had a gap.
- New error codes: 20 closed (kill switch or shutdown), 21 too many (the room cap).
- Dev versions: `dev`, `DEV`, or any version with `-dev` is a test build, accepted with `-allow-dev` or with no
  minimum version; a release server refuses them.

### Phase 1 player link (Horizon Play)

`tools/player/online_ws.c` (our own RFC 6455 client: handshake with the accept check, masked frames, fragments, ping
and pong, close; plain sockets with Winsock on Windows; TLS 1.2/1.3 by mbedTLS 3.6.8, certificate always verified
against ISRG Root X1/X2 or a given file), `online_net.c` (network thread, queues, hello with the install key in
`online.key`, room create/join for tests, ping every 15 s, a dead link after 45 s silent, reconnect with backoff 1 s
doubling to 30 s with jitter), wired in `horizon_play.c` (`--online URL`, `--online-room`, `--online-ca` or the same
in `options.txt`; the mailbox header written and pumped every console frame; reset after reset, quick load and
resume; no quick saves during an online fight). CMake fetches mbedTLS at a pinned hash (`HORIZON_ONLINE_TLS`, on).

Measured here (Linux):
- `test_online_net.c` against the real server, under ASan/UBSan, ws:// and wss:// (self-signed certificate; the
  built-in roots refuse it, as they must): room created, joined by code, 200 ticks reach both players' mailboxes in
  order, both end on the same hash, a deliberate wrong hash gets exactly one `TDesync`, B's connection dropped at tick
  60 comes back with the same key and gets the ticks it missed (60 replayed ones skipped), `TResult` to both, the
  server killed and started again: both reconnect by themselves under the same ids (5 welcomes, 2 ids).
- Horizon Play itself built with the online code and mbedTLS (CMake, Release), and a BIOS-only run with
  `--online ws://... --online-room new` connected, made a room and wrote `online.key`; the game was not run online
  through the player (no disc build in this worktree).
- Found by the test: the server's send queue per client was 64 frames, so the replay of a reconnect (up to 258 frames
  at once) got the client dropped as slow. Now 400.

Not run: Windows, macOS and Android builds (no cross compilers or NDK on this machine). The code paths are there
(Winsock and `BCryptGenRandom`, `arc4random_buf`, pthreads or Win32 threads; the Android manifest already has
INTERNET, the macOS app is not sandboxed so it needs no network entitlement).

### Phase 3/5 server

Done and covered by `go test -race ./...` (`server/server_test.go` is the conformance test): `-tps` end to end;
a default time limit (`-time-limit 3m`); room codes that expire when idle (`-room-ttl`); caps on rooms, connections
and connections per address (behind a proxy, the address from `-real-ip-header`); TLS with `-cert/-key` (tested with
a self-signed certificate); graceful shutdown (matches finish within `-drain`, then "going away"); `/healthz`;
`/metrics` (plain-text counters); a maintenance file as kill switch (no new rooms or matches, running ones finish);
12 rooms in parallel, a slow client dropped, malformed frames, the version gate. `server/online/DEPLOY.md`: staging
and production, systemd, nginx and Caddy.

### Load (Phase 5)

`server/online/cmd/online-load`: 200 matches (400 real WebSocket clients) at 20 ticks a second for 30 s, server in
its own process, CPU and memory from /proc. One 16-core machine with the clients on it.

| referee | server CPU | server memory | ticks delivered | longest gap between ticks (p99) |
|---|---|---|---|---|
| stand-in (hash checked by the clients, 0 desyncs) | 0.42 cores | 57 MB | 8005/s of 8000 | 62 ms |
| real combat module, wazero, restarted at each KO | 11.1 cores | 690 MB | 7999/s of 8000 | 90 ms |
| the same, the hash over the 1800-byte combat state (2026-12-02, 2.5) | 2.01 cores | 659 MB | 8007/s of 8000 | 55 ms |

Failed first, and fixed: the real module declares 2080 MB of memory (the game's addresses used as they are, from
0x80000000). With wazero's allocator each fight's memory was a Go slice zeroed in full when reused: 1 match held
2.1 GB, 10 matches 21 GB, and 200 matches reached 45 GB and the server died. `referee/mem_linux.go` gives each fight
its own anonymous mapping (only written pages count, freed at the end): 200 matches 690 MB, and a fight's start went
from about 1 s to 1.3 ms.

Where the CPU goes (`go test -bench . ./referee/`): the state hash after each tick (FNV-1a over all 593 pages, 2.4 MB)
is 2.1 ms of the 2.2 ms a tick costs; the tick itself is about 0.12 ms. A hash over the combat state only (as the
game's `BTL_onlineHash`) would bring 200 matches to about one core; it has to be defined together with the game's.
Done since (2.5): the referee hashes the game's 1800 bytes, and the same run takes 2.01 cores for 200 matches (about
100 matches per core; memory is the fights' written pages, unchanged).

Also found: an arbitrary pad word (START among others) makes the module trap in its pause screen (integer divide by
zero in `renderOverworldItem` from `handlePause`), which ends the match as a KO with no winner. The game masks START and
TRIANGLE in the tamer's pad online; the server does not yet. The load test sends only directions and face buttons.

### Still open

Done since (2.5): the ready handshake (`TReady`, the server's clock starts when both are ready), a repeated
`TMatchStart` ignored while a fight runs, pads masked on the server, the referee's result from the HP share, and one
hash definition (the game's 1800 bytes on both sides). The time limit in `TMatchStart` ends the game's fight (reason
3).

- `tps`: 10 proven live (2.6); 20 is the maximum, and the hub caps fights with an arena at it (`hub.GameTPS`).
- Starting the referee from `TMatchStart` alone: not possible by design. The server has no disc data (the player
  brings the disc; nothing of it may be published), so it cannot load a species' files itself. Instead the build's
  referee package (2.11, 2.15): one kit per screen, made from the builder's own disc and
  stamped, listed with checksums in `manifest.json`, checked whole at every start and put in place with
  `online-server -install`; an arena the package lacks is refused when its match starts.
- Own fighter on screen: done (2.6 to 2.10). The HUD follows `me`; both clients frame the arena's middle with the tile
  window moved around it, the lift off for both.
- Arenas: twenty proven (2.11: screens 0, 11, 12, 36, 72, 79, 90, 116, 128 and 138, each with Agumon and with
  Gabumon). 17 and 106 hold no field fight (2.11). Not made yet: 3, 13, 14 and 15 (no encounter in the test host,
  not chased). Since 2.15 each player brings their own partner (any species but 156 and 177) to any of the ten.
- Room screens: in the game (2.9, Hagurumon in the Arena lobby); the Horizon Play screens of ad2024cc2 are removed.
- Builds: Linux and Android run live (2.7); Windows and macOS compile in CI and run the online smoke there (2.10), not
  run on a real machine here.

**Live pair on the full-language builds.** `tools/online/live_pair.sh` ended with `0 ticks, reason 2` on them: its lobby
warp poked the everything build's addresses (TAMER_SUB_STATE, TAMER_STATE, TARGET_MAP, CURRENT_EXIT) and the full-language
builds have them about 0xF90 lower, so nobody reached the Arena. The script now reads the four from the build's
`SLUS_010.32.elf.map` (`ELF_MAP`, default `build/<DISC name>/exe-*/`; the everything addresses if none is found) and prints
them at the start. Also per build: `A_FW` (2050 by default, 2200 measured on the full-language builds), `B_SHIFT`,
`WALKOFF` and `ATKOFF` (push the walk and the techniques later if the fight never starts), and `STATE` must be made from
the same disc. With these a patched copy reached 400 ticks, 0 desyncs on a full-language build. Not re-run on this branch.
