# The Arena lobby, both of its screens: 208 until the ending, 223 after it (every way in loads 223 once engine.game_beaten is
# set, and there Airdramon and MetalGreymon stand beside Greymon). Kotemon used to train here; since 2026-12-23 (Panon) a recruited
# Kotemon lives in the Green Gym 112 (city/green-gym.py), so the lobby has no Kotemon on either screen.
# Hagurumon runs the online link on both screens (below).
from dw import *
from dw.base.arena_lobby_208 import lobby_208 as lobby208, greymon as greymon208
from dw.base.arena_lobby_223 import lobby_223 as lobby223, greymon as greymon223

# Hagurumon runs the online link (docs/handoff/online-battles-plan.md 2.9), on both screens: the smallest model (5 bones).
# It stands against the west wall, the same point on both floors. At (-650, 650) it sat in the neck between entry 3's
# bay and the floor: a flood with a large partner's body (radius 250, tools/maps/reach.py) from entry 2 no longer reached entry 3.
# At (-1050, -250) every entry stays reachable from every other with the tamer (radius 100) and with radius 250.
online208 = lobby208.npc(Species.Hagurumon, at=(-1050, -250), behaves_like=greymon208)
online223 = lobby223.npc(Species.Hagurumon, at=(-1050, -250), behaves_like=greymon223)


# The online link: the menu lives in the library script 203 (city/online-link.py); script 168 has no room for it.
@online208.on_talk
def talk():
    pstat(240).set(0x80)      # the library's guard: the link's status first
    jump_to_script(203, 1)


@online223.on_talk
def talk():
    pstat(240).set(0x80)
    jump_to_script(203, 2)
