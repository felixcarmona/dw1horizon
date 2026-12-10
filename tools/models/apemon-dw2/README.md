# Apemon with the Digimon World 2 model

The in-game Apemon is Digimon World 2's `M207HANU`, converted at build time
(`content/imports/specs/Apemon.json`). Its animations are stored as a plain model delta, written by `bake.py`.

- `bake.py BASE.MMD OLD_BUILD_DIR OUT.MMD`: writes the agreed animations into the converted model. `BASE.MMD` is the
  automatic conversion (`tools/import_batch.py run ... --only Apemon`), `OLD_BUILD_DIR` a build that still has the
  Card Battle Apemon. Store the result with `tools/models/edit.py put 227 OUT.MMD Apemon.TIM`.
- `animations.json`: the technique/clip mapping and speeds agreed with the Council.
- `species.json`, `rig.py`, `preview.py`: the earlier side-by-side preview, not used by the build.

The game has one run: it is the gorilla (knuckle) run. The agreed "Run 2" has no slot of its own.
