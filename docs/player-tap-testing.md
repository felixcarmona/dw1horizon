# Testing tap mode, scene by scene

Tap mode (`horizon-play --tap`, the "Tap mode" patch) has to work with a click or a finger alone, in every scene of the
game. This page says how each scene is reached in the emulator without a person, what to click, and what was seen.
Use it whenever a scene is added or one of them changes.

## How taps reach the game

The host writes the pointer to a block of RAM at `0x807F0000` (`TapBlock`: x, y, down, a sequence number, the picture width) and
the game writes back a context word, `b->game`, that tells the host what is on screen:

| Bit | Meaning |
| --- | --- |
| 1 | the game is alive and reads taps |
| 2 | a text box is up |
| 4 | a list menu is up |
| 8 | a UI screen (bag, status, shop...) |
| 16 | the scene owns the taps (`modTapOwn()` this frame): the host sends nothing |
| 32 | a battle |
| 64 | the Tamer can walk |

Rules that follow: with none of 2, 4, 8, 16 or 64 set (minigames and scenes) the host is in *pad mode*: a drag is a held
direction and a tap is Confirm. With a text box up and no 16, a tap is Confirm. A scene that wants real positions calls
`modTapOwn()` each frame and reads `modTapPress(&x, &y)` (screen pixels, the picture's centre is 0,0, so add 160 and 120
for the 320x240 grid) or `modTapPressRaw` when a text box stays up under it (egg box, script choice menus). Battle loops
call `modTapContext()` themselves, because they do not go through the main loop.

Design rules: no swiping, no long press; no drawn pad buttons; every popup has the same back button "<" in the picture's top left corner (under the Player menu's button), drawn by the game (only
with tap mode on), and a tap outside closes it; dialogue boxes, Yes/No boxes and the Horizon Play menu have no X.

## The tool

`tools/player/taptest.sh SCENE FRAMES OUT.png "CLICKS" [EXTRA_PRESS]` boots the game headless (xvfb), loads a save,
warps to a scene by poking RAM at frame 3400 (the addresses are read from the build's linker map, because they move on
each build), sends the clicks, and writes one screenshot of the last frame. Look at it, then run again with other FRAMES
and more clicks to go on: there is no interactive session, so a long walk is the same command with a longer click list.

Needs four variables: `BUNDLE` (output of `tools/player/build.py`), `CUE` (the disc built with the patches), `SAVES`
(a folder with a memory card that holds a started game, and `settings.txt` with `tap_mode 1`) and `ELFMAP`
(`build/<name>/.../SLUS_010.32.elf.map` of that same build). Clicks are `frame:x:y:len[:x2:y2]` in window pixels
(768x576; a drag ends at x2:y2). Pad presses are `frame:mask:len` (8 = Confirm). `HZ_TAP_DEBUG=1` prints the context
bits. Look at screenshots yourself; a screenshot that did not change after a tap is the failure signal.

Window pixel to game pixel: `x_game = wx / 768 * 320`, `y_game = wy / 576 * 240` (add or remove the 160/120 centre).

## Scenes

Times are frames in the run (60 per second of game time). After a rebuild every timing can shift by a few hundred
frames: take a shot before sending the next tap.

| Scene | Reach it | Tap it |
| --- | --- | --- |
| Field, walking | `forest` | tap the ground: the Tamer walks there; tap a Digimon or NPC: walks and talks |
| Wild battle | `forest`, then `4700:230:380:4,5600:165:390:4,5900:165:390:4` | order icons top-left; tap anywhere for FINISH; menu button top right pauses |
| Egg box | `egg`, taps at 7000, 7100, 7250 (text), 7450 (egg) | tap an egg to pick, tap again to take; "Random egg" label (window 290:353) takes a random one, verified 2026-12-16 (taps 7000, 7100, 7250, then 7450:290:353) |
| Fishing | `fish`, tap the Fish row of the bag | bait menu rows, X closes; cast and reel by taps |
| Script choice menus (talk to anyone) | any talk | tap a row: it is picked; tap the same row: it is confirmed |
| Card machine | `duel`, pad Confirm at 4800 (`,4800:8:6`) opens the talk; rows at window y 453, 487, 520; taps 5100, 5300, 5500 ... on the row 2 ("Play a duel"), then the next questions | see "Card duel" |
| Card duel | machine menu "Play a duel" > "Play the machine" > Easy | tap a hand card to pick it, again to play; "Battle!" / "New hand" by tap; a tap on an attack row (window y 130, 170, 210) throws it; any tap at the end |
| Green Gym training | `gym`, pad Confirm at 4800 | row menus, slot machine tap = Confirm |
| Evolution | pokes: `EVOLUTION_TARGET`, `IS_SCRIPT_PAUSED=1`, `PARTNER_STATE=0x0d`, `TAMER_STATE=0x0006` at frame 4000 on `forest` | it plays by itself (no input); the Tamer-level text box after it closes by a tap |
| Shop, save machine, cheats | see the table below for what was verified | |

