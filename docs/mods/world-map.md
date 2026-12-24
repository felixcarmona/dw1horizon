# World Map

SELECT on the Player tab (Triangle menu, Player) opens a map of the screens the tamer has entered. Triangle or Cross
(the game's cancel button, as OPTIONS' JAPANESE CONTROLS sets it) closes it and returns to the tab.

## What it shows

- One thumbnail per screen (the real background, about 1/12 scale) on a canvas that scrolls with the cursor. The D-pad moves
  the cursor to the neighbouring screen in that direction.
- A yellow dotted line for every exit, from the exit's own place on its thumbnail to the screen it leads to.
- A red pin on the screen the tamer is on; the top bar says "You are here" when the cursor is on it.
- Fog: a screen never entered shows only when it is one exit past one that was entered, as a dark tile with a "?" and the name
  "???". Links that give away the story (exactly one end is a screen the original game does not have, id 255 or above) are
  drawn only when both ends were entered.
- No label on the map itself: the screen's name is in the top bar.

## Where the data is

- `content/tables/world-map.json` (committed): the place of each screen on the map (grid cells) and the links. Made by
  `tools/world_map.py` (`links`, `layout`), reviewed by hand.
- `WMAP.DAT` (`ETCDAT/WMAP.DAT`, 266 sectors with the sceneries below) is made at build from the player's disc by the derive step `worldmap`
  (`tools/derive/steps/worldmap.py`): the thumbnails (4 bits a pixel, 16 colours each) and the exits' anchors. It carries nothing
  of the original that the player does not already have. The format is in the docstring of `tools/world_map.py`.
- The code is `src/main/mod_world_map.c`, linked at the end of MENU_REL (`mods/patches/World-Map-*.patch`). It reads only the
  header and the thumbnails of the screens on view (a 40-slot cache of 2 KB) into the world scratch, which is free while the
  Player tab is up, and leaves nothing behind: no heap, no VRAM beyond the two frame buffers it paints.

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

`SAVE_TAG_MAP_SEEN` (`0x0012`, 62 bytes: 48 of bits, bit n = screen n, then a u16 for each of the 7 places with sceneries) is not required: an older reader skips it. It is cleared when a game
starts or loads (new game, New Game+, a failed load), then read from the save. The room came from the species arrays
(see `docs/reference/save-format.md`).

## Memory

MENU_REL grows by about 6.9 KB. Its limit used to be the first sector of ENDI; it is now the third (`config/us/main.ld`):
the game-clear save reads MENU over ENDI, and `start_ending` (routine 0x35) reads the whole of ENDI again before anything of
ENDI runs. The title's UI sits above MENU's read, as before.

## Not done

The island view (L1) with one stamp per area, and the check of the scripted links of the Horizon-only screens, are not built.
