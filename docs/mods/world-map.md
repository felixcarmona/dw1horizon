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
- Icon: 20x20, pixel art of ours in the look of the menu's own (16 colours, a black outline with a drop shadow, shaded): a
  folded map with a route and a red cross. The icon sheet (FI_INFO) has no room, so the two icons of the row and their
  colours are tables in `game_menu.c` that the menu uploads into the text area under its own text row each time it draws its
  text (rows 232..253, right of Year and Day); they are then drawn as the others are, as sprites. Selected, it blinks with
  the others: a second, lighter row of colours.
- Label: `WMAP_STR_OPEN`, translated with the other World Map texts, in the letters of the menu's own labels (the build's
  `pixfont.py` LABEL6: black, six rows, a light edge one pixel down and right). `modMenuLabels` (in `mod_world_map.c`, but placed in MENU by `overlay.ld`, where the letters
  cost nothing resident) makes the two labels as 32x7 cells each time MENU is read (`loadMenuOverlay`: the title, a save, a
  language change), into 114 bytes the executable keeps. A word with a letter the face does not have, or wider than 32
  pixels (Japanese, Chinese, an accented word), is drawn in the game's font instead, as are both until MENU has been read
  in the language shown.
- Flow: the entry reads MENU_REL like the Player page does (the menu stays up meanwhile), then `WMAP_REL.BIN` (the viewer's own
  overlay), calls `modWorldMap()`, and the menu redraws its text. No page is closed and reopened, so there is no blank frame on
  return. The viewer's code lies over the tail of EVL, so the Look page's magic is cleared and the next Look page reads EVL again.

## The Cheats entry

The Cheats menu (`mod_lab.c`, opened with SELECT while paused) has its own cell next to Map, with its own icon (a game pad) and label
(`CHEATS_STR_ENTRY`, copied from the OPTIONS switch's word in each language). The cell exists only when OPTIONS' CHEATS switch is
on, the only way the Cheats menu opens today (`modLabMenu` itself returns otherwise), so it is not reachable anywhere it was not;
SELECT opens it as before. With the switch off the cell is not in the cursor's order at all. Choosing the cell closes the player's
menu, and `handlePause` opens the Cheats menu a few frames later, where SELECT does: opened under the player's menu the Tamer
was not free, and the Cheats menu refused what it stages for after it closes (a travel, an evolution).

With Horizon Play's wide picture the Cheats menu's panel runs from beside tap mode's back button (every popup has it at the
same place, left of the 4:3 panels) to 40 pixels from the right side, clear of a phone's corners, and the dark ground behind
it covers the whole picture; a phone held upright shows the picture's 4:3 middle, and the panel is the console's. In tap mode a finger that moves up or down drags its
lists a row for every 18 pixels, and a tap counts when the finger lifts where it came down (`tapAimLab`, with the finger
read by `tapAimFinger` as the viewer does).

In tap mode a tap on any cell the menu shows opens it, Map and Cheats included (`tickGameMenu` tests each cell where
`renderGameMenu` draws it). The Cheats cell takes the place of the tab tap mode had at the right of the menu.

## What it shows

Two views, switched with L1.

