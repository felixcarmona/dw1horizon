# Online battles: handover (2026-12-01)

Branch `online-battles-plan` (local, not pushed; worktree `.claude/worktrees/bridge-cse_01MnzuMrjC8ChbaKQ9ndDMpP`).
Read first: `docs/handoff/online-battles-plan.md` (decisions, findings, phases, Phase 0 results) and memory `online-multiplayer-design.md`.

## Authorization
The owner said "hazlo" = **Phase 0 spikes only**. No server code, no game changes shipped, nothing pushed. Phases 1+ need the owner's go.
The owner dislikes turns that end with "en curso": keep working through steps, report in 1-2 short Spanish lines.

## Decisions (owner)
Messages (events/commands) game<->server, not pad netplay; server authoritative, no master client; Go server, no emulator;
combat logic = one C source shared by game and server (run as WebAssembly in Go via wazero); normal field battle with his
partner; Horizon Play only (8 MB), latest version required; 1v1 first, design for N fighters/teams/rules/raids; 20 logic
ticks/s ok (draw 60 fps), tick rate is a per-mode field.

## State of spike 0.1 (compile the game's battle code to wasm32)
- 71/81 files of main/ + btl/ compile (all 17 battle files). Scripts: `tools/online/wasm_triage/` (run*.sh, README.md, inline_n.h, link6.sh).
- `libgte_c.c` + tests (`run_libgte_tests.sh`, pass; use `DW_DECOMP_ASM=<build>/decomp-int/asm/us/main`): independent C GTE/libgs port, bit-exact vs the MIPS asm on 20 000 cases/function. Compiles to wasm32.
- Link (docker image `dw-wasm:triage`, scratch `/tmp/wasm-triage`, may be gone: rebuild per README) with libgte_c + libc_stub:
  only **41 undefined symbols** left, listed in `link_undefined.txt`.
- Last commit: 6072de180.

## Next steps, in order
1. Port `GsGetLws`, `GsSetRefView2` (and GsGetLs/GsGetLw if reached) into libgte_c.c with oracle tests.
2. Stub the rest (CD, GPU/OT drawing, SPU, pad, VSync, strings); provide data from files that fail to compile (`digimonPara`, `POSITION`, `SPECIES_RECRUITED_BITS`, `MOD_FONT`, `GsWSMATRIX*`).
3. Close the 23 call-signature mismatches (list in the plan; wasm traps on them).
4. Run `BTL_battleTickFrame` in node from a captured emulator state (memory at 2147483648 so PSX addresses stay valid; function pointers in RAM are table indices).
5. Compare per tick with `tools/dev/fps/battlecheck.py` (that proves 0.1). Then 0.2 (camera drift), 0.5 (cost of a match), check the GTE model vs real hardware.
6. Update the plan with results and one worst-case estimate per phase; commit.

## Gotchas
Commits use the noreply email; no AI attribution. Never `rm -rf out/*` (blocked): use fresh dirs. Docker needs `-u root` for apt.
