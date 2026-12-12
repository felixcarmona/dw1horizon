# Weather

Outdoor screens can have light rain, a storm (rain, a darker picture and lightning), a blizzard, mist or a
sandstorm. It is drawn over the map and, for now, changes nothing else.

OPTIONS has a **WEATHER** switch (ON by default); OFF, no screen has weather ([options](options.md)).

## When and where

- Every four game hours (0, 4, 8, 12, 16 and 20 h) each climate draws its weather again. The draw is a function of the
  year, the day, the block of hours and the climate, so nothing is stored or saved: leaving and coming back, or loading
  a save, finds the same weather, and every screen of a climate shares it.
- A screen has weather only if it has a day and night cycle. Interiors, caves and tunnels never do.
- When the block changes while the player stands on a screen, the weather fades in or out over a few seconds. On
  arriving at a screen it is already there.

| Climate | Areas | Chances per draw (of 32) |
|---|---|---|
| temperate | Native Forest, Coela Point, Dragon Eye Lake, Drill Tunnel Entrance, Digimon Bridge, Kunemon's Bed, Amida Forest, Green Gym, Volume Villa, Toy Town, File City, Ancient Glacial Region | rain 2, storm 1, mist 1 |
| jungle | Tropical Jungle, Mangrove Region, Geko Swamp, Beetle Land, Ancient Dino Region | rain 3, storm 2, mist 1 |
| mountain | Mt. Panorama (all four areas), Overdell, Ancient Speedy Region | rain 1, storm 2, mist 2 |
| desert | Great Canyon (all areas), Fortress Entrance | sandstorm 4 |
| savanna | Gear Savanna | sandstorm 2, rain 1, storm 1 |
| cold | Freezeland | blizzard 5 |
| misty | Misty Trees (its own mist is always there) | rain 3, storm 1 |
| wasteland | Trash Mountain | mist 2, rain 1 |

A new screen names its climate in its file (`"climate": "savanna"`, see `tools/screens.py`); without the key it never
has weather. The original areas' climates are the table `MOD_AREA_CLIMATE` of the patch, by area name.

## Forecast

`tools/weather.py` works the draw out as the game does:

```sh
python3 tools/weather.py odds
python3 tools/weather.py forecast jungle --day 3 --days 5
python3 tools/weather.py find blizzard cold        # the next date with it: set the clock there to test
python3 tools/weather.py check                     # its tables against the patch's
```

## How it is drawn

No texture and no file: rain and sand are semi-transparent lines, snow is small tiles, mist is three shaded sheets
drifting across, and each weather lays one tinted sheet over the picture (subtracted for rain and storm, added for the
rest). A particle's position is a function of its number and the time, moved against the camera, so nothing is kept
per particle and the 60 fps passes draw it between ticks. Everything goes into ordering table entry 21, right in front
of the map's own mist and behind the HUD; a translucent dialogue box lets it show through, as it does the map.

Cost: 2 248 bytes of the main executable (so of the heap), 6 bytes of state.
