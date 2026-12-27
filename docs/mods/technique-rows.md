# The new technique rows

The original game has seven rows of eight techniques (Fire, Battle, Air, Earth, Ice, Machine, Filth). Five more rows
join them: **Darkness**, **Light** and **Water** (ids 122 to 145), then **Weapon** and **Earth** (ids 146 to 161),
eight techniques each. A species lists them like any other technique, they are learned the same ways (in battle, by
brain training, as the gift of an evolution), and the Techset screen scrolls through twelve rows.

The original's fourth row is plants, insects and poison, and the game data has always called it `nature`; the screen
called it Earth. Since the row of rock came, the screen says **Nature** for the fourth row and **Earth** for the new
one. Its techniques did not change.

## The techniques

Power, MP and accuracy are `content/techniques/<id>-<name>.json`; the names of the ten languages are
`text/<language>/names.json`.

| Id | Name | Power | MP | Reach | What it does |
|---|---|---|---|---|---|
| 122 | Shadow Claw | 60 | 9 | close | |
| 123 | Dark Bolt | 170 | 30 | shot | |
| 124 | Nightmare | 110 | 36 | shot | may confuse (45%) |
| 125 | Evil Whisper | 0 | 20 | shot | takes 20% of the target's Defense, once per fighter and battle |
| 126 | Death Grip | 300 | 60 | close | may stun (8%) |
| 127 | Venom Mist | 130 | 62 | area | may poison (50%) |
| 128 | Black Gate | 440 | 78 | shot | may flatten (10%) |
| 129 | Abyss Requiem | 620 | 125 | area | may confuse (20%) |
| 130 | Holy Spark | 60 | 10 | close | |
| 131 | Shining Arrow | 170 | 34 | shot | |
| 132 | Blessing | 0 | 40 | self | gives back 10% of the full HP |
| 133 | Sacred Shield | 0 | 22 | self | Defense up 25% |
| 134 | Flash Burst | 150 | 58 | area | may stun (30%) |
| 135 | Judgment Ray | 410 | 70 | shot | |
| 136 | Heaven's Ring | 380 | 92 | area | may stun (12%) |
| 137 | Grand Cross | 600 | 120 | shot | |
| 138 | Bubble Shot | 58 | 8 | shot | may flatten (20%) |
| 139 | Aqua Jet | 160 | 26 | shot | |
| 140 | Rain Dance | 0 | 18 | self | Speed up 20% |
| 141 | Whirlpool | 180 | 58 | area | may confuse (40%) |
| 142 | Hydro Cannon | 360 | 55 | shot | |
| 143 | Sea Crush | 300 | 62 | close | may stun (12%) |
| 144 | Tidal Wave | 400 | 88 | area | may flatten (15%) |
| 145 | Ocean Fury | 560 | 112 | area | |
| 146 | Quick Slash | 60 | 8 | close |  |
| 147 | Blade Throw | 150 | 24 | shot |  |
| 148 | Armor Break | 0 | 20 | close | takes 25% of the target's Defense, once per fighter and battle |
| 149 | War Stance | 0 | 20 | self | Offense up 20% |
| 150 | Cross Cutter | 230 | 36 | close | may flatten (12%) |
| 151 | Whirling Edge | 210 | 50 | area | may stun (10%) |
| 152 | Giant Cleave | 390 | 60 | close | may stun (10%) |
| 153 | Final Edge | 540 | 96 | shot |  |
| 154 | Rock Throw | 64 | 10 | shot |  |
| 155 | Sand Blast | 110 | 28 | area | may confuse (30%) |
| 156 | Stone Skin | 0 | 24 | self | Defense up 30% |
| 157 | Boulder Crash | 220 | 42 | shot | may flatten (20%) |
| 158 | Fissure | 270 | 62 | area | may stun (20%) |
| 159 | Stalagmite | 430 | 73 | shot |  |
| 160 | Landslide | 450 | 95 | area | may flatten (18%) |
| 161 | Gaia Quake | 650 | 130 | area | may stun (15%) |

## How they hit

As in the original game, most shots and areas hit by position: the blow lands where the technique is, and a target
that has walked away from there is not touched. The accuracy roll comes after, for those it reaches.

- **A shot that flies** (Shining Arrow, Bubble Shot, Aqua Jet, Hydro Cannon, Blade Throw) is aimed when it leaves,
  hits whoever it meets on the way and flies on a little past its mark when it meets nobody.
- **A blow that lands on a spot** (Dark Bolt, Black Gate, Judgment Ray, Grand Cross, Rock Throw, Boulder Crash) hits
  what stands on that spot when it lands.
