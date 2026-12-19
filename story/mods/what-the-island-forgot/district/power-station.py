# 360, the Power Station: the battery that lights the Works. Wizardmon, from
# the Grey Lord's Mansion, reads Datamon's files by its light: Datamon's and Wizardmon's models do not fit one screen.
from dw import *
from ..state import new_challenger, CH_WIZARDMON

power_station = new_screen(360, map="build/what-the-island-forgot-maps/screens/BARR04.MAP")
wizardmon = power_station.npc(Species.Wizardmon, at=(400, -500), range=0, when=recruited(Species.Wizardmon))


@wizardmon.on_talk
def talk():
    say("Datamon files what is lost, and I read the files aloud.", "In the Mansion the pages went blank. Here the words stay.")


# Resident challenges (content/tables/resident-challenges.json): the day one of them is out waiting at its old
# spot, it is not here.
@power_station.on_enter
def challenger_out_wizardmon():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_WIZARDMON:
        wizardmon.leave()
