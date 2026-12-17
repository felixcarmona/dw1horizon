# Weather

Outdoor screens can have light rain, a storm (rain, a darker picture and lightning), a blizzard, mist, a
sandstorm or a heat wave. It is drawn over the map, brings out a few wild Digimon that are seen in no other way, and tilts the
field battles fought under it.

OPTIONS has a **WEATHER** switch (ON by default); OFF, no screen has weather ([options](options.md)).

## When and where

- Every four game hours (0, 4, 8, 12, 16 and 20 h) each climate draws its weather again. The draw is a function of the
  year, the day, the block of hours and the climate, so nothing is stored or saved: leaving and coming back, or loading
  a save, finds the same weather, and every screen of a climate shares it.
- A screen has weather only if it has a day and night cycle. Interiors never do. Two exceptions: Overdell Cemetery is
  outdoors without a day and night cycle and has its climate all the same; the Drill Tunnel (all its floors but the Residential
  Area and the Underground Pond) and the Lava Cave are indoors but have the heat wave, and only that.
- When the block changes while the player stands on a screen, the weather fades in or out over a few seconds. On
  arriving at a screen it is already there.

| Climate | Areas | Chances per draw (of 32) |
|---|---|---|
| temperate | Native Forest, Coela Point, Dragon Eye Lake, Drill Tunnel Entrance, Digimon Bridge, Kunemon's Bed, Amida Forest, Green Gym, Volume Villa, Toy Town, File City, Ancient Glacial Region | rain 2, storm 1, mist 1 |
| jungle | Tropical Jungle, Mangrove Region, Geko Swamp, Beetle Land, Ancient Dino Region | rain 3, storm 2, mist 1 |
| mountain | Mt. Panorama (all four areas), Ancient Speedy Region | rain 1, storm 2, mist 2 |
| desert | Great Canyon (all areas), Fortress Entrance | sandstorm 3, heat wave 3 |
| savanna | Gear Savanna | sandstorm 2, rain 1, storm 1, heat wave 3 |
| cold | Freezeland | blizzard 5 |
| misty | Misty Trees (its own mist is always there) | rain 3, storm 1 |
| wasteland | Trash Mountain, Overdell Cemetery | mist 2, rain 1 |
| volcanic | Overdell, the Drill Tunnel (the open screen: every weather; the tunnel floors: the heat wave only), the Lava Cave (the heat wave only) | heat wave 3, storm 2, rain 1, mist 1 |

A new screen names its climate in its file (`"climate": "savanna"`, see `tools/screens.py`); without the key it never
has weather. The original areas' climates are the table `MOD_AREA_CLIMATE` of the patch, by area name.

