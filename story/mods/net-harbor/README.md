# Net Harbor

A post-game arc: a harbour town on the island's coast. The whole story is in place. All nine port screens have their
pictures (the Reef at high and low tide; `art/`, see its README). The sea fish and the Abyss Scale have their drawn icons.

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
- The fishing on the Dock (screen 300) is a decompilation patch in `mods/patches/` (see its index). The Pier has its own
  water test: a cast onto the quay, or into the strip of water just off it where the pool's fish never come, comes back to
  the rod as a cast onto the shore does on the lake's screens.
- Six sea fish (items 144..149), food the partner eats from the bag (prices and effects in `content/items/`): Digisardine (any
  bait; 40 bits, energy +6, tiredness -5), Digimackerel (to a Digisardine; 80, energy +12, happiness +3), Digituna (to a
  Digimackerel; 1500, energy +48, weight +3), Digieel (148, to a Digisardine, 10 %, 40-90 cm; 800, energy +24 and cures
  sickness), Digimarlin (to a Digituna, 150-240 cm, the rarest; 6000, energy +30, lifetime +4 h, discipline +5) and Digisquid
  (any bait, bites only from 20:00 to 04:59, 25-45 cm; 250, energy +18, tiredness -15). The table and bait ladder are in
  `src/main/fish.c`; the icons are drawn (`content/item-icons/144..149.txt`) and the Pier shows the caught fish's own icon.
  The Digieel replaced the Digipuffer in the puffer's place (same bait; its bite went from 14 to 10 % so a Digisardine spent
  as bait is worth about what it was with the puffer at 600 bits).

