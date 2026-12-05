# postgame

The post-game's rematch stations (the fortress room 47, the mansion basement 66, the ice hall 104) and the Back
Dimension portal stay as in the original on every branch: a broken root changes the land above, not the curse. `arcs/summit/old-saves.py`
restores the portal on 0.0.2 saves that lost it. The three stations hold the Chaos Generals (ChaosGreymon in the fortress, ChaosPiedmon in the basement, ChaosSeadramon in the ice hall): their boss sheets are in the three map slots (`content/maps/OGRE02.json` slot 3, `ICSA08.json` slot 0, `CHKA01.json` slot 1: HP 10100, 10100 and 9567, which NORMAL's late-game step turns into 15150, 15150 and 14350; see the decision log), and the Digimon each had taken over is Agumon, Penguinmon and Tsukaimon (the map slot and the zone script change together: the engine spawns only the slot's species). The fights pay what the repeat Machinedramon paid: 9999 bits (slot `bits`) and no item. With NEW DIGIMON off `npcSpeciesType` turns species 478-480 into Machinedramon's model and the map loader gives the slot Machinedramon's own sheet (HP and MP 9999, Offense 999, the rest 800) and 9999 bits, so the station is the original fight again. The first fight on the summit is untouched. The shared story source gives the second BlueMeramon in screen 227 its
missing battle in both story modes.

`blackwargreymon.py` adds the one fight above the final one: BlackWarGreymon stands in the Back Dimension (screen 227),
which only opens after the ending. It is not on the summit because that screen's setup can load both final bosses and a third large model does not fit the heap. It is optional, recruits nobody and gates nothing. The first win gives one
Offense chip and one Defense chip; later wins give nothing, and it never pays bits (a fight that can be repeated is not a source of
money). Its sheet (11000 HP, 1100 Offense, 900 Defense before the difficulty factors; 16500 HP and 1100 Offense on NORMAL) and its
moves (`content/battle/enemy-movesets.json`, with its finisher Terra Destroyer one choice in seven) were set from live fights:
`tools/dev/playtest/hard_battles.py ... --cases boss --boss-screen 227 --boss-slot 4`.