A full working duel run to the second round is, from `duel` with `,4800:8:6`:
`5100:300:487:6,5300:300:487:6,5500:300:487:6,5700:300:487:6,5950:300:520:6,6100:300:487:6,6350:300:520:6,6900:300:487:6,7100:300:453:6,7400:300:453:6,7600:300:453:6,7800:300:453:6,8000:300:453:6,8200:300:453:6`
(machine start), then `8700:180:440:6,8900:180:440:6` (place a card), `9300:300:440:6,9500:300:440:6,9700:120:548:6,9900:120:548:6`
(evolve and Battle!), `10700:300:130:6` (attack) and repeated `340:548` (No support) and `300:130` taps.

### Finding a map

`map:HHHH` takes the game's screen index times 256, in hex (NOT the id of `docs/data/map_names.csv`): Item Shop = `map:d800`,
Secret Item Shop = `map:d900`, Arena Lobby = `map:d000`, Jijimon's house = `map:da00`, Native Forest = `map:0000`,
Green Gym = `map:7000`. `ELFMAP` of a build is `build/<name>/exe/SLUS_010.32.elf.map`. `POKES="frame:addr:value,..."` adds
pokes to a run (cheats on: `3400:<MOD_OPT_CHEATS>:01`); `PYTHON` must be the venv python (PIL). Presses use button ids (Start=3,
Select=2, Confirm=8, Up=4, Down=5, Left=6, Right=7), not masks. Each run works on its own copy of `SAVES` (the game writes the card and settings, and a run that changed them broke the next one). Four runs at a time work; eight at once give broken screenshots. Taking a
screenshot grid of several maps (4 runs, then paste the PNGs into one image) is the fast way to look for a scene.

Shop list and amount box (verified): the Item Shop `map:d800` has no keeper in the usual save, so fake one with pokes at 3300
(Patamon recruited: byte `SCRIPT_STATE+245+28` = 0x80; met: `SCRIPT_STATE+245+8` = 02; intros var `SCRIPT_STATE+0x159+26` = 3;
keeper var `+25` = 0; hour 6 via `HOUR`/`MINUTE`); the helper is the `sp.sh` idea: click `4800:120:250:4`, pad Left `5300:6:40`,
Up `5400:4:40`, Confirm `5600:8:6,5800:8:6,6000:8:6`; list up by about 6300. Row taps at window y 96 + 48 per row, first tap marks,
second opens the amount box; there four buttons the game draws at the box's right (minus 583:210, plus 583:266, cancel 583:326, buy 583:392) change the amount, cancel or buy; a tap outside the
box cancels too (3 Medium Recovery bought: 123456 to 121956). A tap outside the list closes it.

Arena cup list (verified): `map:d000` with SAVES = the cup save, pokes that put the Tamer at the device and set the hour (position
pokes use `TAMER_POSITION_DATA+0x78` and `TAMER_ENTITY+0x10`, the hour `HOUR`/`MINUTE`; take every address from the build's own map: a
build shifts them), then taps at window y 132 + 33 per row (list on screen by about frame 7700).

Card machine deck editor (verified): `duel` scene is NOT enough: use pad Confirm `,4800:8:6,5100:8:6`, tap row 2 twice (`y 487`), tap
through "practice duel / No need" (row 2) and "What now?", then "My deck" (row 2, two taps): the editor opens by frame 8000.

Deck editor from the current build (verified): the machine needs arrival entry 1 and the duel progress flag set, or Confirm talks to nothing:
`EXIT=01 POKES="3400:<SCRIPT_STATE+0x159+162>:01" taptest.sh duel 7300 OUT.png "5500:300:487:6,5700:300:487:6,6000:300:487:6,6300:300:487:6,6500:300:487:6" ",4800:8:6,5100:8:6"`
(menu up by 5400, taps: duel twice, "What now?", My deck twice; editor open at 7300). The right foot (tap at 650:568) refuses with "A deck holds 30 cards" at 29 and leaves the editor at 30.