**Area view.** One thumbnail per screen (the real background, about 1/12 scale) on a canvas that scrolls with the cursor. The D-pad
moves the cursor to the neighbouring screen in that direction. In tap mode a tap on a tile puts the cursor on it, and a tap on
a hint of the bottom bar (Island / Area, Enter, Close) does what its button does. A finger that moves drags the view (the outermost
places shown stay in the picture); moving the cursor brings the view back to it. With Horizon Play's wide picture the viewer
fills its whole width (the names stay where the console's picture has them, clear of a phone's corners).
- Links are yellow lines (two pixels wide, with a black edge). A link meets each tile at the tile's border, at the point nearest to the exit (the exit's place
  on its picture, projected to the border; the middle of the side for a scripted one), with a small white mark on a visited tile,
  and nothing is drawn over a picture, the two it joins included. Tiles that face each other (neighbouring cells) are joined by one
  straight line; the others travel only in the gutters between the tiles, orthogonally, with a penalty for bends and for gutters
  other links use, and in a gutter every link keeps its own track: parallel stretches of different links stay 4 pixels apart (3 clear),
  the ends on one side of a tile are 5 apart, and links of one place may share a track (a trunk with branches). Links between the same
  two places are one line. `tools/world_map_route.py` lays them out (`route`
  finds the gutters, `layout` the tangents, tracks and corners; the same code does the island's links) and `world_map.py check`
  fails when a link runs over any tile (as drawn with every place visited and with every one a "?"), when two parallel stretches
  of different links are closer than 4 pixels, or when a link needs a crossing it was not allowed (it reports the counts). The scripted
  Horizon links (the Birdramon flight from the canyon to the upper city) are routed like the others.
- Fog: a screen never entered shows only when it is one exit past one that was entered, as a dark tile with a "?" and the name
  "???". Links that give away the story (exactly one end is a screen the original game does not have, id 255 or above) are
  drawn only when both ends were entered.

**Island view.** One 30x24 tile per area (the `areas` of the table: the original game's zones and Horizon's new ones, on a
grid that follows the real geography), links between connected areas routed in the gaps, and the same fog rule: an area is
visited when any of its screens was, and shown as a "?" when it is one link past a visited one. The picture of a visited area is
the thumbnail of its representative place, shown only when the player has entered that very screen (else a plain tile, never an
unseen scenery). The pin (a red drop, its point at the tamer's spot in the area view, at the tile's centre in the island) is on the area the tamer is in. The top bar has the area's name; Confirm opens the area view on that
area (at the tamer if he is there). The hints at the bottom change with the view.

The island view shows every area as a 30x24 tile on a (40, 36) pitch: an area the player has visited shows a picture of a place
of it he has entered (the one he is in, else the first he entered), scaled; an area next to a visited one is a "?"; the Open hint
is only on a visited area, and Confirm on it opens the area view centred there. The grid is centred in the band between the bars.

The island view is the same code as the area view: its tiles are nodes of the same file (after the places) and its links follow
the places' links, so a view is "which nodes, which links".

## Where the data is

- `content/tables/world-map.json` (committed): the place of each screen on the map (grid cells) and the links. Made by
  `tools/world_map.py` (`links`, `layout`), reviewed by hand.
- `WMAP.DAT` (`ETCDAT/WMAP.DAT`, 304 sectors with the sceneries below and the area tiles) is made at build from the player's disc by the derive step `worldmap`
  (`tools/derive/steps/worldmap.py`): the thumbnails (4 bits a pixel, 16 colours each), the area tiles, the links' routes and where each
  end meets its tile. Its header is up to 8 sectors (the viewer's scratch). It carries nothing
  of the original that the player does not already have. The format is in the docstring of `tools/world_map.py`.
- The code is `src/main/mod_world_map.c`, the overlay `WMAP_REL.BIN` (`OVL_WMAP_BASE`, `config/us/overlay.ld`; `mods/patches/World-Map-*.patch`). It reads only the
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

The viewer is its own overlay, `WMAP_REL.BIN`, read at `OVL_WMAP_BASE` (0x80061000) when Map is confirmed, like the DUEL screen's:
`utils.h` `WMAP_REL`, `utils2.c` (`wmap_START`, name, offsets), `file_table_us.c`, `us.mk` (`OVERLAY += WMAP`), `overlay.ld`, and the
derive step (`facts.py`, `plan.py`) give it a copy per language like the other overlays (its words are in it). It lies above MENU
(which `main.ld` limits to OVL_EVL_BASE + 0x1000, ENDI's first two sectors and the viewer's base: the game-clear save reads MENU over ENDI, and
`start_ending` reads the whole of ENDI again before anything of it runs; the labels' letters, 736 bytes, took MENU past the first sector) and below FISH; nothing else is resident there during the field (EVL, ENDI,
EAB, FISH are read when used), except EVL's Look page tail, whose magic the viewer clears on return. Measured with 8 languages
(en, es, pt-br, fr, it, ca, zh-hans, zh-hant) on top of tap mode's menus: `MENU_REL.BIN` 59,344 bytes against its limit of 59,392
(48 free; 58,776 with en and es only, so each language costs about 95 bytes of menu text), `WMAP_REL.BIN` 9,228 bytes, with room up
to FISH. `main.ld` asserts both limits at link time. The release's other languages (ja, de, id) would add about 285 bytes of menu
text and overflow MENU by about 240 bytes (an estimate, not built): the remedies are one more sector for MENU with `OVL_WMAP_BASE`
moved up by the same amount, or moving `mod_lab` (about 8 KB) into an overlay of its own. The viewer's size is held down all the same (a second map in the
same code instead of a second viewer; each link end stored as an offset from its tile's centre, so the code does no geometry).

The names and the hints are drawn in the game's text area as any text is, then read back (`StoreImage`) and composed into the
picture's rows with the rest. Drawn as sprites from the text area straight onto the frame buffers they came out as plain
boxes on a phone's renderer.
