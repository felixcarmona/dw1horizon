# The Clinic (213): once Mummymon has joined the city and Centarumon lives here too, he sleeps on the waiting bench by day
# (07:00 to 18:59); at night he is on File City's upper square (city/mummymon-square.py). The day he is the resident
# challenger (arcs/challenges/mummymon.py) he is not here.
from dw import *
from ..state import new_challenger, CH_MUMMYMON

clinic = screen(Screen.centar_clinic)

mummymon = clinic.npc(Species.Mummymon, at=(0, 900), hp=2990, mp=3020, offense=395, defense=350, speed=300, brain=295, bits=300,
                      range=0, still=True, autotalk=False,
                      when=recruited(Species.Mummymon) and recruited(Species.Centarumon) and clock.hour >= 7 and clock.hour <= 18
                      and not (new_challenger == CH_MUMMYMON))


@clinic.on_enter(when=recruited(Species.Mummymon) and recruited(Species.Centarumon) and not (new_challenger == CH_MUMMYMON))
def mummymon_sleeps():
    if clock.hour >= 7 and clock.hour <= 18:
        mummymon.play(9)        # the sleep clip (slot 9)


@mummymon.on_talk
def talk():
    say(t("mummymon.zzz"))
    narrator.say(t("mummymon.asleep"))
