# File City library (script 210, step trigger 0): the Mt. Infinity entrance opens at prosperity 50 with Greymon recruited.
# In the original game that 50 is reached by its own residents; the new ones add to the city's prosperity, so here it
# would come far too early. This counts only the original game's fifty residents (the points the original rule gives
# them) from their recruit flags, so it needs no saved state and reads every old save the same. Below 50 of those
# the library answers as if the city had not grown enough; at 50 or more the game's own scene runs. The entrance also waits
# for Myotismon, Angemon, Monzaemon and Andromon (a Council proposal), and for Birdramon and Whamon, who cover the
# canyon and the coast: the island's main story comes before the end. Each of the six always joins on its own route.
# While the menu shows 50 or more and the entrance has not been found, a gate that stays shut is not silent any more:
# Jijimon says one vague line first (the partner is too weak, an old resident is missing, or the old residents are not
# enough), then his ordinary talk goes on unchanged. The partner case is decided here too, with the base script's own
# test, because the base turns a baby or rookie away after this hook has passed.
from dw import *
from dw.names import *

lib = script(210)                 # no screen of the Screen list
jijimon = entity(5)               # Jijimon, slot 0 of both houses, still talking

@lib.on_step(0, when=not mt_infinity_entrance_found and not airdramon_ambush_fought and not engine.game_beaten and engine.prosperity >= 50)
def original_residents_only():
    pstat(89).set(0)    # a scratch pstat (never saved): the points of the original residents
    if recruited(Species.Agumon):
        pstat(89).add(1)
    if recruited(Species.Betamon):
        pstat(89).add(1)
    if recruited(Species.Greymon):
        pstat(89).add(2)
    if recruited(Species.Devimon):
        pstat(89).add(2)
    if recruited(Species.Airdramon):
        pstat(89).add(2)
    if recruited(Species.Tyrannomon):
        pstat(89).add(2)
    if recruited(Species.Meramon):
        pstat(89).add(2)
    if recruited(Species.Seadramon):
        pstat(89).add(2)
    if recruited(Species.Numemon):
        pstat(89).add(1)
    if recruited(Species.VirusGreymon):
        pstat(89).add(3)
    if recruited(Species.Mamemon):
        pstat(89).add(3)
    if recruited(Species.Monzaemon):
        pstat(89).add(3)
    if recruited(Species.Gabumon):
        pstat(89).add(1)
    if recruited(Species.Elecmon):
        pstat(89).add(1)
    if recruited(Species.Kabuterimon):
        pstat(89).add(2)
    if recruited(Species.Angemon):
        pstat(89).add(2)
    if recruited(Species.Birdramon):
        pstat(89).add(2)
    if recruited(Species.Garurumon):
        pstat(89).add(2)
    if recruited(Species.Frigimon):
        pstat(89).add(2)
    if recruited(Species.Whamon):
        pstat(89).add(3)
    if recruited(Species.Vegiemon):
        pstat(89).add(2)
    if recruited(Species.SkullGreymon):
        pstat(89).add(3)
    if recruited(Species.MetalMamemon):
        pstat(89).add(3)
    if recruited(Species.Vademon):
        pstat(89).add(3)
    if recruited(Species.Patamon):
        pstat(89).add(1)
    if recruited(Species.Kunemon):
        pstat(89).add(1)
    if recruited(Species.Unimon):
        pstat(89).add(2)
    if recruited(Species.Ogremon):
        pstat(89).add(2)
    if recruited(Species.Shellmon):
        pstat(89).add(2)
    if recruited(Species.Centarumon):
        pstat(89).add(2)
    if recruited(Species.Bakemon):
        pstat(89).add(2)
    if recruited(Species.Drimogemon):
        pstat(89).add(2)
    if recruited(Species.Sukamon):
        pstat(89).add(1)
    if recruited(Species.Andromon):
        pstat(89).add(3)
    if recruited(Species.Giromon):
        pstat(89).add(3)
    if recruited(Species.Etemon):
        pstat(89).add(3)
    if recruited(Species.Biyomon):
        pstat(89).add(1)
    if recruited(Species.Palmon):
        pstat(89).add(1)
    if recruited(Species.Monochromon):
        pstat(89).add(2)
    if recruited(Species.Leomon):
        pstat(89).add(2)
    if recruited(Species.Coelamon):
        pstat(89).add(2)
    if recruited(Species.Kokatorimon):
        pstat(89).add(2)
    if recruited(Species.Kuwagamon):
        pstat(89).add(2)
    if recruited(Species.Mojyamon):
        pstat(89).add(2)
    if recruited(Species.Nanimon):
        pstat(89).add(1)
    if recruited(Species.Megadramon):
        pstat(89).add(3)
    if recruited(Species.Piximon):
        pstat(89).add(3)
    if recruited(Species.Digitamamon):
        pstat(89).add(3)
    if recruited(Species.Penguinmon):
        pstat(89).add(1)
    if recruited(Species.Ninjamon):
        pstat(89).add(2)
    if not recruited(Species.Greymon) or not recruited(Species.Myotismon) or not recruited(Species.Angemon) or not recruited(Species.Monzaemon) or not recruited(Species.Andromon) or not recruited(Species.Birdramon) or not recruited(Species.Whamon):
        jijimon.say(t("gate.hint.old"))
        jump_to_script(221, 5)
    if pstat(89) < 50:
        jijimon.say(t("gate.hint.points"))
        jump_to_script(221, 5)
    # Everything is met: the base script opens the entrance, unless it turns the partner away (the same test as its own).
    if partner.species in (Species.Botamon, Species.Koromon, Species.Agumon, Species.Betamon) or partner_type in (15, 16, 17, 18) or partner_type in (29, 30, 31, 32) or partner_type in (43, 44, 45, 46):
        jijimon.say(t("gate.hint.partner"))
