# File City's upper square, every variant (168 to 179): once Mummymon has joined the city and Centarumon lives in it, he
# is on the lawn at night (20:00 to 23:59), by day he is in the Clinic (city/mummymon-clinic.py). He shares slot 0 with
# Yuramon, who the base places only by day (7:00 to 18:59, presence/s168..s179.dws: the rules r4 and r13 of the twelve), so
# the two never stand together; he keeps Yuramon's slot but stands at (600, -2700), open ground in all twelve variants (free at
# a 150 pad in each one's collision), mid-screen on the fixed camera: Yuramon's own place is under the HUD clock. He stands where the square's NPCs do: the same scene guards
# as theirs (story/base/city/presence/s179.dws: the Whamon and Kokatorimon scenes, triggers 87, 354 and 84), and the day he is
# the resident challenger he is away (arcs/challenges/mummymon.py). He is also away while the square's two scenes can run
# (script 162 section 57: trigger 87 not yet 205, trigger 354 not yet 88): their models and his do not fit the heap together. His talk is a guarded handler added to Yuramon's section.
from dw import *
from dw.base.file_city_168 import yuramon
from ..state import new_challenger, CH_MUMMYMON

square = screen(Screen.file_city_168, Screen.file_city_169, Screen.file_city_170, Screen.file_city_171, Screen.file_city_172,
                Screen.file_city_173, Screen.file_city_174, Screen.file_city_175, Screen.file_city_176, Screen.file_city_177,
                Screen.file_city_178, Screen.file_city_179)

mummymon = square.npc(Species.Mummymon, slot=0, shares=True, at=(600, -2700),
                      when=clock.hour >= 20 and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                      and new_challenger != CH_MUMMYMON
                      and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                      and not (not trigger(84) and recruited(Species.Kokatorimon))
                      and not (trigger(87) and not trigger(205)) and not (trigger(354) and not trigger(88)))


@yuramon.on_talk(when=recruited(Species.Mummymon) and recruited(Species.Centarumon) and new_challenger != CH_MUMMYMON)
def talk():
    if clock.hour >= 20 or clock.hour <= 6:
        roll = random.roll(3)
        if roll == 1:
            say(t("mummymon.sq.wraps"))
        elif roll == 2 and recruited(Species.Sukamon):
            say(t("mummymon.sq.sukamon"))
        elif roll == 3 and partner.injured:
            say(t("mummymon.sq.bandage"))
        else:
            say(t("mummymon.sq.nobody"))
    else:
        return yuramon.base_talk()
