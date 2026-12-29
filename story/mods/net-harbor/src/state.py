# Net Harbor's saved state. The island mod's flags (717-788) are all taken but two, so the arc keeps its state in the story
# bits the island mod leaves: the triggers 0x9041-0x908F (single bits of the saved wide registers w2-w8, see its state.py).
# This mod takes 0x9041 and 0x9044-0x906C (0x9042 is Jijimon's Elecmon news and 0x9043 Mummymon's first talk, see the island mod's state.py). The stages are one bit each, set in order and never cleared:
#   not ARRIVED -> ARRIVED -> BAIT -> DAWN -> GANG -> JOINED (Crabmon has gone to File City);
#   then LOW_TIDE -> PLATE -> REEF (Divermon) -> BOSS_WON -> ANCHOR -> PEACE (the party) -> OCTO_JOINED.
from dw import *

GAME_CLEARED = 50     # the game's TRIGGER_BEATEN_GAME_ONCE (the arc opens after it)

ARRIVED = 0x9041       # Hookmon's boat taken once
BAIT = 0x906B          # the sardine is in the big net (0x9042 and 0x9043 are taken)
DAWN = 0x906C          # slept (or baited at dawn): the thieves are at the net
GANG = 0x9044          # the gang beaten in the Shipyard
JOINED = 0x9045        # Crabmon is in File City

TOLD_BAIT = 0x9046     # Octomon told where the bait goes
ANCHOVY_GIVEN = 0x9047 # Octomon's Digianchovy, once
CHASE = 0x9048         # the thieves have run: Gizamon A in the boat, Otamamon and Gizamon B on the Plaza
OTAMAMON_OUT = 0x9049  # fed under the scale
GIZ_A_DOWN = 0x904A    # the boat's Gizamon beaten
GIZ_B_OUT = 0x904B     # the bell rung
CRAB_ASKED = 0x904C    # Crabmon asked for a Digimackerel

PRIZE_SARDINE = 0x904D # the board's prizes, each given once
PRIZE_MACKEREL = 0x904E
PRIZE_TUNA = 0x904F
PRIZE_CHARM = 0x9050
BAIT_RETURNED = 0x9051 # Otamamon gave the bitten sardine back (all three thieves found)
PRIZE_EEL = 0x9052     # the board's other three sea fish
PRIZE_SQUID = 0x9053
PRIZE_MARLIN = 0x9054

# The second half
LOW_TIDE = 0x9055      # the bell rang and the tide went out; it stays out until the party (after it the clock decides)
PLATE = 0x9056         # the brass plate found among the pools
REEF = 0x9057          # Divermon has gone to File City; Submarimon takes his place
BOSS_WON = 0x9058      # MetalSeadramon beaten
ANCHOR = 0x9059        # the anchor pulled out, the deal made
PEACE = 0x905A         # the party at the Tavern (bits and the Abyss Scale given)
OCTO_ASKED = 0x905B    # Octomon asked for one of each: sardine, mackerel, tuna
OCTO_SARDINE = 0x905C  # in his pot
OCTO_MACKEREL = 0x905D
OCTO_TUNA = 0x905E
OCTO_JOINED = 0x905F   # Octomon is in File City (the Restaurant); Gesomon runs the Tavern
CHEST_BREAKWATER = 0x9060  # the four chests, open once taken
CHEST_COVE = 0x9061
CHEST_GALLERY = 0x9062
CHEST_YARD = 0x9063
TREMOR = 0x9064        # the Gallery's tremor line, once
DIVE_OUT = 0x9065      # Divermon is out on a paid sea expedition (Treasure Hunt 209); cleared when its find is handed over
DIVE_DAY1 = 0x9066     # the day (0-29) he set out, in binary (DIVE_DAY1 + 2 DIVE_DAY2 + 4 ... + 16 DIVE_DAY16): the saved
DIVE_DAY2 = 0x9067     # counters are all taken by the other mods, the triggers are not
DIVE_DAY4 = 0x9068
DIVE_DAY8 = 0x9069
DIVE_DAY16 = 0x906A