**Heat wave.** Outdoors a daytime weather (underground it also comes at night, below): nothing falls: 64 small orange sparks rise slowly over the picture (flakes like the blizzard's, drifting up and to the right), a faint orange glow lies over it and a quiet hiss plays. It
follows the game's own time of day (`content/tables/daytime.json`): outdoors it is cleared whenever it is not day, so it fades out
when dusk starts at 16:00, never comes at night and, when drawn for the 4-8 h block, starts at dawn (6:00). Desert
(Great Canyon, Fortress Entrance), savanna (Gear Savanna) and the volcanic climate draw it. Volcanic is a ninth climate
for Overdell and the one Drill Tunnel screen that is outdoors (TUNN09); the Lava Cave and the rest of the Drill Tunnel
have no day and night cycle, yet they have the volcanic climate too: of its draw (heat wave, storm, rain, mist) an indoor screen
keeps only the heat wave, drawn exactly as for Overdell (the same block of hours, so the heat comes into the caves while it lies over
the open screens) but day and night: the daytime rule applies outdoors only, so a cave's heat wave is not cleared at dusk and is there from the start of its block at night too, and is clear for the rest. The areas are the original's zones 12 to 14 (Drill Tunnel,
2nd and 3rd floor: screens 24-26, 29, 126) and 17 (Lava Cave: 30, 31, 33, 122-125); the Residential Area (27) and the Underground
Pond (28) stay without weather. Rain, storm and mist never fall inside a cave. A field battle in a cave under the heat wave
favours Fire and hinders Ice like any other. The Horizon-added Overdell Pass screens
(330-335) are desert and so get it too. The chances per draw of 32 are a share of the daytime: 3/32 is about 9 % of the
blocks it can show in. The glow is an added tint of (0x34, 0x0e, 0x00) at full strength (red-orange: a council member found the first one, 0x2c, 0x14, 0x00, too yellow on grass), the `MOD_WEATHER_LOOK` row of the patch, whose particle columns also hold the sparks (`vx 1, vy -1`: about a pixel a tick upward, `count 64`, colour 0xff, 0xb0, 0x30). A council member found the glow alone too easy to miss; the sparks use the existing flake path, so they cost no code and no executable bytes.

## Forecast

`tools/weather.py` works the draw out as the game does:

```sh
python3 tools/weather.py odds
python3 tools/weather.py forecast jungle --day 3 --days 5
python3 tools/weather.py find blizzard cold        # the next date with it: set the clock there to test
python3 tools/weather.py find heat savanna         # (the hour it prints is a daytime one)
python3 tools/weather.py find heat volcanic --cave   # the same draw for the caves: any hour of the block, night included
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
| heat wave | Gear Savanna (73) | Solarmon |

Overdell Cemetery has no free NPC slot, so Kyukimon takes the third Soulmon's (`take_over(soulmon6, ..., when=weather.mist)`):
in the mist Kyukimon stands there, in any other weather nobody does. The other two Soulmon come and go as in the original
game and can be recruited in every weather. Kyukimon stays away while the departed partner's spirit or the resident
challenger Bakemon waits there: that meeting is one against one, and the screen's heap has no room for both models (the
heap check knows the two presence tests exclude each other). Thundermon likewise stays away from Path Thru Mt. Panorama
on the days the resident challenger Vademon waits there: the screen's heap has no room for Vademon, its two wild
Digimon and Thundermon together.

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
(Power Ice), Solarmon (Sage Fruit) or Kyukimon (Calm Berry), a 25 % roll gives that item, with the narrator's "Received" line.
Each visitor gives once a game day on its own: the roll is only made while that visitor's day is unmarked, and the day is
marked only when an item is actually given, so a win that does not drop leaves the day open for a later win. A full bag
gives nothing and keeps the day too. Once a visitor gave, further wins over it give bits as any fight does but no item
until the next game day. Sorcermon and Kyukimon share one limit (no saved flag was left for a sixth). The script is the
visitor's `on_talk` (`if fight() == "won":`, the open battle every wild Digimon fights, then `random.chance(25)`), not the
species' drop.

The day is kept in two places. `daily_gifts`, the saved number Mushroomon and Pumpkinmon use, is
`(day + 1) * 8 + marks` (1 Mushroomon, 2 Pumpkinmon, 4 "the weather flags are today's"), because the eight saved counters
of the original engine are all taken. Each visitor's own "given today" is a saved flag (`weather_crabmon_given`,
`weather_thundermon_given`, `weather_ankylomon_given`, `weather_solarmon_given`, and `weather_cold_given` for Sorcermon and
Kyukimon). The first gift of a new day clears the five flags and sets the mark; until the mark is today's the flags are
ignored. The flags reuse the numbers of five retired ones (721 `birdramon_gone`, 744-747 `news_r1`, `news_r2`, `news_r3`,
`news_m3`), which nothing has read since the Shell News issues were dropped, so a save keeps loading unchanged and an old
value there does no harm. Saves from before this change misread the number for at most one day. The visitors keep the
stats the story first gave them.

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

Cost: 2 248 bytes of the main executable (so of the heap), 6 bytes of state. The heat wave in the caves added 48 bytes of the object file (modWeatherAt grew from 408 to 456 bytes, the area table keeps its 35).

## Sound

Rain, storm, blizzard, sandstorm and the heat wave play a quiet looped hiss from the always-loaded effects bank (the noise sample of
SL program 1), pitched per weather and faded in and out with the weather level; mist is silent. A storm adds a soft
thunder (the SL thunder effect) a moment after each lightning flash. The loop takes a free effect voice and is
re-taken if a battle or menu stops the effects. No new samples, so no SPU memory is spent. Volumes are the
`MOD_WEATHER_VOL` table in `overworld.c`, kept low on purpose (the heat wave's is the quietest, a faint high hiss).
