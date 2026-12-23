# Path Thru Mt. Panorama (screen 18, MIHA00): the stationary Goblimon in the middle of the path, the one at (-279, -1325), is gone (Panon's
# request): the night one (slot 4) steps away as the screen is entered, and the day one (slot 0) gives its place to a Thundermon that
# rides in with the storm, by day or night, on the ring Panon marked in the middle of the path (the same visitor as the one on screen 20,
# panorama-storm.py: same stats, same fight, same Speed Leaf). In any other weather slot 0 stays empty. The other Goblimon (412, -1867)
# and the Aruraumon and Gotsumon patrols stay.
from dw import *
from dw.base.path_thru_mt_panorama_18 import goblimon0, slot4
from ...state import daily_gifts

path = screen(Screen.path_thru_mt_panorama_18)

path_thundermon = take_over(goblimon0, species=Species.Thundermon, at=(-235, -579), hp=1700, mp=2400, offense=420, defense=200, speed=185, brain=175,
                            bits=450, autotalk=True, flees=True, still=True, when=weather.storm)


# The game places the night Goblimon (slot 4) in the setup when it is not day (7 to 19): it steps away as the screen is entered.
@path.on_enter(when=weather.clear or not weather.clear)       # (always: the base's own entry code runs after it)
def no_night_goblimon():
    if clock.hour < 7 or clock.hour >= 19:
        slot4.leave()


# The visitor fights as any wild Digimon (the open battle, fight()); a win has a 25 % chance of a stat item, one a game day,
# shared by all the weather visitors and kept in daily_gifts: the game day + 1 of the last gift (see state.py); Mushroomon and Pumpkinmon have their own records.
TODAY = 88            # scratch: 1 when a weather visitor has given today
LEFT = 89             # scratch: the countdown
SAVED = 87            # scratch: the saved day read back, then counted down with LEFT


def gift_was_today():
    pstat(TODAY).set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    pstat(SAVED).set(daily_gifts)
    while pstat(LEFT) >= 1:
        if pstat(SAVED) == 0:
            break
        pstat(LEFT).sub(1)
        pstat(SAVED).sub(1)
    if pstat(LEFT) == 0 and pstat(SAVED) == 0:
        pstat(TODAY).set(1)


def mark_given():
    daily_gifts.set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    while pstat(LEFT) >= 1:
        daily_gifts.add(1)
        pstat(LEFT).sub(1)


@path_thundermon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if pstat(TODAY) == 0 and random.chance(25):
            give(Item.SpeedLeaf)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                mark_given()
                narrator.say("Received a {item Item.SpeedLeaf}.")
