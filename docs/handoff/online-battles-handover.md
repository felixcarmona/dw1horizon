# Online battles: handover (2026-12-01, end of Phase 0)

Branch `online-battles-plan` (local, not pushed). Read first: `docs/handoff/online-battles-plan.md` (decisions, findings,
phases; "Phase 0 results" ends with the ninth pass) and memory `online-multiplayer-design.md`.

## Authorization
The owner said "hazlo" = **Phase 0 spikes only**. No server code, no game changes shipped, nothing pushed. Phase 1+ needs
his go. He dislikes turns that end with "en curso": work through the steps and report in 1-2 short Spanish lines.
Commits: noreply email, no AI attribution; check `git log --format='%ae %ce'` before any push (never push without his word).

## Decisions (owner)
Messages (events/commands) game<->server, not pad netplay; server authoritative, no master client; Go server, no emulator;
combat logic = one C source shared by game and server (run as WebAssembly in Go via wazero); normal field battle with his
partner; Horizon Play only (8 MB), latest version required; 1v1 first, design for N fighters/teams/rules/raids; 20 logic
ticks/s ok (draw 60 fps), tick rate is a per-mode field.

## Where Phase 0 stands
- **0.1 answered: yes.** The game's own battle code (`src/main` + `src/btl`, compiled to wasm32) runs the combat tick in
  node and matches the emulator tick for tick: seed, partner HP/MP, frame count, finisher gauge and the `COMBAT_DATA` hash.
  Five fights: the whole first fight (160 ticks, to the end), its run from two later dumps, a second opening (46 ticks),
  and three variants with partner HP 600 / 200 and MP 0 (158, 158, 298 ticks). The end of the fight is detected on the same
  tick as in the reference.
- **0.2 answered:** the camera/view (GTE H and offset, `isOffScreen`) is combat state; the server must carry it.
- **0.3 answered:** Horizon Play can already read/write RAM every frame.
- **0.4 paper only:** WebSocket over TLS, `github.com/coder/websocket`; wazero as the wasm runtime.
- **0.5 partly measured:** about 2.3 MB of touched memory per match (2 GB virtual, committed lazily), about 1 ms per tick
  at -O0, in node. **Not tested: many instances at once, wazero's lazy commit, wazero speed.** Do this first in Phase 1.

## What the tick needs (found the hard way, all in `harness_wasm.c`)
- Tick = `BTL_tickPartnerAI; BTL_tickEnemyAI; BTL_tickFighterStates; BTL_tickPartnerWaypointTrail; BTL_battleTickFrame`
  (without `modPresent`) `; BTL_tickQuickStartText; handlePause; BATTLE_FRAME_COUNT++`. `hw_tick()` runs up to `modPresent`,
  `hw_post()` runs the rest. Check `BTL_isBattleFinished()` before each tick (`hw_finished`).
- "Render" code that is really logic: HUD bars apply HP/MP (`BTL_renderPartnerStatusBars`, `BTL_renderEnemyHPBars`); the
  effect engine's render half (`BTL_renderEFEEngine`); the bone world matrices (`GsGetLws` over every bone of every fighter,
  after clearing each bone's `posMatrix.flg` as `modFlagBones` does). Hits are tested against those matrices.
- GTE control registers (H, offset) are not in a RAM dump: `hw_gte_init` sets them.
- Effects and particles use the same `rand` stream as combat; the matching run already includes both.
- Decomp quirk: a function that ends in a call returns its value through MIPS `v0` with no `return` in the C. `BTL_startEFE`
  / `BTL_runEFESlotScript` did this and made the attack effect impossible to stop. `bootstrap.sh` patches those two; a
  `-Wreturn-type` scan found no other that matters. Fix in the source in Phase 1 and re-run the scan on every built file.
- Function pointers: the loader rewrites PSX addresses to wasm table indices; callbacks declared `void f(void)` but called
  with an argument need adapters (`fidx`), opcode tables need raw entries (`fidxRaw`); jump tables lie inside the exe's text
  range. Fix the declarations in the source in Phase 1.
- CD: only `CdControl`, `CdRead`, `CdReadSync` are stand-ins (copy sectors from `ref/gate.bin`); effect files were already in
  the dumps, so a server must preload them.

## How to reproduce (scratch is in /tmp and may be gone)
Everything under `tools/online/wasm_triage/`; README.md has the older passes.
1. Needs docker image `dw-wasm:triage` (clang 18 + wasm-ld) and a built mod tree of the same commit as the reference exe
   (`build/decomp-dev` of a worktree). Then
   `tools/online/wasm_triage/bootstrap.sh <build/decomp-dev> /tmp/wasm-triage` builds `/tmp/wasm-triage/b2.wasm`
   (edit the repo copy of `run_tick.mjs`, bootstrap copies it to `/tmp/wasm-triage/run/`).
2. References come from PCSX-Redux through the main checkout (it has `decomp/`), `cd ~/Projects/dw1horizon`:
   `EMU_ARGS="-interpreter -debugger" EMU_PORT=38311 DW_SYMS=<ref>/gate/SLUS_010.32 FPS_MAP=<ref>/gate/SLUS_010.32.elf.map
   FPS_DECOMP=<ref>/decomp-dev python3 tools/dev/emulator.py start <ref>/gate.cue`, then
   `python3 tools/dev/fps/battlecheck.py run STATE 2 0 NTICKS "NONE:2000" OUT.log DUMPAT=2:OUT.ram [POKE=N:SYM+OFF:VALUE]`,
   then `emulator.py stop`. Runs are deterministic. The states used (`battle2/3.state`), `gate.bin/.cue` and the
   `decomp-dev` copy lived in `/tmp/wasm-triage/ref/`; regenerate them from a disc image in `~/Projects/isos/` if lost.
3. Compare: `cp OUT.log ref/ref.log; NOSTUB=1 node run/run_tick.mjs OUT.ram LINE NTICKS` (LINE = the tick of the dump).
   Options: `PAD="CROSS:3 NONE:30 ..." PADOFF=n`, `POKE="N:SYM+OFF:V"`, `TRACE=1` (callers of `rand`), `LOG2=1` (wrapped
   calls, `--wrap` in `bootstrap.sh`), `STATEDIFF=ref.ram [TOP= OBJ= OFF=]` (object-by-object diff, skips ref pointer
   words), `HEAPDIFF=lo,hi` (hex), `EMIT=1`. A matched run prints `matched ticks N` and `FINISHED` when the fight ends.
4. The libgte port has its own tests: `run_libgte_tests.sh` (`DW_DECOMP_ASM=<build>/decomp-int/asm/us/main`).

## Next steps (Phase 1 needs the owner's go; the first two are cheap and can precede it)
1. More fights: another species, other moves, a state taken elsewhere (needs new emulator states: play to another fight).
   Same comparison; any divergence names a renderer or a quirk like the two above.
2. Cost: many instances in one process and wazero (lazy commit, speed, a match per goroutine).
3. Phase 1 as written in the plan: build the battle module from the sources with a flag (no console libs), fix the
   `void f(void)` declarations and missing returns in the source, preload effect files, list the renderers that change the
   fight, a state format for the server to start a match, then the Go server, messages and the client overlay.

## Gotchas
Never `rm -rf out/*` (blocked): use fresh dirs. Docker needs `-u root` for apt. `gen/` is git-ignored. Never dump a full
disassembly to a file (pipe, `head`, `timeout`); check `df -h /` before big writes. Don't touch other sessions' pcsx
processes. No owner name, email or home paths in committed files. Never switch or commit in the main checkout.
