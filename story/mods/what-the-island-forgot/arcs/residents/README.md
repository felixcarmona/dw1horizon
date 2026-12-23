# residents

Each City resident who is the only one of its species on the island has one recruit site. A screen that already has a
mod file keeps the NPC in that file. The Digimon's City home is named in each file's header. Every recruit is
`still=True`: with a copied path it patrols, and it can walk off the walkable ground (Kotemon did on Ogre Fortress 45).

Eight screens of the first plan (126, 54, 60, 84, 130, 92, 229, 156) read no NPC list from their map, so these sites use
another screen of the same zone. The Great Canyon Bridge, Toy Town 144 and the Ancient Dino Region 79 have no heap for one
more model, so Hawkmon, Pumpkinmon and Triceramon moved too.

A site's Digimon is placed already facing its spot (`npc(..., facing=angle)`, the .MAP heading: it spawns that way, no turn is ever seen; 4096 = a full
turn). Looking at the model on Ancient Speedy Regions 85 and 87: 0 faces the bottom of the screen, 1024 the left, 2048 the top, 3072 the
right, and the odd multiples of 512 the diagonals. Armadillomon (87) faces screen right (3072) and Triceramon (85) the lower right of the
screen (3584). The recruit and the challenge are the same NPC, so both show it.

| File | Species | Screen | Scene |
|---|---|---|---|
| `armadillomon.py` | Armadillomon | Ancient Speedy Region 87 | Fight over its hole; there only in a sandstorm, alone (no wild Digimon); normal wild Digimon otherwise. Until he is recruited the region's sandstorm has 10 chances of 32 by day (about 31 %, see docs/mods/weather.md). |
| `candlemon.py` | Candlemon | Lava Cave 125 | Friendly fight. |
| `clockmon.py` | Clockmon | Sewer 163 | Riddle, outside hours 11 to 13, retriable. |
| `digmon.py` | Digmon | Drill Tunnel 24 | Fight; opens the Works gate. |
| `floramon.py` | Floramon | Native Forest 4 | Gives up a Sweet Nut. |
| `hawkmon.py` | Hawkmon | Great Canyon Entrance 36 | A yes to the lookout question; there once Birdramon has joined and Shellmon's news has told of it. |
| `kiwimon.py` | Kiwimon | Flooded Gallery 342 | Gives up a Moldy Meat; there only once Myotismon is freed. Sells Moldy Meat and Steak at the Restaurant. |
| `../infinity/infinity-engine.py` (and `-dark.py`) | Knightmon | Infinity Engine room 312 (313 dark), in front of the empty door | The hardest fight. For 10000 Bits and one hour at the Guard House, teaches the partner the technique brains training would teach it next. |
| `kotemon.py` | Kotemon | Ogre Fortress secret room 130 | Fight, no escape; only once the fortress has fallen. |
| `mushroomon.py` | Mushroomon | Mt. Panorama Spore Area 234 | Fight. |
| `phantomon.py` | Phantomon | Grey Lord's Mansion 56 | Fight, from 20:00. |
| `pumpkinmon.py` | Pumpkinmon | Toy Mansion 147 | Fight, from 20:00. |
| `record-keeper.py` | none | Angemon's Record Keeper talk once the intro is told (Jijimon's house 205 jumps to section 60 of library 204, then 216; the Sanctuary keeper too) | The game's clues first, then one oblique clue for each resident below that has none, three a talk. "All the Digimon have gathered" only with the whole visible roster. |
| `record-keeper-new.py` | none | The new residents' clues, section 60 of library 216 | See record-keeper.py: the chain goes on there while fewer than three clues have been told. |
| `record-keeper-talk.py` | Angemon (205) | His talk jumps to the clue chain once the game's intro has been told | See record-keeper.py. |
| `../clearing/root-clearing.py` | Starmon | Root Clearing 314, the lower left (the Council's circle) | Fight. |
| `tapirmon.py` | Tapirmon | Dragon Eye Lake 6 | Wakes on the second talk. |
| `triceramon.py` | Triceramon | Ancient Speedy Region 85 | Hard fight. |
| `zudomon.py` | Zudomon | Freezeland 94 | End-game fight. |
| `wizardmon.py` | Wizardmon | Grey Lord's Mansion 59 | Joins at prosperity 20. |
| `../factory/remodelling.py` | Datamon | Factorial Town 162 | Fight. |
| `../seam/kennel.py` | Bearmon | Kennel 325 | Freed after the hunter falls. |

After the ending every visible city resident comes back to its site as a challenger (`CH_*` in `state.py`): the
game's own, one a day; ours (`new_challenger`), one a day too once every one of them is recruited. For ours the challenge talk is at the end of the file that recruits it; for the game's own it is in
`../challenges/<name>.py`, one file per resident with a new NPC on the spot where it was recruited (or close to it):
[resident challenges](../../../../../docs/mods/resident-challenges.md).
