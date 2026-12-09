# The Back Dimension portal (pstat 16: 1 the Ice Sanctuary, 2 the mansion basement, 3 the Ogre Fortress) skips the
# stations whose Board Fragment the tamer owns (bag or Item Keeper): roll_the_portal draws among the stations whose fragment
# is missing, so a run is sent to them; with none or all three owned it is the game's own draw of 1-3.
# NEW DIGIMON off pays the fragments too (the same stations), so the rule is the same there. The story's rolls: the city's
# every 20 days and the old saves' portal (here), and the summit's reward (arcs/summit/summit.py, a copy of the def).
from dw import *
from dw.names import *
from dw.base.file_city_168 import city_168


# Every 20 days the base unrecruits Koromon and Punimon and rolls the station. This runs before the base's enter and does
# the same with the story's roll, so the base's own roll, whose guard then fails, does not run. The base empties the Back
# Dimension's chests when its draw is the fortress (3); so does this one.
@city_168.on_enter(when=recruited(Species.Koromon) and recruited(Species.Punimon) and days_since_passed_out >= 20)
def the_portal_moves():
    unrecruit(Species.Koromon)
    unrecruit(Species.Punimon)
    roll_the_portal()
    if back_dimension_portal == 3:
        chest_back_dimension.ray_gun.clear()
        chest_back_dimension.quick_chip.clear()
        chest_back_dimension.mp_chip.clear()
        chest_back_dimension.def_chip.clear()
        chest_back_dimension.brain_chip.clear()
        chest_back_dimension.off_chip.clear()
        chest_back_dimension.hp_chip.clear()


# The curse was cleared for good with the three roots broken (and 4.4 never set it): no portal and no Koromon from a station
# beaten is a state the game itself never reaches after its ending (0.0.2 saves).
@city_168.on_enter(when=engine.game_beaten and back_dimension_portal == 0 and not recruited(Species.Koromon))
def the_curse_comes_back():
    roll_the_portal()
    days_since_passed_out.set(0)


def roll_the_portal():
    raw.store_random(back_dimension_portal, 2)          # the game's draw: 0-2, 0 is the fortress (3)
    if back_dimension_portal == 0:
        back_dimension_portal.set(3)
    # one draw among the stations whose fragment is still missing (none owned, or all three: the game's draw stands)
    if has(Item.BoardFragment1, keeper=True):            # the fortress's (3)
        if has(Item.BoardFragment2, keeper=True):        # the ice hall's (1)
            if not has(Item.BoardFragment3, keeper=True):
                back_dimension_portal.set(2)
        elif has(Item.BoardFragment3, keeper=True):      # the basement's (2)
            back_dimension_portal.set(1)
        else:
            raw.store_random(back_dimension_portal, 1)  # 1 or 2
            if back_dimension_portal == 0:
                back_dimension_portal.set(2)
    elif has(Item.BoardFragment2, keeper=True):
        if has(Item.BoardFragment3, keeper=True):
            back_dimension_portal.set(3)
        else:
            raw.store_random(back_dimension_portal, 1)  # 2 or 3
            back_dimension_portal.add(2)
    elif has(Item.BoardFragment3, keeper=True):
        raw.store_random(back_dimension_portal, 1)      # 1 or 3
        if back_dimension_portal == 0:
            back_dimension_portal.set(3)