- **An area** (Abyss Requiem, Heaven's Ring, Fissure, Landslide) hits everybody inside its circle, and the moving
  ones (Tidal Wave, Whirling Edge) everybody they pass over.
- **Locked on its target**, which only the accuracy roll saves: Nightmare, Evil Whisper, Venom Mist, Flash Burst,
  Whirlpool, Ocean Fury, Final Edge, Sand Blast, Stalagmite and Gaia Quake. About a third of the original's shots
  and areas are locked too.

`shot`, `strike` and `each_within` of `tools/technique_effects/kit.py` are the three ways; `hit` is the locked one.

## The support techniques

`Move.status` says what a technique does besides damage and `Move.statusChance` is its percent
(`include/dw/tech_rules.h`, shared by the field battle, the tournament and the versus fight):

- **5, healing**: the caster gets back that share of its full HP, and the amount rises over it in green, as damage
  does in white. A partner heals three times a battle and an enemy or a tournament rival twice. Nobody heals at full
  HP. Left to itself a partner heals only below 60% of its HP and an enemy below 50%; an order of the player heals
  at any HP below the full.
- **6 and 7**: Defense or Speed up, as the original's buff techniques do.
- **8**: the fighter it reaches loses that share of its Defense, once per fighter and battle.
- **9**: Offense up, the way 6 and 7 raise Defense and Speed.

## Type chart

`content/tables/type-factors.json` is twelve by twelve. Darkness and Light do double damage to each other and half to
their own. Water does double damage to Fire and Filth, one and a half to Machine, and half to Earth, Ice and Water;
Fire and Machine do half to it, Air double and Nature one and a half.

Weapon does one and a half to Nature, half to Machine and Earth and double to Filth; Machine does one and a half to
it and Nature half. Earth does double damage to Machine and Filth, one and a half to Fire, and half to Air, Nature
and Earth; Water does double to it, Nature and Ice one and a half, and Fire, Weapon and Earth half.

## Who uses them

A species' three specialties are the rows it learns from (`specialties` in `content/species/<id>-<name>.json`).
Twenty-five species have Darkness as their first specialty, fourteen Light and thirty Water; more have one of them
as a second or third. Fourteen have Weapon first (Kotemon, Musyamon, Knightmon, Gallantmon and other blades) and
sixteen Earth (Gotsumon, Golemon, Drimogemon, Monochromon, Triceramon and other rock and burrowing Digimon), with
a few more as a second or third. Where a species took a new row it gave up one that did not suit it (Devimon's Ice, Seadramon's
Fire). The wild Digimon and bosses of those species cast the new techniques (`content/maps/*.json`).

An Ultimate holds up to four techniques of its first new row and three of another, and a Mega four and two: where a
list was full, the technique took the place of a weak original one that no wild Digimon of the species casts, and the
list keeps at least three of each row it trains. A finisher (ids 58..112) never gives up its place: `tools/species.py
lint` stops a partner without one. The last three of a row have no learning chance for a third specialty, in battle
or in the gym, so a species whose third specialty is one of the five rows holds only the lower techniques of it.
BlueMeramon is the exception: it keeps Black Gate because the wild ones cast it.

Every technique of the five rows is on some list, and each is cast in a fight that can be had again: by wild
Digimon that come back each time the screen is entered. A move list in `content/maps/*.json` is not enough for that:
the slot must be filled (MAPHEAD `set_digimon` or the script's `spawn`) and talking to it must fight. The Coelamon of
Coela Point and the Brachiomon of the Ancient Glacial Region are scenery, and several named Digimon fight once.
`tools/caster_audit.py` reads the three sources and prints who really casts what, and
`tools/test_repeatable_casters.py` fails when a technique of the five rows loses its last repeatable caster.

| Row | Lower techniques | Upper techniques |
| --- | --- | --- |
| Darkness | Goblimon, Tsukaimon, DarkLizardmon, Shamamon, Hyogamon, IceDevimon, Gururumon, Saberdramon, Soulmon | Venom Mist and Black Gate: BlueMeramon (Ice Sanctuary, Back Dimension) and Soulmon (Grey Lord's Mansion); Abyss Requiem: Soulmon, and BlackWarGreymon, who fights again whenever it is asked |
| Light | Piddomon (Mt. Infinity, Back Dimension) | Judgment Ray, Heaven's Ring and Grand Cross: Piddomon |
| Water | ModokiBetamon (Native Forest, Digimon Bridge, Mangrove Region), Gekomon (Geko Swamp) | Whirlpool, Hydro Cannon and Sea Crush: both; Tidal Wave and Ocean Fury: Gekomon |
| Weapon | SnowGoblimon (Freezeland), Fugamon (Misty Trees) | War Stance, Cross Cutter, Whirling Edge, Giant Cleave and Final Edge: Fugamon and the two Tekkamon of the Back Dimension |
| Earth | Gotsumon, SandYanmamon, NiseDrimogemon, Golemon, Vermilimon | Stalagmite and Landslide: Vermilimon and Golemon (Mt. Infinity); Gaia Quake: Golemon (Mt. Infinity, Back Dimension) |

Light has one wild species that comes back, and the last two Water techniques and Gaia Quake have one: no other
repeatable wild Digimon has the row. The last technique of a row is cast with a weight of 10 of 100. Soulmon,
Fugamon, Golemon, Gekomon and Piddomon have the upper techniques on their lists for that (in place of techniques of
rows they do not train, or weak ones no wild Digimon of the species casts), so these Champions can learn them when
raised. ModokiBetamon is only met as an enemy.

The seven original rows are covered the same way: every technique is cast by wild Digimon that come back each time
the screen is entered, not only by bosses and training. The Mech row comes from Guardromon (Power Crane, Metal
Sprinter, All Range Beam, Full Potential, Reverse Prog in the Factorial Town), Tankmon (Pulse Laser in Toy Town and the
Back Dimension, Delete Program in the Back Dimension), Hagurumon (Metal Sprinter, Reverse Prog) and the two Tekkamon of
the Back Dimension (Delete Program, All Range Beam, Pulse Laser and, last of the row, DG Dimension). Inifinity Burn is
cast by two Vermilimon of Mt. Infinity (it takes Spit Fire's place on their list), Aurora Freeze by the Hyogamon of
Freezeland and the Ice Sanctuary, and Big Rnd Toss and Ult Poop Hell by the Geremon and PlatinumSukamon of the Factorial
Town.

A model has an attack animation for each technique of its list. A species that got techniques added plays one of
its own attack clips for each of them: an imported model names the clip in `technique_aliases`
(`content/models/imports/models.json`), an original one in `model.slot_aliases` of its species file.
That holds for the species only met as enemies too (the wild twins 128..179 and the other enemy-only originals):
technique `i` of the list plays slot `0x2E + i` and the game reads the table entry without a bound, so a listed
technique with no clip would play animation data as an offset. The build writes the aliased model of every disc
original that has `model.slot_aliases` (the disc's model or its replacement `model.file`), and `species.py lint
--files` fails on a listed technique whose slot has no clip. A field-only model with no attack clip at all (Analogman,
Jijimon, Kuwagamon 169) is exempt.

## Saves

A learned technique is one bit. The 58 original bits stay where they were and the new rows take bits 64 to 87 of the
same field, which the original left unused, so a save of an earlier release loads as it is. Its partner already has
its form, so on that first load it learns the first technique of each new row its species lists (Shadow Claw, Holy
Spark, Bubble Shot); the rest it learns as any other. The Weapon and Earth rows take bits 88 to 103 and do the same
for a save made before them (Quick Slash, Rock Throw); the save's layout number says which rows it has seen.

A species list can change between releases, and a save keeps its selected techniques as list positions. On every load
a selected position whose technique the partner never learned is dropped (`dropUnlearnedSelections`); a partner left
with none selects its first learned technique, and one that has learned nothing of its list keeps what it had. A selected position whose list entry no longer exists at all (Zudomon's list lost its last two in 0.0.15) is dropped too and never kept: the Techniques tab would read a technique name from past the table's end and hang.

## Effects

Every one of the 40 effects is ours: a script for the battle's effect machine and a small texture, both made by
`tools/technique_effects` (`kit.py` is what they are built with; `dark.py`, `light.py`, `water.py`, `weapon.py` and
`earth.py` are the rows). `tools/derive/steps/effects.py` packs them into the effect file at build. Nothing of them comes from the
disc. To change one, edit its function and rebuild; `tools/playtest/technique_proof.py` casts a technique in the
emulator and records it.

## The cups

Three specialty cups join the arena's calendar, twice in the 30 days each: the **Dark Cup** (internally `DARK_CUP`), the **Holy Cup** and
the **Aqua Cup**, for the Ultimate and Mega species with that row among their specialties, in any slot (the rule cups of
[the engine patches](../reference/engine-patches.md)). The winner gets 5000 bits and a Muscle Yam, a Sage Fruit or
a Power Ice. The **Blade Cup** and the **Rock Cup** (internally `GAIA_CUP`) do the same for Weapon and Earth, with an Offense Chip and a
Defense Chip. Their banners are `content/localized/tournament/new-cups/<language>/`.
