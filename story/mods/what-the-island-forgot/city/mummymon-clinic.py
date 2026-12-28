# The Clinic (213): once Mummymon has joined the city and Centarumon lives here too, he stands on the floor in front of the waiting
# bench (clear of the clock and the status bars) at every hour but 20:00 to 23:59, when he is on File City's upper square (city/mummymon-square.py). The day he is the resident
# challenger (arcs/challenges/mummymon.py) he is not here.
from dw import *
from ..state import new_challenger, CH_MUMMYMON

clinic = screen(Screen.centar_clinic)

mummymon = clinic.npc(Species.Mummymon, at=(600, 1000), hp=2990, mp=3020, offense=395, defense=350, speed=300, brain=295, bits=300,
                      range=0, still=True, autotalk=False,
                      when=recruited(Species.Mummymon) and recruited(Species.Centarumon) and clock.hour <= 19
                      and not (new_challenger == CH_MUMMYMON))


@mummymon.on_talk
def talk():
    say(t("mummymon.zzz"))
    narrator.say(t("mummymon.asleep"))
