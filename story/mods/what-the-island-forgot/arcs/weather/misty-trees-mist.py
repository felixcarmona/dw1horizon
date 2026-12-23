# Misty Trees (screen 115, MIST01): a second Kyukimon drifts in the mist (Panon's request), on the purple spot he marked on the dirt
# path, lower right, left of the pipe: background pixel (396, 518) = world (-372, -3115). The same visitor as in Overdell Cemetery
# (cemetery-mist.py): same stats, same fight, same Calm Berry. The screen has a free slot (6) and 82 KB of heap free, so it is a new NPC
# present only in the mist; in any other weather nothing changes. It has range 0 (it never chases; the nearest arrival, exit 0, is 1167 away).
from dw import *
from dw.base.misty_trees_115 import trees
from ...state import daily_gifts

trees_kyukimon = trees.npc(Species.Kyukimon, at=(-372, -3115), hp=1500, mp=2400, offense=400, defense=200, speed=200, brain=250, bits=450,
                           range=0, autotalk=True, flees=True, still=True, when=weather.mist)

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


@trees_kyukimon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if pstat(TODAY) == 0 and random.chance(25):
            give(Item.CalmBerry)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                mark_given()
                narrator.say("Received a {item Item.CalmBerry}.")
