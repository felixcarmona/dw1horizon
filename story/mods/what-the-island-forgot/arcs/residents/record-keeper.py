# Record Keeper's clues, with a clue for each City resident the game's list does not know. The game's own list is section 8 of
# the library script 211 (Angemon's talk jumps to it); this is the same chain again as section 60 of the library 204: the 42 clues
# it has, interleaved with the 23 new residents' clues in the council order (the first 42 entries here, the rest in section 60 of the library 216), three a talk with its "And then..." rhythm: one oblique clue for each resident
# below: a place or a habit, never a name. Clues are named lines keyed by species (record.<species>), so a resident that leaves
# the roster (content/tables/city-residents.json) takes its clue out here and in the 11 text files; test_record_keeper checks
# both. They are sections of two libraries, not of Jijimon's house or of 211: each script holds 14 KB with the text in it and
# the chain is about 17 KB (211 has 8 KB of its own, 205 the house's talks).
# "All the Digimon have gathered" is the game's line for prosperity 100; Horizon reaches 143, so here it is said only
# when every visible resident is in the city. The intro (first talk) stays the game's own: Angemon's talk
# (record-keeper-talk.py) and the Sanctuary keeper (arcs/vault/melted-wall.py) jump to section 60 once it has been told.
# Myotismon is covered by the game's own clue for him (u47); the hidden residents (Devimon, Airdramon, VirusGreymon) have none.
from dw import *
from dw.names import *
from dw.text import text
from ...state import news_hawkmon

