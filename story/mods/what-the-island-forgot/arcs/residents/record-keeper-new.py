# The clues for the City residents the game's Record Keeper does not know: section 60 of the library 216, where the chain of
# record-keeper.py (section 60 of the library 204) goes on while it has told fewer than three, with the council order. One oblique clue for each
# resident, a place or a habit, never a name; the same rhythm ("And then...", "And also...", three and done). Two libraries
# because the chain with the game's 42 clues and these 23 is about 17 KB and a script holds 14 KB with the text in it.
from dw import *
from dw.names import *
from dw.text import text
from ...state import news_hawkmon

lib = script(216)                 # no screen of the Screen list
speaker = entity(6)               # the library's own speaker: the NPC of slot 1 is entity 6, as in record-keeper.py
k8 = text.s211.sec8


def tell(line):         # the library's rhythm: "And then..." before the second clue, "And also..." before the third, three and done
    hints_told.add(1)   # the connector comes before a clue, never after the last one told: no look-ahead across the two libraries
    if hints_told == 2:
        speaker.say(k8.u6)
    elif hints_told == 3:
        speaker.say(k8.u7)
    speaker.say(line)
    # the third clue ends the talk: every later clue waits behind `hints_told < 3` (a def's `return` would end the handler)


@lib.section(60, when=record_keeper_intro_seen)
def new_clues():
    if hints_told < 3 and not recruited(Species.Greymon):
        tell(k8.u26)
    if hints_told < 3 and not recruited(Species.Vademon):
        tell(k8.u44)
    if hints_told < 3 and not recruited(Species.Etemon):
        tell(k8.u42)
    if hints_told < 3 and not recruited(Species.Wizardmon):
        tell(t("record.wizardmon"))
    if hints_told < 3 and key_chains == 0:
        tell(k8.u45)
    if hints_told < 3 and key_chains == 1:
        tell(k8.u46)
    if hints_told < 3 and not myotismon_joined_city:
        tell(k8.u47)
    if hints_told < 3 and not recruited(Species.Phantomon):
        tell(t("record.phantomon"))
    if hints_told < 3 and not recruited(Species.Kiwimon) and myotismon_freed:
        tell(t("record.kiwimon"))
    if hints_told < 3 and not recruited(Species.Giromon):
        tell(k8.u36)
    if hints_told < 3 and not recruited(Species.Clockmon):
        tell(t("record.clockmon"))
    if hints_told < 3 and not recruited(Species.Numemon):
        tell(k8.u34)
    if hints_told < 3 and not recruited(Species.Andromon) and factorial_town_reopened:
        tell(t("record.andromon"))
    if hints_told < 3 and not recruited(Species.Datamon):
        tell(t("record.datamon"))
    if hints_told < 3 and not recruited(Species.Monzaemon):
        tell(t("record.monzaemon"))
    if hints_told < 3 and not recruited(Species.Pumpkinmon):
        tell(t("record.pumpkinmon"))
    if hints_told < 3 and not recruited(Species.Mamemon):
        tell(k8.u33)
    if hints_told < 3 and not recruited(Species.MetalMamemon):
        tell(k8.u43)
    if hints_told < 3 and not recruited(Species.Piximon):
        tell(k8.u41)
    if hints_told < 3 and not recruited(Species.Knightmon):
        tell(t("record.knightmon"))
    if hints_told < 3 and not recruited(Species.Digitamamon) and engine.game_beaten:
        tell(k8.u49)
    if hints_told < 3 and not recruited(Species.Nanimon) and key_chains == 4:
        tell(t("record.nanimon"))
    if hints_told < 3 and not engine.game_beaten:
        tell(k8.u48)
    hints_told.set(0)
    hint_index.set(0)
