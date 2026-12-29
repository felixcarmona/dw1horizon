# File City, Tortomon (species 261, a Champion): he joins the city when he reaches it, three game days or more after he agreed to
# come along at Dragon Eye Lake (arcs/residents/tortomon-lake.py). The join is on the first entry of the lower city or the upper
# square from that day on (a silent recruit: the game's own join announcement); the saved day is w5 (see state.py).
# He stands on the upper square (screens 168 to 179, every variant) by the pond in the east pocket, at (1800, -700), open ground in all
# twelve (free at a 150 pad in each one's collision), on the route to the east exit. By day (8:00-15:59) he takes slot 1 (Sukamon's,
# whom the base places from 16:00 to 19:59: story/base/maphead/hooks.py L231, the chain the mod builds use), from 16:00 to 23:59 slot 2
# (Myotismon's, who stands from 00:00 to 04:59 once trigger 727 is set; Andromon no longer visits the square), so he never stands
# with the NPC of his slot: a shared slot is rewritten to his map row, which makes the base spawn of that slot refuse. He is away
# 00:00 to 07:59, from 20:00 while Mummymon is a resident (city/mummymon-square.py: his models and Mummymon's do not fit the heap
# together), by day while Kokatorimon is a resident and trigger 84 is not set, and during the early scene that runs from trigger 354 to 88.
# The base's other scene guards (354/355, 87/205) are not copied: the MAPHEAD has no room for them. His talk is in city/tortomon-talk.py.
from dw import *
from ..state import TORTOMON_AGREED, TORTOMON_ARRIVED

square = screen(Screen.file_city_168, Screen.file_city_169, Screen.file_city_170, Screen.file_city_171, Screen.file_city_172,
                Screen.file_city_173, Screen.file_city_174, Screen.file_city_175, Screen.file_city_176, Screen.file_city_177,
                Screen.file_city_178, Screen.file_city_179)
lower = screen(Screen.file_city_180)

# By day (8:00-15:59) in slot 1, from 16:00 to 23:59 in slot 2; absent 0:00-7:59. A Palmon screen cannot hold him
# beside Myotismon (slot 2, 0:00-4:59) or Kokatorimon (4:00-7:59), and from 20:00 he steps aside for Mummymon's evening.
# The scene guard (354 not yet at 88) is the one script 162's heap needs; MAPHEAD has no room for the base's other scene guards.
tortomon_day = square.npc(Species.Tortomon, slot=1, shares=True, at=(1800, -700), autotalk=False,
                            when=recruited(Species.Tortomon) and clock.hour >= 8 and clock.hour < 16
                            and not (not trigger(84) and recruited(Species.Kokatorimon))
                            and not (trigger(354) and not trigger(88)))
tortomon_night = square.npc(Species.Tortomon, slot=2, shares=True, at=(1800, -700), autotalk=False,
                            when=recruited(Species.Tortomon) and clock.hour >= 16
                            and not (clock.hour >= 20 and recruited(Species.Mummymon))
                            and not (trigger(354) and not trigger(88)))

GONE = 84      # scratch: today's number, counted down
COUNT = 85     # scratch: how far w5 was counted down, to put it back
DAYS = 86      # scratch: the game days since the saved day, modulo 30


def days_since():
    pstat(GONE).set(clock.day)
    pstat(GONE).add(1)
    pstat(COUNT).set(0)
    while pstat(GONE) >= 1:
        if w5 == 0:
            break
        pstat(GONE).sub(1)
        raw.sub_w(w5, 1)
        pstat(COUNT).add(1)
    if w5 >= 1:                  # the saved day is later in the month than today: it wrapped
        pstat(GONE).set(30)
        while w5 >= 1:
            raw.sub_w(w5, 1)
            pstat(GONE).sub(1)
            pstat(COUNT).add(1)
    while pstat(COUNT) >= 1:
        raw.add_w(w5, 1)
        pstat(COUNT).sub(1)
    pstat(DAYS).set(pstat(GONE))


def arrives_if_due():
    days_since()
    if pstat(DAYS) >= 3:
        trigger(TORTOMON_ARRIVED).set()
        recruit(Species.Tortomon, prosperity=2)


@lower.on_enter(when=trigger(TORTOMON_AGREED) and not trigger(TORTOMON_ARRIVED))
def tortomon_reaches_the_lower_city():
    arrives_if_due()


@square.on_enter(when=trigger(TORTOMON_AGREED) and not trigger(TORTOMON_ARRIVED))
def tortomon_reaches_the_square():
    arrives_if_due()
