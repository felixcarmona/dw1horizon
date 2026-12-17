# Freezeland (screen 89): a Sorcermon is out in the blizzard.
from dw import *
from dw.base.freezeland_89 import freezeland
from ...state import daily_gifts, weather_crabmon_given, weather_thundermon_given, weather_ankylomon_given, weather_solarmon_given, weather_cold_given

blizzard_sorcermon = freezeland.npc(Species.Sorcermon, at=(-150, -150), hp=2600, mp=3600, offense=600, defense=300, speed=205, brain=180, bits=700,
                                    autotalk=True, flees=True, still=True, when=weather.blizzard)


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


@blizzard_sorcermon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if (pstat(TODAY) == 0 or not weather_cold_given) and random.chance(25):
            give(Item.PowerIce)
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
                weather_cold_given.set()
                narrator.say("Received a {item Item.PowerIce}.")
