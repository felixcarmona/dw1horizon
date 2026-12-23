# Weather

Outdoor screens can have light rain, a storm (rain, a darker picture and lightning), a blizzard, mist, a
sandstorm or a heat wave. It is drawn over the map, brings out a few wild Digimon that are seen in no other way, and tilts the
field battles fought under it.

OPTIONS has a **WEATHER** switch (ON by default); OFF, no screen has weather ([options](options.md)).

## When and where

- Every four game hours (0, 4, 8, 12, 16 and 20 h) each weather group draws its weather again. The draw is a function of the
  year, the day, the block of hours and the **group**; the group's own table gives the chances (the table below). Nothing
  is stored or saved: leaving and coming back, or loading a save, finds the same weather, and every screen of a group
  shares it at the same time. Two groups with the same chances (Beetle Land and Geko Swamp)
  draw on their own, so they do not have the same weather.
- A screen has weather only if it has a day and night cycle. Interiors never do. Two exceptions: Overdell Cemetery is
  outdoors without a day and night cycle and has its weather all the same; the Drill Tunnel (all its floors but the Underground Pond)
  and the Lava Cave are indoors (TUNN09, screen 32, is treated as they are) but have the heat wave, and only that.
- When the block changes while the player stands on a screen, the weather fades in or out over a few seconds. On
  arriving at a screen it is already there.

| Group | Chances per draw (of 32) |
|---|---|
| native-forest | rain 1, storm 1, mist 1, blizzard 1, sandstorm 1, heat wave 1 (day only) |
| drowned-shore | rain 2, storm 4, mist 2, blizzard 1 |
| tropical-jungle | rain 3, storm 2, mist 1 |
| beetle-land | rain 2, storm 1, mist 2, heat wave 1 (day only) |
| geko-swamp | rain 2, storm 1, mist 2, heat wave 1 (day only) |
| misty-forest | rain 1, storm 1, mist 4 |
| ancient-speedy | mist 2, blizzard 2 (night only), sandstorm 2 (day only); until Armadillomon is recruited, sandstorm 10 (day only) |
| mt-panorama | rain 2, storm 3, mist 1 |
| great-canyon | storm 1, sandstorm 3, heat wave 2 (day only) |
| gear-savannah | rain 1, mist 1, sandstorm 1, heat wave 3 (day only) |
| freezeland | rain 2, storm 1, blizzard 3 |
| overdell-cemetery | rain 1, storm 1, mist 3, blizzard 1 |
| overdell | mist 3, sandstorm 1, heat wave 2 (day only) |
| tunnels | heat wave 3 |

Every group has a table of its own (`GROUPS` in `tools/weather.py`; `MOD_GROUP_DRAWS` in the patch): of 32 equal slots it fills the ones listed, and the rest are clear. An entry marked **day only** or **night only** counts only in that half of the day: the slot drawn in the other half is clear, so the number is the chance of that weather in the half it can come in (not of every draw). Day is the game's own (6:00 to 16:00, `content/tables/daytime.json`), night is every other hour; the heat wave listed as day only is the daytime rule it had before, now written in the table, and the Tunnels' heat wave is day and night. A table holds up to 16 slots (two words), as Drowned Shore needs nine.

**Armadillomon's sandstorm (Panon, 2026-12-23).** Armadillomon waits at the Ancient Speedy Region (screen 87) only in a sandstorm, so until he is recruited the group draws from a second table, row 15 of `MOD_GROUP_DRAWS` (`HUNT_TABLE` in `tools/weather.py`): mist 2 and blizzard 2 (night only) as ever and **sandstorm 10 of 32 (day only)**, about 31 % of the daytime blocks (the 2 of the normal table are 6 %). `modWeatherAt` picks the row with `isDigimonRecruited(185)`; the draw's key is still the group's, so the mist and blizzard fall in the same blocks as before and only the sandstorm slots grow. The draw stays a function of the date and the group, plus that one saved flag: the weather does not change within a block of hours unless he is recruited meanwhile (then the next screen load shows the normal table). Once he is recruited the normal table applies again; the other groups, the day-only rule, the sandstorm visitors (Ankylomon, screens 39 and 40, are of the Great Canyon group) and the heat/script limits are untouched. `weather.py forecast ancient-speedy --hunt` and `find sandstorm ancient-speedy --hunt` show the dates.

