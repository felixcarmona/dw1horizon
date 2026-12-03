# postgame

The post-game's rematch stations (the fortress room 47, the mansion basement 66, the ice hall 104) and the Back
Dimension portal stay as in the original on every branch: a broken root changes the land above, not the curse. `arcs/summit/old-saves.py`
restores the portal on 0.0.2 saves that lost it. The three stations hold the Chaos Generals (ChaosGreymon in the fortress, ChaosPiedmon in the basement, ChaosSeadramon in the ice hall): with NEW DIGIMON off `npcSpeciesType` turns species 478-480 into Machinedramon, model and stats, and the first fight on the summit is untouched. The shared story source gives the second BlueMeramon in screen 227 its
missing battle in both story modes.

`blackwargreymon.py` adds the one fight above the final one: BlackWarGreymon stands in the Back Dimension (screen 227),
which only opens after the ending. It is not on the summit because that screen's setup can load both final bosses and a third large model does not fit the heap. It is optional, recruits nobody and gates nothing. The first win gives one
Offense chip and one Defense chip; later wins give nothing, and it never pays bits (a fight that can be repeated is not a source of
money). Its sheet (11000 HP, 1100 Offense, 900 Defense before the difficulty factors; 16500 HP and 1100 Offense on NORMAL) and its
moves (`content/battle/enemy-movesets.json`, with its finisher Terra Destroyer one choice in seven) were set from live fights:
`tools/dev/playtest/hard_battles.py ... --cases boss --boss-screen 227 --boss-slot 4`.
