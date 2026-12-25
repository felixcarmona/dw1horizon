# World Map

The Triangle menu has its own entry, Map, that opens a map of the screens the tamer has entered. The game's confirm button
opens it and its cancel button closes it (Cross and Triangle, or Circle and Cross with OPTIONS' JAPANESE CONTROLS); the menu
comes back with the cursor still on Map.

## The Map entry

- Place: a new row at the bottom of the menu's icon grid, below Praise, Scold and Sleep, with Map under Praise and, when the
  player has the Cheats switch on, Cheats next to it. The top row is the game's own again (Fishing only with the rod; the
  short menu without it). Cursor: up and down move between the four rows by column (to the nearest cell on the left when the
  row is shorter), left and right walk the cells in reading order, both wrap; there is no dead cell. After the map closes the
  cursor is on Map again.
- Never greyed: it is open whenever the menu is.
- Icon: 20x20, hand-drawn pixel art of ours (a folded map with a route and a red pin), a small table in `game_menu.c` drawn as
  flat rectangles (the icon sheet has no room); it blinks with the others when selected.
- Label: `WMAP_STR_OPEN`, translated with the other World Map texts. Drawn like the neighbours' labels, in small pixel capitals
  (a 5x6 pixel face of ours, up to 6 letters, with its dark outline); a language whose word does not fit (Japanese, Chinese) falls
  back to the game's font in the same place.
- Flow: the entry reads MENU_REL like the Player page does (the menu stays up meanwhile), calls `modWorldMap()`, and the menu
  redraws its text. No page is closed and reopened, so there is no blank frame on return.

## The Cheats entry

The Cheats menu (`mod_lab.c`, opened with SELECT while paused) has its own cell next to Map, with its own icon (a game pad) and label
(`CHEATS_STR_ENTRY`, copied from the OPTIONS switch's word in each language). The cell exists only when OPTIONS' CHEATS switch is
on, the only way the Cheats menu opens today (`modLabMenu` itself returns otherwise), so it is not reachable anywhere it was not;
SELECT opens it as before. With the switch off the cell is not in the cursor's order at all. The cursor returns to the cell after
the menu closes.

In tap mode a tap on any cell the menu shows opens it, Map and Cheats included (`tickGameMenu` tests each cell where
`renderGameMenu` draws it). The Cheats cell takes the place of the tab tap mode had at the right of the menu.

## What it shows

Two views, switched with L1.

**Area view.** One thumbnail per screen (the real background, about 1/12 scale) on a canvas that scrolls with the cursor. The D-pad
moves the cursor to the neighbouring screen in that direction.
- Links are yellow dotted lines that leave a visited screen at its exit's own place on its thumbnail, or a "?" tile at its edge,
  and travel only in the gutters between the tiles, orthogonally with a few bends; links between the same two places are one
  line, and links on one road share their dots (they sit on the canvas' multiples of 5). The tool lays them out (`tools/world_map_route.py`,
  a shortest path on the lattice of gutters, with a penalty for bends) and `world_map.py check` fails if any link runs over a tile
  that is not one of its two ends (as the viewer draws it, with each end visited or as a "?" tile). The scripted Horizon links
  (the Birdramon flight from the canyon to the upper city) are routed like the others.
- A red pin where the tamer is on the screen he is on (his real position projected on the thumbnail); the top bar says "You are here"
  when the cursor is on it.
- Fog: a screen never entered shows only when it is one exit past one that was entered, as a dark tile with a "?" and the name
  "???". Links that give away the story (exactly one end is a screen the original game does not have, id 255 or above) are
  drawn only when both ends were entered.

**Island view.** One 30x24 tile per area (the `areas` of the table: the original game's zones and Horizon's new ones, on a
grid that follows the real geography), dotted links between connected areas routed in the gaps, and the same fog rule: an area is
visited when any of its screens was, and shown as a "?" when it is one link past a visited one. The picture of a visited area is
the thumbnail of its representative place, shown only when the player has entered that very screen (else a plain tile, never an
unseen scenery). The pin is on the area the tamer is in. The top bar has the area's name; Confirm opens the area view on that
area (at the tamer if he is there). The hints at the bottom change with the view.

The island view is the same code as the area view: its tiles are nodes of the same file (after the places) and its links follow
the places' links, so a view is "which nodes, which links".

## Where the data is

- `content/tables/world-map.json` (committed): the place of each screen on the map (grid cells) and the links. Made by
  `tools/world_map.py` (`links`, `layout`), reviewed by hand.
- `WMAP.DAT` (`ETCDAT/WMAP.DAT`, about 300 sectors with the sceneries below and the area tiles) is made at build from the player's disc by the derive step `worldmap`
  (`tools/derive/steps/worldmap.py`): the thumbnails (4 bits a pixel, 16 colours each), the area tiles, the links' routes and where each
  end meets its tile. Its header is up to 8 sectors (the viewer's scratch). It carries nothing
  of the original that the player does not already have. The format is in the docstring of `tools/world_map.py`.
- The code is `src/main/mod_world_map.c`, linked at the end of MENU_REL (`mods/patches/World-Map-*.patch`). It reads only the
  header and the thumbnails of the screens on view (a 40-slot cache of 2 KB, which holds the whole island's tiles too) into the world scratch, which is free while the
  menu is up, and leaves nothing behind: no heap, no VRAM beyond the two frame buffers it paints.

## Places with sceneries

A place whose screens are one spot with other scenery (the `groups` of the table) is one tile, and the tile shows the scenery
the player has: the screen they stand in, else the member they entered last (`modMapSeen` keeps it: the u16 after the bits),
else, in an old save, the first member they have visited, never one they have not seen (a later picture would be a spoiler).
`WMAP.DAT` packs every member's own thumbnail (a second u16[512] after the screen to node one: screen to sector), which is the
size of the file's growth. The groups are the upper File City (TWNA: 204 and 168-179, the start of a new game) and the lower
File City (TWNB: 180-203), which are two places joined by an exit; the Vault (310, 311), Mt. Infinity (312, 313) and the Great
Canyon's three spots the story gives a later scenery (129 and the Fallen Nest 366, 36 and the Stone Bridge 367, 42 and the
Canyon Crack 368). `modMapPlace` (map.c) lists them
and `tools/test_world_map.py` checks that it is the table's list.

## Save

`SAVE_TAG_MAP_SEEN` (`0x0013`, 62 bytes: 48 of bits, bit n = screen n, then a u16 for each of the 7 places with sceneries) is not required: an older reader skips it. It is cleared when a game
starts or loads (new game, New Game+, a failed load), then read from the save. The room came from the species arrays
(see `docs/reference/save-format.md`).

## Memory

The viewer is in the tail of MENU_REL. Its limit used to be the first sector of ENDI and is now six sectors past ENDI's base (ENDI's
three and, since tap mode's menus are in MENU too, the three after them, where the world has nothing; `config/us/main.ld`); the game-clear save reads MENU over ENDI, and `start_ending` (routine 0x35) reads the whole of ENDI again before
anything of ENDI runs. The title's UI sits above MENU's read, as before. The viewer's size was held to that limit (a second map in the
same code instead of a second viewer; each link end stored as an offset from its tile's centre, so the code does no geometry).
