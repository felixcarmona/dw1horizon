# Andromon's remodel of the partner, in the Power Station at night (district/power-station.py): the list the Guardromon of
# Factorial Town kept until it was taken away (the Council, 2026-12), now Andromon's: a change of form, one per life. It
# lives in the dispenser's library (script 219); a library costs no memory while the screen runs.
#
# The remodelling list (Discord, 2026-12). A remodel is a change of form and nothing more: digimon routine `remodel` gives no
# stats, no lifetime and no tamer level, and each partner gets one for its whole life (the engine keeps that with the egg:
# it answers 2 in engine.arg once it is spent, and 0 when the options or the model do not allow the result). Three prices,
# by how far the form goes; the odds are out of 100 and a failed try keeps the fee. The result goes in w61 (any id).
#
#   3000   Nanimon -> BomberNanimon 40, Thundermon 10       Numemon, Geremon, Sukamon -> Raremon 40, Garbagemon 10
#          Mamemon -> MetalMamemon 40, Giromon 10           ExVeemon, Garurumon, Gururumon -> Lighdramon 50    Dolphmon -> Submarimon 50
#          MasterTyrannomon -> MetalTyrannomon 50           MagnaAngemon -> Andromon 50  Datamon -> Bulbmon 50
#   5000   Ninjamon -> Starmon 30, Tekkamon 10              MegaSeadramon, WaruSeadramon -> Gigadramon 30, MetalSeadramon 10
#   10000  Tyrannomon -> MetalTyrannomon 30   Greymon -> MetalGreymon 30   Veedramon -> VirusGreymon 30
#          Growlmon -> WarGrowlmon 30   Leomon -> GrapLeomon 30   Centarumon -> Assaultmon 30   Angemon, Devimon -> Andromon 30
#          Andromon -> HiAndromon 30    Etemon -> MetalEtemon 30  Airdramon -> Megadramon 20, Gigadramon 10
#
# test_guardromon_remodel.py holds the same table and plays every row. The words are the base game's, but for the fees and the
# refusals, which say "upgrade".
from dw import *
from dw.text import text
from ..state import CARD_RIVAL_ANDROMON, ANDROMON_GREETED

lib = script(219)
andromon = entity(7)        # Andromon's number on screen 360 (district/power-station.py: section=7)
t5 = text.s156.sec5


def usual_form():
    if partner.species == Species.Nanimon:
        raw.set_wreg(w61, 232)   # BomberNanimon
    elif partner.species in (Species.Numemon, Species.Geremon, Species.Sukamon):
        raw.set_wreg(w61, 264)   # Raremon
    elif partner.species == Species.Mamemon:
        raw.set_wreg(w61, 27)    # MetalMamemon
    elif partner.species in (Species.ExVeemon, Species.Garurumon, Species.Gururumon):
        raw.set_wreg(w61, 201)   # Lighdramon
    elif partner.species == Species.Dolphmon:
        raw.set_wreg(w61, 202)   # Submarimon
    elif partner.species in (Species.MasterTyrannomon, Species.Tyrannomon):
        raw.set_wreg(w61, 260)   # MetalTyrannomon
    elif partner.species in (Species.MagnaAngemon, Species.Angemon, Species.Devimon):
        raw.set_wreg(w61, 40)    # Andromon
    elif partner.species == Species.Datamon:
        raw.set_wreg(w61, 313)   # Bulbmon
    elif partner.species == Species.Ninjamon:
        raw.set_wreg(w61, 243)   # Starmon
    elif partner.species in (Species.MegaSeadramon, Species.WaruSeadramon):
        raw.set_wreg(w61, 64)    # Gigadramon
    elif partner.species == Species.Greymon:
        raw.set_wreg(w61, 224)   # MetalGreymon
    elif partner.species == Species.Veedramon:
        raw.set_wreg(w61, 12)    # VirusGreymon
    elif partner.species == Species.Growlmon:
        raw.set_wreg(w61, 326)   # WarGrowlmon
    elif partner.species == Species.Leomon:
        raw.set_wreg(w61, 306)   # GrapLeomon
    elif partner.species == Species.Centarumon:
        raw.set_wreg(w61, 310)   # Assaultmon
    elif partner.species == Species.Andromon:
        raw.set_wreg(w61, 302)   # HiAndromon
    elif partner.species == Species.Etemon:
        raw.set_wreg(w61, 65)    # MetalEtemon
    elif partner.species == Species.Airdramon:
        raw.set_wreg(w61, 54)    # Megadramon
    else:
        engine.arg.set(3)       # no remodel for this one


