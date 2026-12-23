# Tropical Jungle (screen 11): a Crabmon comes out of the water while it rains. It stands on the sand below the grass, in
# the view the player gets on arriving: its first spot (350, -1150) was at the very bottom of the screen, under the care
# bars, so it could only be seen by walking on top of it. Now (Panon, 2026-12-18) on the purple spot he marked on the sand, (-275, -1063).
from dw import *
from dw.base.tropical_jungle_11 import jungle
from ...state import daily_gifts

rain_crabmon = jungle.npc(Species.Crabmon, at=(-275, -1063), hp=1500, mp=2300, offense=420, defense=220, speed=100, brain=150, bits=500,
                            autotalk=True, flees=True, still=True, when=weather.rain)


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


@rain_crabmon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if pstat(TODAY) == 0 and random.chance(25):
            give(Item.PowerFruit)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                mark_given()
                narrator.say("Received a {item Item.PowerFruit}.")
