# Freezeland (screen 135, FRZL16): a second Sorcermon is out in the blizzard (Panon's request), on the big ice floe on the right, the spot Council marked.
# The same visitor as on screen 89 (freezeland-blizzard.py): same stats, same fight, same Power Ice.
from dw import *
from dw.base.freezeland_135 import freezeland
from ...state import daily_gifts

blizzard_sorcermon_135 = freezeland.npc(Species.Sorcermon, at=(-1123, 2564), hp=2600, mp=3600, offense=600, defense=300, speed=205, brain=180, bits=700,
                                    autotalk=True, flees=True, still=True, when=weather.blizzard)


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


@blizzard_sorcermon_135.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if pstat(TODAY) == 0 and random.chance(25):
            give(Item.PowerIce)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                mark_given()
                narrator.say("Received a {item Item.PowerIce}.")
