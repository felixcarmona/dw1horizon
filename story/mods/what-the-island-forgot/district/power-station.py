# 360, the Power Station: the battery that lights the Works. Datamon, from Factorial Town, buys and sells what the island
# throws away (the game's buy/sell menu).
# Once recruited, Andromon stands by the battery at night (19:00-07:00; its `when=` below; by day it is at Factorial Town 157,
# arcs/factory/andromon-power.py): the once-only greeting, the card duel offer and the remodel are here.
from dw import *
from ..state import challenger, new_challenger, CH_ANDROMON, CH_DATAMON

power_station = new_screen(360, map="build/what-the-island-forgot-maps/screens/BARR04.MAP")
datamon = power_station.npc(Species.Datamon, at=(400, -500), range=0, when=recruited(Species.Datamon))
# section 7: the remodel library (city/andromon-remodel.py) speaks as entity 7, Andromon's number on the top map too
andromon = power_station.npc(Species.Andromon160, at=(-300, -450), range=0, section=7,
                             when=(clock.hour >= 19 or clock.hour < 7) and recruited(Species.Andromon)
                             and challenger != CH_ANDROMON)     # that day: out at Factorial Town 161 (arcs/challenges/andromon.py)


@datamon.on_talk
def talk():
    say("Everything lost ends up in a file. Sell me what you have two of, buy what somebody else had two of.")
    shop(Item.PortPotty, Item.EnemyRepel, Item.EnemyBell, Item.RestPillow, Item.Bandage)

@andromon.on_talk
def remodel():
    # in the dispenser's library (city/andromon-remodel.py)
    engine.arg.set(13)      # the library's argument
    jump_to_script(219, 54)


# Resident challenges (content/tables/resident-challenges.json): the day one of them is out waiting at its old
# spot, it is not here.
@power_station.on_enter
def challenger_out_datamon():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_DATAMON:
        datamon.leave()
    if pstat(139) == 4:                # "Not now" to Andromon's card duel: it offers again on the next visit
        pstat(139).set(0)
