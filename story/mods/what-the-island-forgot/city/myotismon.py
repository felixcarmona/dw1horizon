# Myotismon on File City's top map (script 162), from 00:00 to 05:00: it stands in slot 2 of the twelve screens, where
# Andromon used to (who it is and where: content/maps/TWNA02-13; when: L231 in story/base/maphead/hooks.py). Its talk
# and card duel are in the dispenser's library (script 219 section 55): script 162 has no room for them.
from dw import *
from dw.text import text
from dw.base.file_city_168 import myotismon
from ..state import root2, CARD_RIVAL_MYOTISMON

lib = script(219)
him = entity(7)              # slot 2's number on screens 168-179

@myotismon.on_talk(when=root2)     # it stands there only after root2 (L231)
def talk():
    engine.arg.set(14)      # the library's argument
    jump_to_script(219, 55)


@lib.section(55, when=engine.arg == 14)
def myotismon_talks():
    engine.arg.set(0)
    him.say("Good evening. The day belongs to the fighters; the night, to me.")
    him.say("I closed my collection. Now I study the living instead. Far more interesting, I find.")
    # card rival 5 (deck 21, docs/mods/card-duels.md), until it is beaten: its duel, in the same library (section 52,
    # keyed on pstat 138 card_duel_rival)
    if pstat(162) != 0 and not trigger(CARD_RIVAL_MYOTISMON):
        tamer.say(t("card_duel.offer"))
        if ask(yes=text.s219.sec51.m2.o0, no=text.s219.sec51.m0.o1):
            pstat(138).set(21)
            jump_to_script(219, 52)