def special_form():
    if partner.species == Species.Nanimon:
        raw.set_wreg(w61, 252)   # Thundermon
    elif partner.species in (Species.Numemon, Species.Geremon, Species.Sukamon):
        raw.set_wreg(w61, 269)   # Garbagemon
    elif partner.species == Species.Mamemon:
        raw.set_wreg(w61, 41)    # Giromon
    elif partner.species == Species.Ninjamon:
        raw.set_wreg(w61, 90)    # Tekkamon
    elif partner.species in (Species.MegaSeadramon, Species.WaruSeadramon):
        raw.set_wreg(w61, 211)   # MetalSeadramon
    else:
        raw.set_wreg(w61, 64)    # Gigadramon


def change_form():
    hide_hud()
    engine.arg.set(1)
    raw.call_digimon_routine(DigimonRoutine.remodel)
    wait(28500)
    tamer.say("Whoa, it changed form!")


@lib.section(54, when=pstat(254) == 13)    # the library's argument (engine.arg), set by Andromon's talk (13)
def remodel_partner():
    engine.arg.set(0)
    usual_form()
    if not trigger(ANDROMON_GREETED):       # the first talk only, whoever the partner is (a story bit): the greeting first
        andromon.say(text.s162.sec7.u0)
        trigger(ANDROMON_GREETED).set()
    # card rival 6 (deck 22) offers before his own talk, until it is beaten (section 53, city/card-duel-offer.py: script 162 has
    # no room for its words); "Not now" (pstat 139 = 4) comes back to this section and the talk goes on
    if pstat(162) != 0 and not trigger(CARD_RIVAL_ANDROMON) and pstat(139) != 4:
        pstat(138).set(22)
        jump_to_script(219, 53)
        return
    if engine.arg == 3:     # no remodel for this partner
        andromon.say(t("remodel.incompatible"))
        return
    raw.call_digimon_routine(DigimonRoutine.remodel)        # only asks
    if engine.arg == 2:
        andromon.say(t("remodel.once"))
        return
    if engine.arg == 0:
        andromon.say(t("remodel.incompatible"))
        return
    if partner.species in (Species.Nanimon, Species.Numemon, Species.Geremon, Species.Sukamon, Species.Mamemon, Species.ExVeemon, Species.Garurumon, Species.Gururumon,
                           Species.Dolphmon, Species.MasterTyrannomon, Species.MagnaAngemon, Species.Datamon):
        andromon.say(t("remodel.fee3000"))
        if not ask(yes=t5.m0.o0, no=t5.m0.o1):
            return
        if bits < 3000:
            andromon.say(t5.u2)
            return
        take(bits=3000)
    elif partner.species in (Species.Ninjamon, Species.MegaSeadramon, Species.WaruSeadramon):
        andromon.say(t("remodel.fee5000"))
        if not ask(yes=t5.m0.o0, no=t5.m0.o1):
            return
        if bits < 5000:
            andromon.say(t5.u2)
            return
        take(bits=5000)
    else:
        andromon.say(t("remodel.fee10000"))
        if not ask(yes=t5.m0.o0, no=t5.m0.o1):
            return
        if bits < 10000:
            andromon.say(t5.u2)
            return
        take(bits=10000)
    andromon.say(t5.u3)
    roll = random.roll(99)
    if roll <= 9:
        if partner.species in (Species.Nanimon, Species.Numemon, Species.Geremon, Species.Sukamon, Species.Mamemon, Species.Ninjamon,
                               Species.MegaSeadramon, Species.WaruSeadramon, Species.Airdramon):
            special_form()
            engine.arg.set(0)
            raw.call_digimon_routine(DigimonRoutine.remodel)
            if engine.arg == 1:
                andromon.say(t5.u4)
                change_form()
                return
            usual_form()        # the special form does not fit: the usual one
    if partner.species in (Species.Nanimon, Species.Numemon, Species.Geremon, Species.Sukamon, Species.Mamemon, Species.ExVeemon, Species.Garurumon, Species.Gururumon,
                           Species.Dolphmon, Species.MasterTyrannomon, Species.MagnaAngemon, Species.Datamon):
        if roll <= 49:
            andromon.say(t5.u6)
            change_form()
            return
    elif partner.species in (Species.Ninjamon, Species.MegaSeadramon, Species.WaruSeadramon):
        if roll <= 39:
            andromon.say(t5.u6)
            change_form()
            return
    elif roll <= 29:
        andromon.say(t5.u6)
        change_form()
        return
    andromon.say(t5.u8)
    tamer.say(t5.u9)
    andromon.say(t5.u10)
