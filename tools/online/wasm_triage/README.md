# WebAssembly triage of the battle code (spike 0.1)

Compiles every `src/main/*.c` and `src/btl/*.c` of a built mod tree (`build/decomp-dev`, which holds the generated
headers) to `wasm32` objects with clang 18 in a container that also has `lld`, and lists the symbols left undefined.
`inline_n.h` here replaces the GTE inline-assembly macros by calls to `wgte_*` functions (to be written bit-exact).
Flags: `-O0 -fwrapv -fno-strict-aliasing -fsigned-char -DVERSION_US -DLANGUAGE_C -std=gnu99`, include paths
`build/us/psx/generated`, this directory first, `include/gcc`, `include`, `external/psyq_headers/mw_lib41/include`.
`model.c` and `smooth_runtime.inc` need their `__asm__ volatile(` replaced by a no-op macro (render interpolation only).
Results are in `docs/handoff/online-battles-plan.md` ("Phase 0 results").
