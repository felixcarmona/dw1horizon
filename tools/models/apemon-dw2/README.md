# Apemon with the Digimon World 2 model (work in progress, not in the game)

Nothing here is used by the build: the in-game Apemon is unchanged.

- `species.json`: the species record of the automatic conversion of Digimon World 2's `M207HANU`
  (`tools/dw2mmd.py`, Tyrannomon as animation donor).
- `rig.py`, `preview.py`: put the current Apemon's walk, run, battle idle, hit, victory and faint on that model
  and render the side-by-side preview. Run from the repository root, with the converted `Apemon.MMD` and
  `Apemon.TIM` in `build/ape-dw2/` and a finished build in `build/council`:
  `python3 tools/models/apemon-dw2/preview.py OUT.mp4 SHEET.png`

Left to do: write those movements into the model, give Quick Slash, Blade Throw, Armor Break, War Stance and
Cross Cutter an animation, restore the dropped effect attach point, wire it into the build and test it in game.

`animations.json` records the technique/clip mapping and speeds agreed so far (the four sword techniques are 2.25x faster than the first version).
