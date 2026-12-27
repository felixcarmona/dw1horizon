# File City's upper square, every variant (168 to 179): once Mummymon has joined the city and Centarumon lives in it, he
# strolls the lawn at night (19:00 to 6:59), by day he sleeps in the Clinic (city/mummymon-clinic.py). He stands where the
# square's NPCs do not: the same scene guards as theirs (story/base/city/presence/s179.dws: the Whamon and Kokatorimon
# scenes, triggers 87, 354 and 84), and the day he is the resident challenger he is away (arcs/challenges/mummymon.py).
from dw import *
from ..state import new_challenger, CH_MUMMYMON
# The square has no free slot on the original engine: in each variant he takes over slot 6, the lawn's idle Tanemon, Palmon or
# Vegiemon (its base rule is unconditional, so nothing else depends on it).
from dw.base.file_city_168 import slot6 as slot6_168
from dw.base.file_city_169 import slot6 as slot6_169
from dw.base.file_city_170 import slot6 as slot6_170
from dw.base.file_city_171 import slot6 as slot6_171
from dw.base.file_city_172 import slot6 as slot6_172
from dw.base.file_city_173 import slot6 as slot6_173
from dw.base.file_city_174 import slot6 as slot6_174
from dw.base.file_city_175 import slot6 as slot6_175
from dw.base.file_city_176 import slot6 as slot6_176
from dw.base.file_city_177 import slot6 as slot6_177
from dw.base.file_city_178 import slot6 as slot6_178
from dw.base.file_city_179 import slot6 as slot6_179


def square_talk():
    roll = random.roll(3)
    if roll == 1:
        say(t("mummymon.sq.wraps"))
    elif roll == 2 and recruited(Species.Sukamon):
        say(t("mummymon.sq.sukamon"))
    elif roll == 3 and partner.injured:
        say(t("mummymon.sq.bandage"))
    else:
        say(t("mummymon.sq.nobody"))


m168 = take_over(slot6_168, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m168.on_talk
def talk_168():
    square_talk()

m169 = take_over(slot6_169, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m169.on_talk
def talk_169():
    square_talk()

m170 = take_over(slot6_170, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m170.on_talk
def talk_170():
    square_talk()

m171 = take_over(slot6_171, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m171.on_talk
def talk_171():
    square_talk()

m172 = take_over(slot6_172, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m172.on_talk
def talk_172():
    square_talk()

m173 = take_over(slot6_173, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m173.on_talk
def talk_173():
    square_talk()

m174 = take_over(slot6_174, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m174.on_talk
def talk_174():
    square_talk()

m175 = take_over(slot6_175, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m175.on_talk
def talk_175():
    square_talk()

m176 = take_over(slot6_176, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m176.on_talk
def talk_176():
    square_talk()

m177 = take_over(slot6_177, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m177.on_talk
def talk_177():
    square_talk()

m178 = take_over(slot6_178, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m178.on_talk
def talk_178():
    square_talk()

m179 = take_over(slot6_179, species=Species.Mummymon, at=(130, -2390), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                 brain=295, bits=300,
                 when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Mummymon) and recruited(Species.Centarumon)
                 and new_challenger != CH_MUMMYMON
                 and not (trigger(87) and not recruited(Species.Greymon)) and not (trigger(354) and not trigger(355))
                 and not (not trigger(84) and recruited(Species.Kokatorimon)))


@m179.on_talk
def talk_179():
    square_talk()
