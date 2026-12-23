# Trash Mountain (screen 164): a second Solarmon basks on the slab in the middle of the path during a heat wave (Panon's request),
# the same visitor as on Gear Savanna (savanna-heat.py): same stats, same fight, same Sage Fruit. It takes the place of the second
# Geremon (the first one stays and is recruited as ever) while the heat lasts; in any other weather that Geremon is there as in the game.
# It stays away on the day the resident challenger Sukamon waits here (arcs/challenges/sukamon.py): the screen's heap has no room for both models.
# It stands on the upper platform on the right of the path (the spot Panon marked), on open walkable ground far from both arrivals and the other Digimon's spots.
from dw import *
from dw.base.trash_mountain_164 import geremon2
from ...state import daily_gifts, challenger, CH_SUKAMON

trash_solarmon = take_over(geremon2, species=Species.Solarmon, at=(926, 1465), hp=1300, mp=2300, offense=400, defense=200, speed=140, brain=150, bits=400,
                           autotalk=True, flees=True, still=True, when=weather.heat and challenger != CH_SUKAMON)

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


@trash_solarmon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if pstat(TODAY) == 0 and random.chance(25):
            give(Item.SageFruit)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                mark_given()
                narrator.say("Received a {item Item.SageFruit}.")
