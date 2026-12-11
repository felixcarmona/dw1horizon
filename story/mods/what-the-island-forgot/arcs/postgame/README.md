# postgame

The post-game's rematch stations (the fortress room 47, the mansion basement 66, the ice hall 104) and the Back
Dimension portal stay as in the original on every branch: a broken root changes the land above, not the curse. `fragment-portal.py`
restores the portal on 0.0.2 saves that lost it. The portal's roll (every 20 days, that restore, and the summit's reward in
`arcs/summit/summit.py`) skips the stations whose Board Fragment the tamer owns (bag or Item Keeper): one draw among the
stations still missing one; with none or all three owned it is the game's own draw of 1-3. NEW DIGIMON off pays the
fragments too, so the rule is the same there. The three stations hold the Chaos Generals (ChaosGreymon in the fortress, ChaosPiedmon in the basement, ChaosSeadramon in the ice hall): their boss sheets are in the three map slots (`content/maps/OGRE02.json` slot 3, `ICSA08.json` slot 0, `CHKA01.json` slot 1: HP 8000 each, which NORMAL's late-game step turns into 12000; see the decision log), and the Digimon each had taken over is Agumon, Penguinmon and Tsukaimon (the map slot and the zone script change together: the engine spawns only the slot's species). The fights pay what the repeat Machinedramon paid: 9999 bits (slot `bits`); every win also gives the boss's DV Chip (A for ChaosGreymon, D for ChaosSeadramon, E for ChaosPiedmon), and the first win at each station in a playthrough a Board Fragment too (1 for ChaosGreymon, 2 for ChaosSeadramon, 3 for ChaosPiedmon), each with a "Received the ..." line. `fragment-fortress.py`, `fragment-sanctuary.py` and `fragment-basement.py` replace the station's section 60 (the `then=60` of the Back Dimension portal's warp): the same lines and moves as the base, after a win, while the tamer does not own the fragment (`has(..., keeper=True)`: neither in the bag nor at the Item Keeper), the fragment, then the chip, and the base's warp to File City. Owning the fragment is the saved record (no flag: the mod's range 717-786 was full then): it can't be dropped, sold or used, only stored at the Item Keeper as the Frig Key is (its count is saved, see docs/reference/save-format.md), and New Game+ starts with an empty bag and an empty Keeper, so each playthrough wins it once (in the Analogman cycle below, again once the summit's machine has taken it). With a full bag the tamer says the Frig Key's line and the item menu asks for something to throw out, again after a cancel, until the chip or the fragment fits (undroppable rows are greyed). The fragment comes first, so it sits ahead of the chip in the bag: while it is not in the bag a full bag holds at most 9 of the 10 undroppable kinds and has at least 10 slots, so there is always a droppable row for it; with the fragment taken, or on a rematch, all ten undroppable kinds can be there (a 10-slot bag then has no droppable row), so the chip's menu is offered once and a cancel leaves the chip behind. With NEW DIGIMON off the scripts are the same, so the Machinedramon fights give the chips and the fragments too. A battle drop is not used because the station warps to File City at once, so a drop on the ground could not be picked up. With NEW DIGIMON off `npcSpeciesType` turns species 478-480 into Machinedramon's model and the map loader gives the slot Machinedramon's own sheet (HP and MP 9999, Offense 999, the rest 800) and 9999 bits, so the station is the original fight again. The first fight on the summit is untouched. The shared story source gives the second BlueMeramon in screen 227 its
missing battle in both story modes.

`blackwargreymon.py` adds the one fight above the final one: BlackWarGreymon stands in the Back Dimension (screen 227),
which only opens after the ending. It is not on the summit because that screen's setup can load both final bosses and a third large model does not fit the heap. It is optional, recruits nobody and gates nothing. The first win gives one
Offense chip and one Defense chip; later wins give nothing, and it never pays bits (a fight that can be repeated is not a source of
money). Its sheet (11000 HP, 1100 Offense, 900 Defense before the difficulty factors; 16500 HP and 1100 Offense on NORMAL) and its
moves (`content/battle/enemy-movesets.json`, with its finisher Terra Destroyer one choice in seven) were set from live fights:
`tools/dev/playtest/hard_battles.py ... --cases boss --boss-screen 227 --boss-slot 4`.

## The Analogman cycle (NEW DIGIMON on)

After the ending the post-game is a cycle instead of the original's one station every 20 days. It has no flag of its
own: the original engine's free flags (717-788) are all taken, by the story and by the starter mod's two. The portal
(pstat 16) says where it stands: 0 with Koromon not recruited is the rest (Analogman away), 3, 1 and 2 the Generals (the
fortress, the ice hall, the basement), 4 the summit's door open (`CHAOS_DOOR_OPEN`, `state.py`; the game's scripts test
the portal only for 1, 2 and 3, apart from Jijimon's talk, whose "the same evil" lines then play as they do with a station
open). The Generals come in a random order with no repeats: each station's win draws the next one among those whose
Board Fragment is missing (`roll_the_portal`, one roll with the original game's, copied into each script that draws), so
the fragments owned are the record of who is beaten. Two of the
engine's daily counters are the clocks: `days_since_passed_out` (pstat 28) is Analogman's and `garurumon_promise_days`
(pstat 29) Machinedramon's. No saved pstat of the original's 7-15 was free (7 is the curling cups', 8-15 the mod's).

- The ending (`arcs/summit/summit.py`), with NEW DIGIMON on, opens no station and sets Analogman's clock to 19, so he
  comes back the next day; it also raises Machinedramon's clock to 20 so that he is ready at once (not while
  Garurumon's fair duel is pending: that counter is the duel's then). The game's own summit (one or two roots broken)
  rolls the original's station at its end; its farewell in File City (`arcs/summit/farewell.py`) closes it again and
  sets the same clocks, so both endings start the cycle the same way.
- `fragment-portal.py` (File City, script 162): a save that comes to the option on after an original station was beaten
  (the portal closed, Koromon recruited) enters the cycle on its next visit the same way: Koromon and Punimon leave (the
  original's 20-day roll needs both, so it stops) and the clocks are set as at the ending. With the portal at 0, no
  Koromon and the clock at 20, the portal opens, without a word, on one of the Generals whose fragment is missing; the
  Back Dimension's chests refill, once a cycle. If the three fragments are already owned (bag or Item Keeper), no
  station opens: Jijimon sends the tamer to the summit. With NEW DIGIMON off the same state is the original's (the roll
  below); a door left open is closed then (its fragments stay in the machine, so the Generals pay them again once the
  option is on).
- The stations (`fragment-*.py`): in the cycle a win recruits Yuramon as the original, owes one Chain Melon, and neither
  brings Koromon back nor resets the clock. After the first and the second General Analogman says nothing: the portal
  moves on to the next one. With the third fragment owned it closes, and that station's scene ends with Analogman, "Come
  to Mt. Infinity, kid.", its very last box (after the tamer's closing line, before the warp to the city). The rewards are the same as
  outside the cycle: 9999 bits in the slot, the DV Chip, and the fragment while it is not owned (so a fragment at the Item
  Keeper is never paid twice).
- Jijimon (`city/jijimons-house*.py`): at the next talk after a General he gives the original's Chain Melon scene, with
  a first line about the chaotic Mega Digimon and a thanks line of the mod's own (the same full-bag handling). The count owed is kept in two recruit bits that
  mean nothing else in the cycle, Punimon's (1) and Tanemon's (2): Generals beaten without a visit in between are paid
  one scene a talk, up to three. With the option off, coming home drops what was owed. While the three fragments are
  owned and not yet in the machine, he says "It seems Analogman has really returned. Take the three fragments to his
  machine. Let's end his evil once and for all." at each talk (after the third General's scene in the same talk), and
  then opens his usual menu. A fragment left at the Item Keeper keeps the line up after a summit visit.
- `chaos-lord.py` (the summit, 225): after Digitamamon's scene, with the Generals done (portal 0) and the three fragments
  in the bag, the machine takes them and opens the door. With the door open the scene plays: Chaosdramon, then Analogman
  as NeoCrimson. Chaosdramon comes out with the summoning of the summit's first Machinedramon: the game plays that effect
  only on NPC slot 0, so the script spawns him there and the executable gives the slot his species, stats and voice
  (patch `Chaos-summoning-...`), until the screen loads again. A lost fight wakes the tamer at Jijimon's (the engine's own) and the door stays open: the next visit fights again, with no
  Generals and no fragments. The win closes the door and resets Analogman's clock: 20 days later he comes back and the
  cycle starts over. The first win gives the medal Chaos Breaker (medal 27, trigger 637, `engine.medal_chaos_breaker`)
  with the base's medal line (File City's ending, `text.s162.sec254.u3`). Fragments at the Item Keeper count as owned for the stations and Jijimon, but the machine takes
  them only from the bag. Chaosdramon and NeoCrimson pay no bits. Analogman leaves the screen during the first fight: a
  fight waits for every visible bystander to run off, and that model has no run clip, so the game would hang on the
  "BATTLE" banner.
- Machinedramon (`arcs/factory/machinedramon*.py`): with NEW DIGIMON on, after the ending, once the town has reopened
  (`factory_giromon_beaten`) and while his clock is at 20 or more, 158's door leads to the wrecked computer room (160) whatever
  the town's state, Giromon is not there, and the rebuilt Machinedramon waits where it stood; Andromon (157) tells of
  it. The original's sheet: HP and MP 9999, Offense 999, Defense, Speed and Brains 800, 9999 bits, no item. A win sets
  his clock to 0 (20 days); a loss leaves it. The clock is the counter the original reads only while Garurumon's fair
  duel is pending: a win there delays a pending duel by one day at most, and a duel promised after the ending stamps the
  counter with the year (STORE_DATE), which adds at most that many days to Machinedramon's wait.

New Game+ starts from a new save's portal and counters, so a new run starts outside the cycle. With NEW DIGIMON
off everything is the original's: the portal every 20 days, the Machinedramon stations, the summit untouched, 158's door
to 159 or 160. `tools/dev/playtest/analogman_cycle.py` plays the cycle and the rematch (and `--new-digimon-off`);
`tools/dev/playtest/chaos_lord.py` plays the summit's scene alone.
