# Changing a Digimon's size or proportions

A short runbook: where the size of an imported Digimon lives, how to try a change and look at it, and what must
pass before a pull request. The model formats and the editing tools are in [models.md](models.md) and
[tools/models/README.md](../../tools/models/README.md).

Every command runs from the repository root. `BUILD` is a finished build folder (`build/NAME`, written by
`python3 -m tools.dev build --name NAME`, see [building.md](../building.md)); the commands below only read it.

## Where the size lives

`content/models/imports/sizes.json` has one row per species id:

```json
"313": {"name": "Bulbmon", "target": 1.4, "factor": 1.095, "bones": {"2": 1.2}, "width": {"3": [1, 1.2, 1.2]}}
```

| Field | Meaning |
|---|---|
| `target` | The intended idle height as a multiple of the Tamer's (1.00x = 332 game units). It documents the goal; it scales nothing. |
| `factor` | Uniform scale of the whole model. A uniform change also retimes the walk and run so the feet keep their grip. |
| `bones` | `{bone: k}`: the bone and everything below it grow by `k`. |
| `width` | `{bone: k}` or `{bone: [kx, ky, kz]}`: that bone's own piece only, in its own axes. |
| `after_cleanup` | `true` bakes the row after the mesh cleanup instead of before it (see the traps). |

The other fields (`squash`, `move`, `joints`, `reshape`, `paint`, `palette`, `pose`, `floor`, `ground`, `variants`) are
described in `tools/models/species_size.py`, which bakes the row during the build, after the species' field
overlay. Its tests: `python3 -m unittest tools.test_species_size`.

A disc species (ids 0..179), a record original or an NPC twin that reads a disc model can have a row too: the
species step bakes it into its own model file. Its record height and radius are not patched from the row: set them
in its `content/species` file (and give a twin or a species that also stands in the world as an NPC an
`_npc_size_review` line, which `tools/npc_originals.py` checks).
A twin recoloured like its partner (`texture.lighten`) needs a `_npc_color_review` line the same way.

The engine draws some species bigger or smaller by number (`content/tables/species-rules.json` `modelScale`:
Meteormon, 113, at 150 %). `target` is the height seen in the game, with that scale: do not put it into `factor`
again. `preview.py` applies it.

Bone numbers come from the bone picture below. Do not guess them from another species.

## Look first: `tools/models/preview.py`

Standard library only. It reads the build's species records, so it always draws the model the game gets, and it
stops with a message when the build or the extracted disc is missing. The Tamer and the other disc species are
read from the extracted disc (`--disc`, default `extracted/`).

```sh
# front and side rows on one ground line, the Tamer first, each height written as x Tamer and in game units
python3 tools/models/preview.py grid build/grid.png --build BUILD Raijinmon 336 Rosemon Andromon

# each bone in its own colour with its number, plus the table id | parent | faces | size
python3 tools/models/preview.py bones build/bones.png --build BUILD Raijinmon

# front, three-quarter, side and back, textured, in the idle pose
python3 tools/models/preview.py angles build/angles.png --build BUILD Rosemon
```

Try a row without building. The factors apply on top of what the build already has, so `factor` starts at 1:

```sh
python3 tools/models/preview.py grid build/try.png --build BUILD 336 Machinedramon \
    --try 336='{"bones": {"4": 0.8}, "factor": 0.9}' --both
```

`--both` draws the species as built and as tried (marked `*`). `--model [ID=]FILE.MMD` draws a candidate model
file instead (one written by `tools/models/edit.py` or a generator). The heights are also printed:

```
336  Raidenmon               479.0  1.44x
336  Raidenmon *             432.0  1.30x
```

## Make the change

1. Find the factors with `--try` until the grid and the angles look right. Multiply the tried `factor` into the
   row's current one; add the tried `bones` and `width` to the row.
2. Edit the row in `sizes.json` and set `target` to the height reached.
3. Build every language: `python3 -m tools.dev build --name NAME`. A one-language build hides heap use.
4. The build rewrites the changed species' line in `tools/derive/recipes/species-pins.json`. Only that
   species may differ in `git diff`; commit it with the row.
5. Run the grid again on the new build and check the height against `target`.

Other jobs, other tools:

| Job | Tool |
|---|---|
| Scale a loose model file uniformly | `python3 tools/models/resize.py MODEL TYPE FACTOR OUT` |
| Edit an imported model's mesh or clips | `python3 tools/models/edit.py --from BUILD get ID DIR`, then `put` ([README](../../tools/models/README.md)) |
| Walk and run speeds | `content/models/imports/pace.json`, applied by `tools/models/field_animations/pace.py` |
| A species' own field motion | its generator in `tools/models/field_animations/` |
| Motion sheets, bone list, foot slip | `tools/animstudio.py sheet`, `bones`, `metrics` (needs numpy and OpenCV) |
| A quick sheet of slots, textured | `python3 tools/animsheet.py MODEL OUT.png --type ID --alltim FILE.TIM --tex-type 0 --slots 0 2 4` |

`tools/animstudio.py` takes each model as `FILE.MMD:ID:FILE.TIM`. It reads the skeleton of the committed species
table, so for a species whose build gave it a different rig it fails with `unknown animation opcode`;
`preview.py` takes the rig from the build record and draws those too.

## Traps

- **Pins.** A size change alters the final model, so its pin in `species-pins.json` must move with it.
  `python3 tools/models/edit.py --from BUILD check ID --species-pins` says whether the pin matches the build.
- **Mesh cleanup.** A species listed in `content/models/imports/mesh-cleanup.json` has a reviewed final mesh.
  A row baked before the cleanup changes that mesh and the build stops with `surface repair requires the
  reviewed final TMD`. Give the row `"after_cleanup": true`; a row that already has it needs the new hash in
  `mesh-cleanup.json` instead.
- **Field overlays pinned to the old model.** The gait, pace and binding generators pin the model they were
  reviewed on. After `resize.py` or an `edit.py` edit that changes that input, they refuse it or put the old
  bones back. Run `edit.py repin ID MMD` before `put` (`--technique-inputs` after a proportion change, then
  `put ID MMD --force`), as the model tools README describes. A `sizes.json` row does not have this problem:
  it is baked after the overlay.
- **Technique pins.** A size change can also move a technique-source hash in
  `content/models/imports/models.json`; `edit.py repin ID MMD --technique-inputs` updates it.
- **Wrong picture.** A model file from an earlier build step (`BUILD/imported-models/ID.MMD`) has no size
  baked. Pass ids or names and let `preview.py` find the final model.

## Before the pull request

- Full-language build, then `python3 tools/heapcheck.py BUILD/exe-*/SLUS_010.32.elf.map`.
- `python3 tools/npc_originals.py BUILD` (the species may also stand in the world as an NPC).
- `python3 -m unittest tools.test_species_size tools.test_mesh_cleanup`.
- `python3 tools/models/edit.py --from BUILD check ID --species-pins`.
- A grid and the four angles of the result, and a motion sheet of the walk when the legs changed.
- A player-facing line in `web/content/changelog.json` in every language.
- One pull request per Digimon.

The preview commands, `resize.py`, the checks and the unit tests above were run as written when this page was
made. The build, `edit.py repin` and `put`, and the pace generators were not: follow their own documentation.
