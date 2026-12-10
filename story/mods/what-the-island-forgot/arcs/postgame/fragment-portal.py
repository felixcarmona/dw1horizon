# The Back Dimension portal (pstat 16: 1 the Ice Sanctuary, 2 the mansion basement, 3 the Ogre Fortress) skips the
# stations whose Board Fragment the tamer owns (bag or Item Keeper): roll_the_portal draws among the stations whose fragment
# is missing, so a run is sent to them; with none or all three owned it is the game's own draw of 1-3.
# NEW DIGIMON off pays the fragments too (the same stations), so the rule is the same there. The story's rolls: the city's
# every 20 days and the old saves' portal (here), and the summit's reward (arcs/summit/summit.py, a copy of the def).
from dw import *
from dw.names import *
from dw.base.file_city_168 import city_168
from ...state import CHAOS_DOOR_OPEN


# The Analogman cycle (NEW DIGIMON on; README.md) has no flag: the portal says where it stands (state.py). A save comes
# into it on the first File City visit with the option on after an original station was beaten (the portal closed and
# Koromon recruited): Koromon and Punimon leave (the base's 20-day clock stops: no station win recruits Koromon in the
# cycle) and Analogman's clock is set one day short of its 20, so he comes back the next day. The ending does the same
# (arcs/summit/summit.py). Machinedramon (arcs/factory) shares garurumon_promise_days as his clock; it is raised to 20 here
# so that he is ready at once, unless Garurumon's fair duel is pending (that clock is his then; the duel is never moved).
# This runs first, so the base's 20-day roll (the next handler, and the base's own) does not.
@city_168.on_enter(when=engine.game_beaten and back_dimension_portal == 0 and recruited(Species.Koromon))
def analogman_cycle_starts():
    raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
    if engine.arg != 0:
        unrecruit(Species.Koromon)
        unrecruit(Species.Punimon)
        days_since_passed_out.set(19)
        if garurumon_promise_days < 20:
            if recruited(Species.Garurumon) or not garurumon_duel_promised:
                garurumon_promise_days.set(20)


# NEW DIGIMON off with the summit's door open: the door closes (the fragments stay in the machine: the Generals pay them
# again once the option is on) and the portal is closed, so the next handler brings back the original's post-game.
@city_168.on_enter(when=back_dimension_portal == CHAOS_DOOR_OPEN)
def analogman_cycle_stops():
    raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
    if engine.arg == 0:
        back_dimension_portal.set(0)


# Off: the curse was cleared for good with the three roots broken (and 4.4 never set it): no portal and no Koromon from a
# station beaten is a state the game itself never reaches after its ending (0.0.2 saves, or a save leaving the cycle).
# It is handed to the 20 days below, which roll the portal at once.
# On, that is the cycle's rest: Analogman comes back 20 days after the summit's win (the first time, a day after the
# ending): Jijimon tells of it and the portal opens on the first General, the fortress's (the stations then send it on,
# fragment-*.py). The base empties the Back Dimension's chests when the portal goes to the fortress; so does this. With
# the three fragments already owned (a save from before the cycle, or the summit not yet visited) Jijimon sends the tamer
# to the summit instead, and says it again every 20 days while the machine waits.
@city_168.on_enter(when=engine.game_beaten and back_dimension_portal == 0 and not recruited(Species.Koromon))
def the_curse_comes_back():
    raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
    if engine.arg == 0:                     # the next handler's roll (one copy of it: script 162 is near its limit)
        recruit(Species.Koromon)
        recruit(Species.Punimon)
        days_since_passed_out.set(20)
    elif days_since_passed_out >= 20:
        if has(Item.BoardFragment1, keeper=True) and has(Item.BoardFragment2, keeper=True) and has(Item.BoardFragment3, keeper=True):
            narrator.say(page("{color 7}Jijimon {color 1}", "Analogman waits at the summit.", "Take the three fragments to", "his machine, my boy."))
            days_since_passed_out.set(0)
        else:
            narrator.say(page("{color 7}Jijimon {color 1}", "That evil feeling is back...", "Analogman has returned! His", "Generals wait in the dark."),
                         page("{color 7}Jijimon {color 1}", "The first is in the Ogre", "Fortress. Be careful!"))
            back_dimension_portal.set(3)
            chest_back_dimension.ray_gun.clear()
            chest_back_dimension.quick_chip.clear()
            chest_back_dimension.mp_chip.clear()
            chest_back_dimension.def_chip.clear()
            chest_back_dimension.brain_chip.clear()
            chest_back_dimension.off_chip.clear()
            chest_back_dimension.hp_chip.clear()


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
