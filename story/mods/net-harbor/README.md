# Net Harbor

A post-game arc: a harbour town on the island's coast. This folder is phase 1, the **grey box**: the fishing patch and the
nine port screens with flat placeholder pictures. Nothing else of the arc exists yet (no NPCs, story, fights, recruits).

| Id | Screen | File | Donor | Blocks | Caption | Exits (warp: target screen / its warp) |
|---|---|---|---|---|---|---|
| 300 | Dock | DOCK01 | MAYO04B | 6x5 | Net Harbor | 0: Plaza / 0 |
| 301 | Plaza | PLAZ01 | MAYO01 | 6x5 | Net Harbor | 0: Dock / 0, 1: Tavern / 0, 2: Shipyard / 0, 3: Breakwater / 0 |
| 302 | Tavern | TAVN01 | ROOM05A | 4x3 | The Torn Net | 0: Plaza / 1 |
| 303 | Shipyard | YARD01 | OMOC02 | 5x4 | Shipyard | 0: Plaza / 2 |
| 304 | Reef | REEF01 | MAYO00 | 5x6 | Reef | 0: Breakwater / 1, 1: Cave mouth / 0 |
| 305 | Cave mouth | COVE01 | TUNN07 | 7x4 | Sea Cave | 0: Reef / 1, 1: Gallery / 0 |
| 306 | Deep Grotto | GROT01 | LEOM01 | 5x4 | Deep Grotto | 0: Gallery / 1 |
| 307 | Breakwater | BRKW01 | MAYO02_2 | 5x6 | Breakwater | 0: Plaza / 3, 1: Reef / 0 |
| 308 | Gallery | GALR01 | TUNN08 | 7x4 | Sea Cave | 0: Cave mouth / 1, 1: Grotto / 0 |

- `maps/harbor.py` makes all nine from their donors (read from the player's own disc at build time) and draws the flat
  pictures; the layout of each screen (floor, blocked, water, exits, in picture pixels) is its `SCREENS` entry. Real art
  replaces `draw()`; the floors and exits stay or are retraced on the art. Every arrival has y = 0.
- `screens/<id>-<name>.json`: each screen's declaration (caption, sound bank, weather group `drowned-shore`, day/night
  palettes on the exteriors). `tims8`/`tims4` must equal the donor's (docs/data/map_files.csv).
- Partner regions: the four exteriors like regions 4 and 9 (water species, Gomamon's line); the caves and interiors none.
- `dev/tokomon-hook.py`: Tokomon in Jijimon's house warps to the Dock (dev builds only).
- `make-recipe.py` makes `build/net-harbor-recipe.json` from `tools/derive/recipes/everything.json`: English only, the
  nine screens added, this hook instead of the island mod's. The shipped recipe is untouched.
- The fishing on the Dock (screen 300) is a decompilation patch in `mods/patches/` (see its index).
- Six sea fish (items 144..149): Digisardine (any bait), Digimackerel (to a Digisardine), Digituna (to a Digimackerel),
  Digipuffer (to a Digisardine, about 15-30 cm), Digimarlin (to a Digituna, 150-240 cm, the rarest) and Digisquid (any bait,
  bites only from 20:00 to 04:59, 25-45 cm). The table and bait ladder are in `src/main/fish.c`; the icons are plain placeholders.

Build and reach the Dock: `ISOS=<isos>/digimon-world SOURCE_ISOS=<isos> python3 -m tools.dev build --net-harbor --no-online-kits --name net-harbor`
(or `story/mods/net-harbor/build.sh`, which needs `tools.dev`'s prepared tree), then talk to Tokomon in Jijimon's house.

Pending: the reef's exit to the cave is always open (the tide gate comes with the story); one script per mod file when the
story arrives (a `.py` lowers into one script).

## Wild Digimon and heap

Wilds (`wild.dws`, all range 800, each at least 1100 from every arrival): Breakwater 3 Ebidramon; Cave mouth 3 Scorpiomon + 1
MarineDevimon; Gallery 3 MarineDevimon + 2 Scorpiomon. Measured with the full-language build (heap limit 197512 B):

| screen | cast | peak B | margin B |
|---|---|---|---|
| 307 Breakwater | Ebidramon | 103520 | 93992 (estimate) |
| 305 Cave mouth | Scorpiomon, MarineDevimon | 178528 | 18984 (estimate) |
| 308 Gallery | 3 MarineDevimon + 2 Scorpiomon | 187480 | 10032 (estimate) |

Unplaced NPC casts, `membudget.path_cost` against the same limit (every Digimon placed at once):
Dock Hookmon+Crabmon 36320 free; Plaza Gomamon+Syakomon+Otamamon 22328; Tavern Octomon 98328; Grotto MetalSeadramon 114272;
Reef ShellNumemon+Submarimon+Divermon -19368 (does not fit); Shipyard Hookmon+Gizamon x2+Gesomon -60632 (does not fit).

## First half of the story (prototype)

Source: `src/*.py` (one script per file), text in `text/en.json`, state in `src/state.py` (story bits 0x9041-0x9050 only; the
island mod holds flags 717-786, so flags 787-788 stay free).

Flow: after the game is cleared, Hookmon at Coela Point offers the boat to Net Harbor. On the Dock he sends you to fish a
Digisardine as bait; sleeping at the Tavern ends at dawn (hour 5) with thieves on the Dock and Plaza chase (feed Otamamon,
ring the bell for Gizamon B, fight Gizamon A); the Shipyard gang fight against Gesomon follows (a lost fight can be retried);
Crabmon then asks for a Digimackerel and, once given, moves to File City. His records board stands on the Dock and pays once
per sea fish (Digisardine, Digimackerel, Digituna) plus a Coral charm after all three.

Heap: casts are exclusive per stage through the presence conditions so `heap-later` counts only what can stand together
(margins in B: Dock 36320, Plaza 64704, Tavern 17224, Shipyard 20472; the Arena lobby is 6640 B short for Crabmon, which is why
the board stands on the Dock).

Not done: other languages; Crabmon is exempt from the city roster check (`STORY_SPECIES`).