The 14 groups (`python3 tools/weather.py groups`; the screen ids are those of [world](../reference/world.md) and the story's screen files):

| Group | Climate label | Screens (ids) | Areas |
|---|---|---|---|
| Native Forest | temperate | 0-10, 109-112, 168-204, 314, 316, 357, 358 | Native Forest, Kunemon's Bed, Coela Point, Dragon Eye Lake, Drill Tunnel Entrance, Digimon Bridge, Green Gym, File City, Root Clearing, Lake Terrace |
| Drowned Shore | shore | 309 | Drowned Shore (its own group) |
| Tropical Jungle | jungle | 11-17, 79-82 | Tropical Jungle, Mangrove Region, Amida Forest, Ancient Dino Region, Ancient Glacial Region |
| Beetle Land | beetle | 105, 106 | Beetle Land |
| Geko Swamp | swamp | 138-140 | Geko Swamp, Volume Villa |
| Misty Forest | misty | 115-121, 144 | Misty Trees, Toy Town |
| Ancient Speedy | desert | 83-87 | Ancient Speedy Region |
| Mt. Panorama | mountain | 18-23, 233, 234, 305 | Mt. Panorama (all four areas), The Passage |
| Great Canyon | desert | 37-44, 127-129, 366, 368 | Great Canyon (all areas but its entrance), Fortress Entrance |
| Gear Savannah | savanna | 69-78, 131, 164, 317-322 | Gear Savanna, Trash Mountain, Iron Hills, The Brink |
| Freezeland | cold | 88-96, 132-135 | Freezeland |
| Overdell Cemetery | wasteland | 35 | Overdell Cemetery (alone) |
| Overdell | wasteland | 34, 36, 306, 330-335, 367 | Overdell, Great Canyon Entrance, The Bone Field, Overdell Pass |
| Tunnels | volcanic | 24-27, 29-33, 122-126 | the Drill Tunnel (all its floors, the Residential Area and the open screen TUNN09), the Lava Cave |

Interiors and screens without a group (the Underground Pond 28, Ogre Fortress, shops, houses, Factorial Town, the Sewer and so on) have no weather.

When the group table replaced the one-draw-per-climate rule, six areas took the group of their neighbours (their chances changed): Ancient Glacial Region (area 32), Amida Forest (69), Volume Villa (42), Toy Town (50), Ancient Speedy Region (33) and Trash Mountain (56, no weather inside, only on GOMI01). The draw's key changed too, so the weather of a given date is no longer the one it was.

Blizzard, sandstorm and the heat wave are drawn by the same code and look wherever they fall (nothing in them is specific to Freezeland, Great Canyon or the savanna): the Native Forest and Drowned Shore have the blizzard outdoors as Freezeland does, with its sound and its battle effect (Ice favoured, Nature hindered), Ancient Speedy Region has it at night and the Native Forest has a sandstorm. Native Forest and Drowned Shore shared one table until 2026-12-17, and the climates (Beetle Land's, Geko Swamp's...) were then replaced by one table per group: the game no longer knows climates at all.

A new screen names its group in its file (`"climate": "savanna", "weather_group": "gear-savannah"`, see
`tools/screens.py`; the climate is a label that must be the group's, the game reads only the group); without the keys it never has weather. The groups are the list `GROUPS` and the
areas' groups `AREA_GROUP` of `tools/weather.py`; the patch has them as `MOD_AREA_GROUP` (by area name) and `MOD_GROUP_DRAWS` (the chances of each group).

**Heat wave.** Outdoors a daytime weather (underground it also comes at night, below): nothing falls: 64 small orange sparks rise slowly over the picture (flakes like the blizzard's, drifting up and to the right), a faint orange glow lies over it and a quiet hiss plays. It
follows the game's own time of day (`content/tables/daytime.json`): outdoors it is cleared whenever it is not day, so it fades out
when dusk starts at 16:00, never comes at night and, when drawn for the 4-8 h block, starts at dawn (6:00). Native Forest, Beetle Land, Geko Swamp, Great Canyon, Ancient Speedy (its sandstorm), Gear Savannah and Overdell draw it or the sandstorm by day. The Tunnels group (the Drill Tunnel and the Lava Cave) draws only the heat wave. Their screens have no day and night cycle (but one), and an indoor screen of any other group has no weather: the Tunnels' heat wave is drawn for the group (one draw for all of them, so the heat comes into the caves while it lies over
the open screen TUNN09) day and night: its entries are not marked day only, so a cave's heat wave is not cleared at dusk and is there from the start of its block at night too, and is clear for the rest. The areas are the original's zones 12 to 15 (Drill Tunnel,
2nd and 3rd floor and Residential Area: screens 24-27, 29, 126) and 17 (Lava Cave: 30, 31, 33, 122-125); the one Drill Tunnel screen with a day and night cycle, TUNN09 (screen 32, area 12), is treated as the caves are (only the heat wave, day and night); the Underground
Pond (28) stays without weather. Rain, storm and mist never fall inside a cave (the Tunnels table has none). A field battle in a cave under the heat wave
favours Fire and hinders Ice like any other. Overdell, Great Canyon Entrance, The Bone Field and the Horizon-added Overdell Pass screens
(330-335) are the group Overdell (mist, a sandstorm and a daytime heat wave), apart from the group Overdell Cemetery. The chances of a day-only entry are of the daytime draws: 3/32 is about 9 % of the
blocks it can show in. The glow is an added tint of (0x34, 0x0e, 0x00) at full strength (red-orange: a council member found the first one, 0x2c, 0x14, 0x00, too yellow on grass), the `MOD_WEATHER_LOOK` row of the patch, whose particle columns also hold the sparks (`vx 1, vy -1`: about a pixel a tick upward, `count 64`, colour 0xff, 0xb0, 0x30). A council member found the glow alone too easy to miss; the sparks use the existing flake path, so they cost no code and no executable bytes.

## Forecast

`tools/weather.py` works the draw out as the game does:

```sh
python3 tools/weather.py odds
python3 tools/weather.py groups                    # the groups, their climate label and areas
python3 tools/weather.py forecast tropical-jungle --day 3 --days 5
python3 tools/weather.py find blizzard freezeland  # the next date with it: set the clock there to test
python3 tools/weather.py find heat gear-savannah   # (the hour it prints is a daytime one)
python3 tools/weather.py find heat tunnels --cave   # the same draw for the caves: any hour of the block, night included
python3 tools/weather.py check                     # its tables against the patch's
```

## Digimon of a weather

A screen's setup can place a Digimon only in one weather: the story language's `when=weather.rain` on a new NPC
(`storm`, `blizzard`, `mist`, `sandstorm`, `heat`, `clear`; [story language](story-language.md)). The executable writes the
weather of the screen being loaded into the unsaved pstat 127, which the setup tests, so the Digimon is there when the
player arrives in that weather and stays until the screen is left; with WEATHER off in OPTIONS it never comes.

The story has six, one per weather, each a wild Digimon a little stronger than its screen's own
(`story/mods/what-the-island-forgot/arcs/weather/`):

| Weather | Screen | Digimon |
|---|---|---|
| rain | Tropical Jungle (11) | Crabmon |
| storm | Path Thru Mt. Panorama (20) | Thundermon |
| sandstorm | Fortress Entrance (40) | Ankylomon |
| blizzard | Freezeland (89) | Sorcermon |
| mist | Overdell Cemetery (35) | Kyukimon |
| heat wave | Gear Savanna (73) and Trash Mountain (164) | Solarmon |
| sandstorm | Ancient Speedy Region (87) | Armadillomon (the recruit itself, alone, until it joins the city; its resident-challenge day is unchanged) |

Overdell Cemetery has no free NPC slot, so Kyukimon takes the third Soulmon's (`take_over(soulmon6, ..., when=weather.mist)`):
in the mist Kyukimon stands there, in any other weather nobody does. The other two Soulmon come and go as in the original
game and can be recruited in every weather. Kyukimon stays away while the departed partner's spirit or the resident
challenger Bakemon waits there: that meeting is one against one, and the screen's heap has no room for both models (the
heap check knows the two presence tests exclude each other). Thundermon likewise stays away from Path Thru Mt. Panorama
on the days the resident challenger Vademon waits there: the screen's heap has no room for Vademon, its two wild
Digimon and Thundermon together.

On Freezeland 89 the blizzard Sorcermon stands at (850, -2126), 1001 units from the bottom arrival (324, -2978) as Council asked, on the right side of the corridor south of the
z = -1400 band, the spot Council marked (it was at (-150, -150)); it is inside the reachable area and leaves the corridor open.

Kyukimon also drifts on Misty Trees (115, MIST01) in the mist (Panon's request; the Misty Forest group rolls it, 4 of 32): the same visitor, stats, fight and Calm Berry, standing
on the dirt path at (-372, -3115), lower right, left of the pipe. The screen has a free NPC slot (6) and heap to spare, so he is a new NPC present only in the mist
(`trees.npc(..., range=0, still=True, when=weather.mist)`); in any other weather nothing changes. He never chases: the nearest arrival is 1167 away.

Solarmon also basks on Trash Mountain (164) in a heat wave (Panon's request; the Gear Savannah group rolls it, 3 of 32): the same visitor,
stats, fight and Sage Fruit, standing on the slab in the middle of the path at (650, -750). The screen has no free slot either, so it takes
the second Geremon's (`take_over(geremon2, ..., when=weather.heat)`); the first Geremon stays and the other Digimon come as ever. It stays away on the day the resident challenger Sukamon waits there (the screen's heap has no room for both models).

Each visitor stands where the player sees it on arriving or on walking through its screen, never under the care bars or
past the edge of the picture (Crabmon's first spot was at the very bottom of the beach, where it could only be seen by
walking on top of it).

In the open battle, a Digimon of the screen that did not start it can be pulled in as a second enemy. Bakemon, who waits
there in the mist, has no faint clip, so the battle could never end. The pull-in now skips every NPC whose model has no
faint clip (slot 0x2b): it runs off like a visitor does (patch `Wild-pull-in-a-Digimon-with-no-faint-clip-runs-off-i`).
The check (`entityHasAnimation`) lives in the main executable: the battle start runs before BTL_REL is read, and in
v0.0.13 the check was in BTL_REL, so without the QUICK BATTLES read ahead (a menu opened on the screen, or the option
off) the call ran whatever code lay at that address and fights with two or more wild Digimon ended at once or froze
(patch `Battle-start-the-faint-clip-check-lives-in-the-main-`).

**Reward.** After a win over Crabmon (Power Fruit), Thundermon (Speed Leaf), Ankylomon (Muscle Yam), Sorcermon
(Power Ice), Solarmon (Sage Fruit) or Kyukimon (Calm Berry), a 25 % roll gives that item, with
the narrator's "Received" line. It is one item a day for all the visitors together: the roll is only made while the
day is unmarked, and the day is marked only when an item is actually given, so a win that does not drop leaves the
day open for a later win. A full bag gives nothing and keeps the day too. Once an item was given, further wins give
bits as any fight does but no item until the next game day. The script is the visitor's `on_talk`
(`if fight() == "won":`, the open battle every wild Digimon fights, then `random.chance(25)`), not the species'
drop. The day is kept in the saved counter `daily_gifts`, which only the weather visitors use: the game day + 1 of the last
gift (0 never). Mushroomon and Pumpkinmon keep their own records, five story bits each (`MUSHROOMON_GIFT_DAY_0-4`,
`PUMPKINMON_GIFT_DAY_0-4` in `state.py`), so no giver shares a number with another. Saves from before this change misread
the old number (`(day + 1) * 8 + marks`) for at most one day. The visitors keep the stats the story first gave them.

**Touch.** Each visitor is met on its own: touching it starts its talk and its fight, but a wild battle started by touching another
Digimon of the screen does not pull it in. It gets the flee bubble and runs off, like a Digimon left out of a full
battle, and is back the next time the player enters the screen in that weather (`flees=True`, autotalk 2, in the story
language).

## In battle

In a field battle fought on a screen with weather, a technique (a finisher too) of the element the weather favours
does 20 % more damage and one of the element it hinders 20 % less, for the partner and for the enemy alike
(`BTL_weatherDamage`):

| Weather | Favours | Hinders |
|---|---|---|
| rain | Water | Fire |
| storm | Air | Mech |
| blizzard | Ice | Nature |
| mist | Darkness and Light | nothing |
| sandstorm | Earth | Air |
| heat wave | Fire | Ice |

Tournament and versus fights are indoors and have none; an online fight ignores it. Nothing on screen says so yet.
`python3 tools/dev/playtest/weather_battle_host.py build/decomp-int` compiles the function and checks every weather
against every element.

## How it is drawn

No texture and no file: rain and sand are semi-transparent lines, snow is small tiles, mist is three shaded sheets
drifting across, and each weather lays one tinted sheet over the picture (subtracted for rain and storm, added for the
rest). A particle's position is a function of its number and the time, moved against the camera, so nothing is kept
per particle and the 60 fps passes draw it between ticks. Everything goes into ordering table entry 21, right in front
of the map's own mist and behind the HUD; a translucent dialogue box lets it show through, as it does the map.

Cost: 2 248 bytes of the main executable (so of the heap), 6 bytes of state at the first version. The heat wave in the caves added 48 bytes, the draw per group 40, and the per-group tables (`MOD_GROUP_DRAWS`, 16 groups of two words, in place of the climates' two tables and the group-to-climate table) change it by a few bytes; the exact figure of the eight-language build is in the decision log's heap checks.

## Sound

Rain, storm, blizzard, sandstorm and the heat wave play a quiet looped hiss from the always-loaded effects bank (the noise sample of
SL program 1), pitched per weather and faded in and out with the weather level; mist is silent. A storm adds a soft
thunder (the SL thunder effect) a moment after each lightning flash. The loop takes a free effect voice and is
re-taken if a battle or menu stops the effects. No new samples, so no SPU memory is spent. Volumes are the
`MOD_WEATHER_VOL` table in `overworld.c`, kept low on purpose (the heat wave's is the quietest, a faint high hiss).
