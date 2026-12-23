# Overdell Cemetery (screen 35): a Kyukimon drifts among the graves while it is misty. The screen has no free slot, so it
# takes the third Soulmon's: in the mist the Kyukimon stands there, in any other weather nobody does. The other two Soulmon
# keep their own coming and going, and recruit as in the original game. It stays away while the departed partner's spirit
# (trigger 635, at night) or the resident challenger Bakemon waits here (arcs/challenges/bakemon.py): that meeting is one
# against one, and the screen's heap has no room for both models.
from dw import *
from dw.base.overdell_cemetery import soulmon6
from ...state import challenger, CH_BAKEMON, daily_gifts

mist_kyukimon = take_over(soulmon6, species=Species.Kyukimon, at=(2300, 1900), hp=1500, mp=2400, offense=400, defense=200, speed=200,
                          brain=250, bits=450, autotalk=True, flees=True, still=True,
                          when=weather.mist and not trigger(635) and challenger != CH_BAKEMON)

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


@mist_kyukimon.on_talk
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
