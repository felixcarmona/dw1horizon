# File City, Tortomon's talk once he lives on the upper square (presence and arrival: city/tortomon-square.py): a guarded handler added
# to the base NPC of each slot he shares, sukamon (slot 1, 8:00-15:59) and myotismon (slot 2, from 16:00). The build tries the
# handlers of a later file first, so this file sits after city/file-city-services.py and city/myotismon.py in the list: his talk
# answers before Sukamon's sweep and Myotismon's words, and the hours they stand there (Sukamon 16:00-19:59, Myotismon 00:00-04:59) go on into the base.
from dw import *
from dw.base.file_city_168 import sukamon, myotismon
from ..state import TORTOMON_SPOKE


def city_talk():
    if not trigger(TORTOMON_SPOKE):
        trigger(TORTOMON_SPOKE).set()
        say(t("tortomon.sq.first"))
    else:
        roll = random.roll(3)
        if roll == 1:
            say(t("tortomon.sq.pond"))
        elif roll == 2:
            say(t("tortomon.sq.walk"))
        else:
            say(t("tortomon.sq.still"))


@sukamon.on_talk(when=recruited(Species.Tortomon))
def talk_by_day():
    if clock.hour >= 8 and clock.hour < 16:
        city_talk()
    else:
        return sukamon.base_talk()


@myotismon.on_talk(when=recruited(Species.Tortomon))
def talk_by_night():
    if clock.hour < 16:
        return myotismon.base_talk()
    city_talk()
