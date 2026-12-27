# Net Harbor

A post-game arc: a harbour town on the island's coast. The whole story is in place on the **grey box**: the nine port
screens still have flat placeholder pictures and the new items plain placeholder icons.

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

Source: `src/*.py` (one script per file), text in `text/en.json`, state in `src/state.py` (story bits 0x9041-0x9064; the
island mod holds flags 717-786, so flags 787-788 stay free).

Flow: after the game is cleared (trigger 50), Hookmon at Coela Point offers the boat to Net Harbor. On the Dock he sends you
to fish a Digisardine as bait for the big net; sleeping at the Tavern ends at 05:30 with thieves on the Dock and the chase
(feed Otamamon in the Plaza, who gives the sardine back; ring the bell for Gizamon B; fight Gizamon A on the Dock, which can
be fled and retried); the Shipyard gang fight against Gesomon follows (a lost fight can be retried); Crabmon then asks for a
Digimackerel and, once given, joins File City. His records board stands on the Dock and pays once per sea fish
(all six) and gives a Coral charm after all six; it shows the Pier record of each in cm.

- The four screens with NPCs need `"reads_digimon": true` in their JSON (MAP flag 0x80): without it the game never reads
  the screen's Digimon and the NPCs are invisible and silent. The backend refuses a new screen without it.
- Fishing needs the Old Rod (trigger 45, from the original game). Hookmon hands a player without it his spare one, and
  says the partner must be awake (FISH does nothing while it sleeps).
- Gesomon is 3200 HP, 580 offense, 360 defense, 300 speed; the two Gizamon 650 HP, 300 / 230 / 300. Alone (both Gizamon
  already dealt with) Gesomon lost to a partner with 4333 HP, 436 offense and 324 defense, which kept 567 HP. The full
  gang of three is meant for a partner of about 4500 / 500 / 400.

Casts are exclusive per stage through the presence conditions, so `heap-later` counts only what can stand together (the
heap table is under the second half).

Where Crabmon's board stands: after the game is cleared every way into the Arena lobby leads to screen 223 (208 is the
lobby before that), and 223 always loads Greymon, Airdramon and VirusGreymon. Crabmon adds 80088 B to any screen
(`path_cost`); margin with him on each File City building, in B: 223 Arena lobby -6640, 208 70568 (not visited after the
game), 209 Treasure Hunt 6216, 211 Item Keeper 13896, 213 Centar Clinic 53944, 214 Restaurant 56464, 215 23536, 216 Item
Shop -4200, 217 Secret Item Shop 5736, 205/206/218 Jijimon's house 19304/32528/35024, 207 Birdra Transport 19648, 235
Curling 59032. The Restaurant and Treasure Hunt are kept for the arc's other two recruits, so the board stays on the Dock.

Not done: other languages; Crabmon is exempt from the city roster check (`STORY_SPECIES`).

## Second half of the story

After the gang: the Plaza bell rings once between 16:00 and 03:59 (on the Dock, Plaza or Reef) and the tide goes out
(`LOW_TIDE`). On the Reef, the pools (use tile) give Divermon's brass plate (`PLATE`, script state, not an item); he
recruits on talk and Submarimon takes his place as a taxi to the Cave mouth. The Reef's way to the caves opens only with
`REEF`; after the party the clock decides (closed 21:00-03:59 and 09:00-15:59). In the Deep Grotto a sea fish thrown in
the pool calls MetalSeadramon (6000 HP); a Digituna calls him weakened (5000 HP). Beaten, he gives the anchor back to
Hookmon; the party at the Tavern pays 5000 bits and the Abyss Scale (item 150, evolution item Ultimate -> MetalSeadramon),
then Octomon asks for a Digisardine, a Digimackerel and a Digituna and joins File City. In the Restaurant (214/215) he
cooks a fish the player brings and the partner eats it at once: small fish discipline +15, medium happiness +20, large
tiredness -50 and happiness +15 (Digicatfish, Digituna, Digimarlin large; DigiTrout, Digiseabass, BlackTrout, Digimackerel
medium). After the party Whamon in File City offers Net Harbor and the Dock offers Whamon home. Four chests (Shipyard,
Breakwater, Cave mouth, Gallery) and seven ground pickups (save IDs 502-508 in `content/ground-items.json`).

Music: the exteriors play Coela Point's track (1), the Tavern and Shipyard Factorial Town's (22), the caves Secret Beach
Cave's (26).

Heap (`story-heap`, English build, limit 197512 B; only 5, 214 and 215 are measured, the new screens are estimates):

| screen | worst cast | margin B |
|---|---|---|
| 215 Restaurant | Garurumon, Giromon, Octomon | 4440 |
| 308 Gallery | Scorpiomon, MarineDevimon | 10032 |
| 302 Tavern | Gesomon, Hookmon | 14136 |
| 305 Cave mouth | Scorpiomon, MarineDevimon | 18984 |
| 303 Shipyard | Gizamon, Gesomon | 20472 |
| 306 Deep Grotto | MetalSeadramon, Hookmon | 29224 |
| 304 Reef | ShellNumemon, Divermon | 35424 |
| 300 Dock | Crabmon, Hookmon | 36320 |
| 214 Restaurant | Garurumon, Octomon | 37368 |
| 5 Coela Point | Coelamon, Hookmon | 50648 |
| 301 Plaza | Gomamon, Syakomon | 64704 |
| 168 File City | (Whamon's ferry option) | 69992 |
| 307 Breakwater | Ebidramon | 93992 |

Divermon's home would be the Treasure Hunt (209), but with him it does not fit (78 KB free for a new slot, he needs about
103 KB), so he is not placed in the city yet. Crabmon's board stays on the Dock (`src/dock.py`).