Build and reach the Dock: `ISOS=<isos>/digimon-world SOURCE_ISOS=<isos> python3 -m tools.dev build --net-harbor --no-online-kits --name net-harbor`
(or `story/mods/net-harbor/build.sh`, which needs `tools.dev`'s prepared tree), then talk to Tokomon in Jijimon's house.


## Wild Digimon and heap

Wilds (`wild.dws`, range 800, each at least range + 300 from every arrival): Breakwater 3 Ebidramon (one at the south entrance,
the west and north ones with range 500; walked from the Plaza to the east chest: one fight, the chest opened); Cave mouth 3 Scorpiomon + 1
MarineDevimon; Gallery 3 MarineDevimon + 2 Scorpiomon. With the English build (heap limit 197512 B):

| screen | cast | peak B | margin B |
|---|---|---|---|
| 307 Breakwater | Ebidramon | 103520 | 93992 (estimate) |
| 305 Cave mouth | Scorpiomon, MarineDevimon | 178528 | 18984 (estimate) |
| 308 Gallery | 3 MarineDevimon + 2 Scorpiomon | 187480 | 10032 (estimate) |

Unplaced NPC casts, `membudget.path_cost` against the same limit (every Digimon placed at once):
Dock Hookmon+Crabmon 36320 free; Plaza Gomamon+Syakomon+Otamamon 22328; Tavern Octomon 98328; Grotto MetalSeadramon 114272;
Reef ShellNumemon+Submarimon+Divermon -19368 (does not fit); Shipyard Hookmon+Gizamon x2+Gesomon -60632 (does not fit).

## Difficulty, measured with live fights

English build, NORMAL, no enemy stat forced; harness `build/nhp` (not committed): a reference partner is set on the
save's partner and fights on Auto. `just` = 800 in every stat, 8005 HP / 9520 MP, Megaton Punch, Buster Dive,
Spinning Shot; `comfy` = 1150 / 800 / 700 / 700, 9000 / 9000, Thunder Justice, Buster Dive, Megalo Spark.
Mt. Infinity's wild Vermilimon, for comparison: 4200 HP, 680 / 350 / 190, 1900 bits.

| fight | sheet (HP, off / def / spd, bits) | partner | won | seconds | partner HP left |
|---|---|---|---|---|---|
| Shipyard gang | Gesomon 3500, 1000 / 470 / 540, 1600 + 2 Gizamon 1300, 690 / 350 / 470, 570 | just | 9 / 10 | 69-124 | 702-4507 (lost 44-91 %, median 55 %) |
| Breakwater, one per slot (earlier positions) | Ebidramon 3800, 650 / 400 / 300, 1700 | just | 3 / 3 | 70-221 | 6557-7164 |
| Breakwater, Plaza to chest (final positions) | same | just | 1 / 1 | 162 | 6518 |
| Cave mouth, slots 0-2 | Scorpiomon 4000, 680 / 420 / 250, 1800 | just | 4 / 4 | 68-203 | 3344-7489 |
| Gallery, slots 0, 2, 4 | MarineDevimon 4200, 720 / 400 / 500, 1900 | just | 2 / 3 | 162-202 | 1563-1993 (lost one) |
| MetalSeadramon, sea fish | 6000, 900 / 700 / 800, 2700 | comfy | 4 / 5 | 76-133 | 3796-4589 |
| MetalSeadramon, sea fish | same | just | 0 / 5 | 109-170 | 0 (boss left 3059-6424 of 8460) |
| MetalSeadramon, Digituna | 3750, 800 / 700 / 800, 1700 | just | 5 / 5 | 91-138 | 1913-6327 (lost 21-76 %, median 63 %; boss starts at 3900) |
| same, sheet forced on the earlier disc (see below) | same | just | 9 / 10 | 92-191 | 450-5218 (lost 35-94 %, median 68 %; boss left 1308 of 3900 when lost) |

Shipyard gang settings tried before (just): Gesomon 3200 / 580 / 360 / 300 with Gizamon 650 / 300 / 230 / 300: 5 of 5, lost
about 6 %; 3500 / 700 / 400 / 450 with 1000 / 480 / 300 / 400: 5 of 5, lost 12-38 %; 3500 / 950 / 450 / 520 with 1300 / 650 / 340 /
460: 10 of 10, lost 19-86 % (mean 50 %); 5000 / 1000 / 500 / 550 with 1600 / 750 / 400 / 480: 0 of 5 (above 3500 HP NORMAL's
late-game step shows Gesomon at 6250).

Digituna settings tried before (just, six fights each unless said): 5000 HP / Offense 900: 1 of 5; 4500 / 900: 1; 4250 / 850: 1;
4000 / 800: 5. Ten fights each, Offense 800 (the sheet's HP; the boss's Defense 700 and Speed 800 unchanged), each sheet forced
onto the boss of a disc built with 4250: 4250: 4 of 10 (the earlier six gave 3); 4000: 5 of 10; 3850: 6 of 10; 3750: 9 of 10, kept
and confirmed unforced on the rebuilt full-language disc (the first row: 5 of 5, so 14 of 15 in all). A partial try of 3800 gave 3
of 4. The result moves steeply with the boss's Offense: the partner on Auto falls at about two minutes either way.
Bits follow about 450 per 1000 HP.

## First half of the story (prototype)

Source: `src/*.py` (one script per file), text in `text/en.json`, state in `src/state.py` (story bits 0x9041 and 0x9043-0x906B, BAIT being 0x906B since 0x9042 is Jijimon's Elecmon news; the
island mod holds flags 717-786, so flags 787-788 stay free).

Flow: after the game is cleared (trigger 50), Hookmon at Coela Point offers the boat to Net Harbor. On the Dock he sends you
to fish a Digisardine as bait for the big net; sleeping at the Tavern ends at 05:30 with thieves on the Dock and the chase
(feed Otamamon in the Plaza, who gives the sardine back; ring the bell for Gizamon B; fight Gizamon A on the Dock, which can
be fled and retried); the Shipyard gang fight against Gesomon follows (a lost fight can be retried); Crabmon then asks for a
Digimackerel and, once given, joins File City. He then lives in the Arena lobby (223, the lobby after the game is
cleared; `src/city-arena-lobby-223.py`) with his records board: it pays once per sea fish (all six), gives a Coral charm
after all six and shows the Pier record of each in cm. Before he joins he stands on the Dock.

- The four screens with NPCs need `"reads_digimon": true` in their JSON (MAP flag 0x80): without it the game never reads
  the screen's Digimon and the NPCs are invisible and silent. The backend refuses a new screen without it.
- Fishing needs the Old Rod (trigger 45, from the original game). Hookmon hands a player without it his spare one, and
  says the partner must be awake (FISH does nothing while it sleeps).
- Gesomon is 3500 HP, 1000 offense, 470 defense, 540 speed; the two Gizamon 1300 HP, 690 / 350 / 470. The gang of three
  is meant for a partner of about 800 in every stat (see the table under the second half).

Casts are exclusive per stage through the presence conditions, so `heap-later` counts only what can stand together (the
heap table is under the second half).

How the two city recruits fit: 223 always loads Greymon, Airdramon and VirusGreymon, and 209 Gabumon and Drimogemon, so a
full Crabmon (80 KB) or Divermon (98 KB) did not fit. On those two screens they only stand and talk, so the C patch
`Net-Harbor-talk-only-NPCs-...` lists them in `NPC_TALK_ONLY` (screen, type): there their model also drops the battle and
technique animations (slots 34 and up; 32 and 33 stay), in the field only (a cup on the lobby screen loads its opponents
with every animation). Crabmon is 56168 B resident on 223, Divermon 61528 B on 209; the heap check reads the same table
(`tools/derive/facts.py` `npc_talk_only`, `membudget.talk_only`).

Crabmon is exempt from the city roster check (`STORY_SPECIES`).

## Second half of the story

After the gang: the Plaza bell rings once between 16:00 and 03:59 (on the Dock, Plaza or Reef) and the tide goes out
(`LOW_TIDE`). On the Reef, the pools (use tile) give Divermon's brass plate (`PLATE`, script state, not an item); he
recruits on talk and Submarimon takes his place as a taxi to the Cave mouth, at once at the end of that scene (Divermon's
model is unloaded first: the Reef's heap holds ShellNumemon and one of the other two). Divermon then lives in the Treasure Hunt (209,
`src/city-treasure-hunt-209.py`), beside Drimogemon: for 2000 bits he goes out to sea and the next day (or later) brings
one find (a sea fish, recovery items, a Digituna, now and then a rare one); the day is kept in triggers `DIVE_DAY1..16`. The Reef's way to the caves opens only with
`REEF`; after the party the clock decides (closed 21:00-03:59 and 09:00-15:59). In the Deep Grotto a sea fish thrown in
the pool calls MetalSeadramon (6000 HP, 900 / 700 / 800, 2700 bits); a Digituna calls him weakened (3750 HP, Offense 800, 1700 bits). Beaten, he gives the anchor back to
Hookmon; the party at the Tavern pays 5000 bits and the Abyss Scale (item 150, evolution item Ultimate -> MetalSeadramon),
then Octomon asks for a Digisardine, a Digimackerel and a Digituna and joins File City. In the Restaurant (214/215) he
cooks a fish the player brings and the partner eats it at once: small fish discipline +15, medium happiness +20, large
tiredness -50 and happiness +15 (Digicatfish, Digituna, Digimarlin large; DigiTrout, Digiseabass, BlackTrout, Digimackerel,
Digieel medium). Quick care lists the six sea fish after the ordinary food (patch `Quick-care-Net-Harbor-s-sea-fish-...`,
main executable +8 B), so its cursor does not start on a Digituna kept for the Grotto or Octomon. After the party Whamon in File City offers Net Harbor and the Dock offers Whamon home. Four chests (Shipyard,
Breakwater, Cave mouth, Gallery) and seven ground pickups (save IDs 502-508 in `content/ground-items.json`).

After the gang and after the party (text and existing models only, no new state): Otamamon carries boxes by the
fish-hall tables in the Plaza (a fifth NPC, from `GANG` on); Syakomon sells nothing until the party, then opens the
game's shop (Meat, Small and Medium Recovery, MP Floppy, Bandage, Portable Potty); Gomamon, ShellNumemon and the two
Gizamon (who stay in the Shipyard after the gang's fight) have lines of their own; the Dock's big net says the sardine
is gone after dawn and is heavy with fish after the party.

Music: the exteriors play Coela Point's track (1), the Tavern and Shipyard Factorial Town's (22), the caves Secret Beach
Cave's (26).

Heap (`story-heap`, English build, limit 197512 B; only 5, 214, 215, 223 and 209 are measured, the new screens are estimates):

| screen | worst cast | margin B |
|---|---|---|
| 215 Restaurant | Garurumon, Giromon, Octomon | 4440 |
| 223 Arena lobby (after the game) | Airdramon, Greymon, VirusGreymon, Crabmon, Hagurumon (#465) | 12464 |
| 209 Treasure Hunt | Gabumon, Drimogemon, Divermon | 19088 |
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

223 and 209 are measured (`story-heap`, actual archive bytes) and have one setup at every hour; their scripts load no
model. A cup started from the lobby runs on screen 223 but frees the lobby's Digimon first (`removeMapEntities`), so
Crabmon is never loaded with the cup's models.

With all eleven languages (`python3 -m tools.dev build --net-harbor --lang en,es,pt-br,fr,de,it,ja,ca,zh-hans,id,zh-hant`)
the limit is 196696 B, 816 less: every margin above is 816 B smaller (215: 3624, 223: 11648, 209: 18272, 308: 9216;
screen 115, not the arc's, keeps 944). That build links with the overlay asserts as they are (FISH 0xc7d8 B, 40 B
short of MURD's place in whole sectors; MENU 0xe7d4 B, 44 B short of ENDI's first sector). The arc's lines and item 150
exist in all ten other languages, and the Chinese audit (`python3 -m tools.chinese audit`, without `--draft`) passes
for both Chinese variants; the full-language disc was booted and the Dock talk checked in Spanish, Japanese and
Simplified Chinese.

