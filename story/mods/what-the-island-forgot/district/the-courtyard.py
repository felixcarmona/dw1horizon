# 358, the Courtyard: Clockmon, out of the Sewer, stands by the old well and keeps the Works' real time. Armadillomon, from the
# Ancient Speedy Region, looks for better things down the well (the Treasure Hunt 209 has no heap for its model).
from dw import *
from ..state import new_challenger, CH_ARMADILLOMON, CH_CLOCKMON

courtyard = new_screen(358, map="build/what-the-island-forgot-maps/screens/BARR02.MAP")
clockmon = courtyard.npc(Species.Clockmon, at=(-1700, 1000), range=0, when=recruited(Species.Clockmon))
armadillomon = courtyard.npc(Species.Armadillomon, at=(-1700, -2100), range=0, when=recruited(Species.Armadillomon))


# Resident challenges (content/tables/resident-challenges.json): the day it is out waiting at its old spot, it is not here.
@courtyard.on_enter
def challenger_out():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_ARMADILLOMON:
        armadillomon.leave()
    if new_challenger == CH_CLOCKMON:
        clockmon.leave()


# Clockmon's service: for 1000 bits the partner alone lives the hours to its next evolution check (digimon routine
# age_to_evolution_check): the island's clock does not move, so daily gifts and trades do not come round again; the hours
# come off its lifetime, it trains in none of them and the care timers stay as they are. Refused without charge when no
# check is ahead or the hours would use up its life.
@clockmon.on_talk
def talk():
    if clock.hour >= 11 and clock.hour <= 13:
        say("Tick. Tock. Twelve, and this time it is true.")
    else:
        say("Tick. Tock. It stopped being twelve, and I am so glad.", "A city needs a real clock.")
    say("For 1000 Bits I can wind your partner on to its next hour of change.",
        "Only your partner grows older. The island's clock stays where it is.")
    if not ask(yes="Wind it on", no="No thanks"):
        return
    if bits < 1000:
        say("Tock... That takes 1000 Bits.")
        return
    raw.call_digimon_routine(DigimonRoutine.age_to_evolution_check)
    if engine.arg == 1:
        take(bits=1000)
        say("Tick, tick, tick... Done. Its hour has come.", "What it becomes now depends on how you raised it.")
    elif engine.arg == 2:
        say("No. Those hours would use up the life it has left.")
    else:
        say("No hour of change lies ahead of your partner now.")


@armadillomon.on_talk
def talk():
    say("Treasure! I swear there's treasure somewhere under this city!", "This old well goes down a long way. I'm only checking.")