Ending (verified on the one-language build: credits at 12000, title screen by 17000): `POKES="4500:<MAP_COLLISION_DATA+7253>:33" taptest.sh map:ec00 17000 OUT.png "<384:300:6 every 150 frames from 5000 to 8850, 9200:190:247:6,9400:190:247:6 (No on the save box), then 384:300:6 every 150 from 9700>"`.

Cheats menu (verified): with `MOD_OPT_CHEATS` on, press Start (`,5000:3:20`), then a tap on the paused screen opens it
(`5600:384:288:6`); a tap on a row marks it, a tap on the marked row opens it, the X (`730:18`) or a tap outside goes back.
The lab menu runs its own loop, so it calls `modTapContext()` itself; any new menu with its own loop must too, or the host
adds a Confirm to every tap.

Gym slot machine (verified), `gym` with `,4800:8:6`: `5300:300:487` closes the sign, menu up by 5450 (rows y 454/487/520:
`5450:300:454,5600:300:454` starts training), training list `5800:300:486,5950:300:486` ("Bonus Try training" = slot machine);
taps at `300:300` every ~100 frames stop the reels; the session ends by about 7100. A plain tap acts as Confirm in the minigame.

Battle icons (verified): in a wild battle (up by 6000) a tap at 6050 on an order icon sets it (green icon at window 160:84 =
Distance, blue 130:60 = Moderate). FINISH by tap in a wild battle is verified (2026-12-16): forest recipe above, pokes `MOD_OPT_CHEATS`+`MOD_OPT_FULL_FINISHER` = 1 at frame 3400, tap at 7300, RAM dump shows FINISHING_ENTITY set and BTL_FINISHER_TIMER 55 (addresses shift each build: read the elf map). The battle handlers call `modTapOwn()` so a visible text row ("Auto") cannot swallow the tap.

Popups (verified, forest scene): the Horizon Play menu opens with the on-screen triangle at window (716,40) at 5000 (Start and
Select only show Pause); icons Item (296,254), Digimon (380,254), Player (468,254), tap at 5500 and 5700. Every popup draws the X
and closes with it; the bag, its option box and sort box also close with a tap outside; full-screen pages (Status, Player, Chart,
City) have no outside. Player tabs: Chart (272,40), Cards (532,40), City (662,40). Feeding by tap verified (2026-12-16): `forest`, taps `5000:716:40:4,5500:296:254:4` (bag), `6000:150:152:4` + `6250:150:152:4` (Giant Meat: select, option box with X), `6500:120:210:4` + `6700:120:210:4` (Use: select, confirm); the bag closes and the hunger bar fills.

## Adding a scene

1. Find how the game reaches it (a map id, a script flag, a poke). Add a case to `taptest.sh` with that poke.
2. Make the scene read taps: `modTapOwn()` every frame it is up, then `modTapPress` / `modTapPressRaw`; hit-test in the
   same coordinates it draws in. Do not draw buttons of its own; a popup uses the game's back button.
3. Run it, look at each screenshot, and add the row here with what was and was not verified.

## Status

Verified by taps alone in the emulator: title menus, field walking, talks and their choice menus, fishing bait menu,
wild battle start, battle order icons, egg box, curling, the Green Gym session, the card duel from the machine to the
second round, the save machine menus, evolution scene, arena registration and fight, the cheats menu, the arena cup list (tap marks a row, a second tap enters, a tap outside leaves), the deck editor (tap picks a card, a tap on the picked card adds a copy or removes one when full, the big card removes, the title bar turns a page, the left foot leaves). the shop list and amount box. FINISH by tap in a wild battle is verified. Random egg and feeding by tap also verified. Not verified or not done: VS cup (two players, not applicable). The deck editor's right foot and the ending run are verified (recipes above); Mojyamon no longer has an amount box,
anything not listed above. Update this list when a scene is run.

Card machine pack box (verified): `duel2.sh`-style run (`duel` scene, pad Confirm `,4800:8:6,5100:8:6`, bits poked to 999999 with
three byte pokes at MONEY, MONEY+1, MONEY+2 = 40, 42, 0f), tap row 1 "Give it a try" (`5500:300:453`), the amount box opens by 5900;
plus `538:313`, minus `363:313`, cancel `540:182`, buy `540:392` (window px); a tap on the result list closes it.

Cheats number editor (verified): cheats on, Start `,5000:3:20`, then taps `5600:384:288` (open), `6000:300:224,6300:300:224` (Edit Digimon),
`6900:300:178,7300:300:178` (Happiness: editor); the arrows are at `538:216` (right) / `230:216` (left), the drawn check at `730:555` saves.
