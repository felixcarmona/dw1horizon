# Gear Savanna (screen 73), the screen where Biyomon is chased: a Solarmon basks in the open field during a heat wave. The screen
# has no free NPC slot (the resident challenger Biyomon takes the last), so Solarmon takes the place of the second ShimaUnimon
# (the first one stays and is recruited as ever) while the heat lasts; in any other weather that ShimaUnimon is there as in the game.
# It stays away on the day the resident challenger Biyomon waits (arcs/challenges/biyomon.py). It stands in the middle of the grass, away from the four hiding spots, the patrols and both arrivals.
from dw import *
from dw.base.gear_savanna_73 import shimaunimon2
from ...state import daily_gifts, challenger, CH_BIYOMON

heat_solarmon = take_over(shimaunimon2, species=Species.Solarmon, at=(300, 1100), hp=1300, mp=2300, offense=400, defense=200, speed=140, brain=150, bits=400,
                          autotalk=True, flees=True, still=True, when=weather.heat and challenger != CH_BIYOMON)

# The visitor fights as any wild Digimon (the open battle, fight()); a win has a 15 % chance of a stat item, one a game day,
# shared by all the weather visitors and counted in daily_gifts with Mushroomon and Pumpkinmon (see state.py).
TODAY = 88            # scratch: 1 when a weather visitor has given today
LEFT = 89             # scratch: the countdown
SAVED = 87            # scratch: daily_gifts counted down; then today's givers (0-7)
ME = 4                # A weather visitor's mark in daily_gifts (1 Mushroomon, 2 Pumpkinmon, 4 a weather visitor)


def gift_was_today():
    pstat(TODAY).set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    pstat(SAVED).set(daily_gifts)
    while pstat(SAVED) >= 8:
        if pstat(LEFT) == 0:
            break
        pstat(LEFT).sub(1)
        pstat(SAVED).sub(8)
    if pstat(LEFT) == 0 and pstat(SAVED) < 8:
        if pstat(SAVED) == 4 or pstat(SAVED) == 5 or pstat(SAVED) == 6 or pstat(SAVED) == 7:
            pstat(TODAY).set(1)
    else:
        pstat(SAVED).set(0)       # another day: nobody has given yet


def mark_given():
    gift_was_today()
    daily_gifts.set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    while pstat(LEFT) >= 1:
        daily_gifts.add(8)
        pstat(LEFT).sub(1)
    if pstat(SAVED) == 1 or pstat(SAVED) == 3 or pstat(SAVED) == 5 or pstat(SAVED) == 7:
        daily_gifts.add(1)
    if pstat(SAVED) == 2 or pstat(SAVED) == 3 or pstat(SAVED) == 6 or pstat(SAVED) == 7:
        daily_gifts.add(2)
    if pstat(SAVED) == 4 or pstat(SAVED) == 5 or pstat(SAVED) == 6 or pstat(SAVED) == 7:
        daily_gifts.add(4)
    daily_gifts.add(ME)


@heat_solarmon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if pstat(TODAY) == 0 and random.chance(15):
            give(Item.SageFruit)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                mark_given()
                narrator.say("Received a {item Item.SageFruit}.")
