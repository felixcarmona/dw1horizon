# File City's upper square, every variant (168 to 179): once Mummymon has joined the city and Centarumon lives in it, he
# strolls the lawn at night (19:00 to 6:59), by day he sleeps in the Clinic (city/mummymon-clinic.py). He stands where the
# square's NPCs do not: the same scene guards as theirs (story/base/city/presence/s179.dws: the Whamon and Kokatorimon
# scenes, triggers 87, 354 and 84), and the day he is the resident challenger he is away (arcs/challenges/mummymon.py).
from dw import *
from ..state import new_challenger, CH_MUMMYMON

square = screen(Screen.file_city_168, Screen.file_city_169, Screen.file_city_170, Screen.file_city_171, Screen.file_city_172,
                Screen.file_city_173, Screen.file_city_174, Screen.file_city_175, Screen.file_city_176, Screen.file_city_177,
                Screen.file_city_178, Screen.file_city_179)

mummymon = square.npc(Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300, brain=295, bits=300,
                      range=0, autotalk=False,
                      when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                      and new_challenger != CH_MUMMYMON
                      and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                      and not (not trigger(84) and recruited(Species.Kokatorimon)))


@mummymon.on_talk
def talk():
    roll = random.roll(3)
    if roll == 1:
        say(t("mummymon.sq.wraps"))
    elif roll == 2 and recruited(Species.Sukamon):
        say(t("mummymon.sq.sukamon"))
    elif roll == 3 and partner.injured:
        say(t("mummymon.sq.bandage"))
    else:
        say(t("mummymon.sq.nobody"))