lib = script(204)                 # no screen of the Screen list (the game's own section there is 51)
speaker = entity(6)               # the library's own speaker: the NPC of slot 1 is entity 6 (its section 8 says everything from there)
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
def clues():
    hints_told.set(0)
    if (
        recruited(Species.Agumon) and recruited(Species.Betamon) and recruited(Species.Greymon) and
        recruited(Species.Tyrannomon) and recruited(Species.Meramon) and recruited(Species.Seadramon) and
        recruited(Species.Numemon) and recruited(Species.Mamemon) and recruited(Species.Monzaemon) and
        recruited(Species.Gabumon) and recruited(Species.Elecmon) and recruited(Species.Kabuterimon) and
        recruited(Species.Angemon) and recruited(Species.Birdramon) and recruited(Species.Garurumon) and
        recruited(Species.Frigimon) and recruited(Species.Whamon) and recruited(Species.Vegiemon) and
        recruited(Species.SkullGreymon) and recruited(Species.MetalMamemon) and recruited(Species.Vademon) and
        recruited(Species.Patamon) and recruited(Species.Kunemon) and recruited(Species.Unimon) and
        recruited(Species.Ogremon) and recruited(Species.Shellmon) and recruited(Species.Centarumon) and
        recruited(Species.Bakemon) and recruited(Species.Drimogemon) and recruited(Species.Sukamon) and
        recruited(Species.Andromon) and recruited(Species.Giromon) and recruited(Species.Etemon) and
        recruited(Species.Biyomon) and recruited(Species.Palmon) and recruited(Species.Monochromon) and
        recruited(Species.Leomon) and recruited(Species.Coelamon) and recruited(Species.Kokatorimon) and
        recruited(Species.Kuwagamon) and recruited(Species.Mojyamon) and recruited(Species.Nanimon) and
        recruited(Species.Megadramon) and recruited(Species.Piximon) and recruited(Species.Digitamamon) and
        recruited(Species.Penguinmon) and recruited(Species.Ninjamon) and recruited(Species.Myotismon) and
        recruited(Species.Hawkmon) and recruited(Species.Armadillomon) and
        recruited(Species.Digmon) and recruited(Species.Phantomon) and recruited(Species.Candlemon) and
        recruited(Species.Wizardmon) and recruited(Species.Starmon) and
        recruited(Species.Triceramon) and recruited(Species.Mushroomon) and recruited(Species.Zudomon) and
        recruited(Species.Floramon) and recruited(Species.Pumpkinmon) and recruited(Species.Kiwimon) and
        recruited(Species.Tapirmon) and recruited(Species.Clockmon) and recruited(Species.Datamon) and
        recruited(Species.Knightmon) and recruited(Species.Kotemon) and recruited(Species.Bearmon)):
        speaker.say(k8.u4)
        return
    speaker.say(k8.u5)
    if hints_told < 3 and not recruited(Species.Palmon):
        tell(k8.u8)
    if hints_told < 3 and not recruited(Species.Kunemon):
        tell(k8.u9)
    if hints_told < 3 and not recruited(Species.Tapirmon):
        tell(t("record.tapirmon"))
    if hints_told < 3 and not recruited(Species.Floramon):
        tell(t("record.floramon"))
    if hints_told < 3 and not recruited(Species.Starmon):
        tell(t("record.starmon"))
    if hints_told < 3 and not recruited(Species.Betamon):
        tell(k8.u12)
    if hints_told < 3 and not recruited(Species.Coelamon):
        tell(k8.u11)
    if hints_told < 3 and not recruited(Species.Bakemon):
        tell(k8.u13)
    if hints_told < 3 and not recruited(Species.Centarumon):
        tell(k8.u10)
    if hints_told < 3 and not recruited(Species.Tyrannomon):
        tell(k8.u15)
    if hints_told < 3 and not recruited(Species.Armadillomon):
        tell(t("record.armadillomon"))
    if hints_told < 3 and not recruited(Species.Triceramon):
        tell(t("record.triceramon"))
    if hints_told < 3 and not recruited(Species.Digmon):
        tell(t("record.digmon"))
    if hints_told < 3 and not recruited(Species.Drimogemon):
        tell(k8.u28)
    if hints_told < 3 and not recruited(Species.Meramon):
        tell(k8.u16)
    if hints_told < 3 and not recruited(Species.Candlemon):
        tell(t("record.candlemon"))
    if hints_told < 3 and not recruited(Species.Monochromon):
        tell(k8.u23)
    if hints_told < 3 and not canyon_cave_in.collapsed:
        tell(k8.u37)
    if hints_told < 3 and not canyon_bandits_beaten:
        tell(k8.u38)
    if hints_told < 3 and not new_ogre_fortress_cleared:
        tell(k8.u39)
    if hints_told < 3 and not recruited(Species.Kotemon) and ogre_fortress_cleared:
        tell(t("record.kotemon"))
    if hints_told < 3 and not recruited(Species.Birdramon):
        tell(k8.u19)
    if hints_told < 3 and not recruited(Species.Shellmon):
        tell(k8.u20)
    if hints_told < 3 and not recruited(Species.Hawkmon) and news_hawkmon:
        tell(t("record.hawkmon"))
    if hints_told < 3 and not recruited(Species.Penguinmon):
        tell(k8.u27)
    if hints_told < 3 and not recruited(Species.Mojyamon):
        tell(k8.u32)
    if hints_told < 3 and not recruited(Species.Frigimon):
        tell(k8.u17)
    if hints_told < 3 and not recruited(Species.Whamon):
        tell(k8.u31)
    if hints_told < 3 and not recruited(Species.Garurumon):
        tell(k8.u18)
    if hints_told < 3 and not recruited(Species.Zudomon):
        tell(t("record.zudomon"))
    if hints_told < 3 and not recruited(Species.Unimon):
        tell(k8.u24)
    if hints_told < 3 and not recruited(Species.Mushroomon):
        tell(t("record.mushroomon"))
    if hints_told < 3 and (not recruited(Species.Patamon) or not recruited(Species.Biyomon)):
        tell(k8.u25)
    if hints_told < 3 and not recruited(Species.Elecmon):
        tell(k8.u21)
    if hints_told < 3 and not leomon_stone_taken:
        tell(k8.u40)
    if hints_told < 3 and not recruited(Species.Bearmon):
        tell(t("record.bearmon"))
    if hints_told < 3 and not recruited(Species.Gabumon):
        tell(k8.u29)
    if hints_told < 3 and not recruited(Species.Kokatorimon):
        tell(k8.u22)
    if hints_told < 3 and not recruited(Species.Seadramon):
        tell(k8.u35)
    if hints_told < 3 and (not recruited(Species.Kabuterimon) or not recruited(Species.Kuwagamon)):
        tell(t("record.kabuterimon"))
    if hints_told < 3 and not recruited(Species.Vegiemon):
        tell(k8.u14)
    if hints_told < 3 and not recruited(Species.Ninjamon):
        tell(k8.u30)
    if hints_told < 3:
        jump_to_script(216, 60)    # the clues for the new residents, in their own library
    else:
        hints_told.set(0)
        hint_index.set(0)
