# Myotismon's words and card duel on File City's top map (city/myotismon.py jumps here): a section of the dispenser's
# library (script 219). It has a file of its own: a file that also answers an NPC of script 162 puts its sections there.
from dw import *
from dw.text import text
from ..state import CARD_RIVAL_MYOTISMON

lib = script(219)
him = entity(7)              # slot 2's number on screens 168-179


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
