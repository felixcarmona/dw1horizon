# Gear Savanna (screen 73), the screen where Biyomon is chased: a Solarmon basks in the open field during a heat wave. The screen
# has no free NPC slot (the resident challenger Biyomon takes the last), so Solarmon takes the place of the second ShimaUnimon
# (the first one stays and is recruited as ever) while the heat lasts; in any other weather that ShimaUnimon is there as in the game.
# It stays away on the day the resident challenger Biyomon waits (arcs/challenges/biyomon.py). It stands in the middle of the grass, away from the four hiding spots, the patrols and both arrivals.
from dw import *
from dw.base.gear_savanna_73 import shimaunimon2
from ...state import daily_gifts, weather_crabmon_given, weather_thundermon_given, weather_ankylomon_given, weather_solarmon_given, weather_cold_given, challenger, CH_BIYOMON

heat_solarmon = take_over(shimaunimon2, species=Species.Solarmon, at=(300, 1100), hp=1300, mp=2300, offense=400, defense=200, speed=140, brain=150, bits=400,
                          autotalk=True, flees=True, still=True, when=weather.heat and challenger != CH_BIYOMON)

# The visitor fights as any wild Digimon (the open battle, fight()); a win has a 25 % chance of a stat item, one a game day
# for each visitor (its own flag, valid while daily_gifts carries today's weather mark: see state.py; Sorcermon and
# Kyukimon share one flag).
TODAY = 88            # scratch: 1 when the weather flags belong to today (the mark is set)
LEFT = 89             # scratch: the countdown
SAVED = 87            # scratch: daily_gifts counted down; then today's givers (0-7)
ME = 4                # The weather mark in daily_gifts (1 Mushroomon, 2 Pumpkinmon, 4 the weather flags are today's)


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
    daily_gifts.add(ME)


@heat_solarmon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if (pstat(TODAY) == 0 or not weather_solarmon_given) and random.chance(25):
            give(Item.SageFruit)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                if pstat(TODAY) == 0:
                    weather_crabmon_given.clear()
                    weather_thundermon_given.clear()
                    weather_ankylomon_given.clear()
                    weather_solarmon_given.clear()
                    weather_cold_given.clear()
                mark_given()
                weather_solarmon_given.set()
                narrator.say("Received a {item Item.SageFruit}.")
