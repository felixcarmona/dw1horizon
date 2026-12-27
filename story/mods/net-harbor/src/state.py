# Net Harbor's saved state. The island mod's flags (717-788) are all taken but two, so the arc keeps its state in the story
# bits the island mod leaves: the triggers 0x9041-0x908F (single bits of the saved wide registers w2-w8, see its state.py).
# This mod takes 0x9041-0x9055. The stages are one bit each, set in order and never cleared:
#   not ARRIVED -> ARRIVED -> BAIT -> DAWN -> GANG -> JOINED (Crabmon has gone to File City); the second half goes on at 0x9052.
from dw import *

GAME_CLEARED = 50     # the game's TRIGGER_BEATEN_GAME_ONCE (the arc opens after it)

ARRIVED = 0x9041       # Hookmon's boat taken once
BAIT = 0x9042          # the sardine is in the big net
DAWN = 0x9043          # slept (or baited at dawn): the thieves are at the net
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
# 0x9052-0x9055: free for the second half
