# 162, Factorial Town, the remodelling machine (§3.5): with the factory kept shut its power is the archive's. And Datamon sorts
# the scrap behind the machine into piles only it understands (arcs/residents/README.md; its home: district/scrap-office.py),
# a fight at the town's strength.
from dw import *
from dw.base.factorial_town_162 import guardromon0
from dw.text import text
from ...state import factory_kept_shut
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_DATAMON

machine_room = screen(Screen.factorial_town_162)
datamon = machine_room.npc(Species.Datamon, at=(100, -1450), hp=4000, mp=4200, offense=700, defense=370, speed=320, brain=350, bits=1300,
                           range=0, still=True, when=not recruited(Species.Datamon) or new_challenger == CH_DATAMON, alone=new_challenger == CH_DATAMON)

@guardromon0.on_talk(when=factory_kept_shut)
def no_power():
    say("Remodeling unavailable. All power is assigned to the archive.")


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Datamon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home.

def challenge():
    if new_challenger != CH_DATAMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("datamon.challenge.retry"))
        else:
            say(t("datamon.challenge.intro1"), t("datamon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(datamon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("datamon.challenge.won"))
                give(Item.CyberPart)
                give(bits=4000)
                narrator.say(t("datamon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(3150, -850)
                leave()


@datamon.on_talk
def talk():
    if recruited(Species.Datamon):
        challenge()
    else:
        say("Everything lost ends up in a file. I keep the files.")
        if fight(datamon, escape=False) == "won":
            say("You are worth a file of your own.")
            walk_away(-50, -2650, looks=3)
            send_to_city(line="Datamon joined the city!", species=Species.Datamon, camera=False)


# The remodelling list (Discord, 2026-12). A remodel is a change of form and nothing more: digimon routine `remodel` gives no
# stats, no lifetime and no tamer level, and each partner gets one for its whole life (the engine keeps that with the egg:
# it answers 2 in engine.arg once it is spent, and 0 when the options or the model do not allow the result). Three prices,
# by how far the form goes; the odds are out of 100 and a failed try keeps the fee. The result goes in w61 (any id).
#
#   3000   Nanimon -> BomberNanimon 40, Thundermon 10       Numemon, Geremon, Sukamon -> Raremon 40, Garbagemon 10
#          Mamemon -> MetalMamemon 40, Giromon 10           ExVeemon -> Lighdramon 50    Dolphmon -> Submarimon 50
#          MasterTyrannomon -> MetalTyrannomon 50           MagnaAngemon -> Andromon 50  Datamon -> Bulbmon 50
#   5000   Ninjamon -> Starmon 30, Tekkamon 10              MegaSeadramon, WaruSeadramon -> Gigadramon 30, MetalSeadramon 10
#          Machinedramon -> Chaosdramon 30
#   10000  Tyrannomon -> MetalTyrannomon 30   Greymon -> MetalGreymon 30   Veedramon -> MetalGreymon (Virus) 30
#          Growlmon -> WarGrowlmon 30   Leomon -> GrapLeomon 30   Centarumon -> Assaultmon 30   Angemon, Devimon -> Andromon 30
#          Andromon -> HiAndromon 30    Etemon -> MetalEtemon 30  Airdramon -> Megadramon 20, Gigadramon 10
#
# test_guardromon_remodel.py holds the same table and plays every row. The words are the base game's, but for the fees.
t5 = text.s156.sec5


def usual_form():
    if partner.species == Species.Nanimon:
        raw.set_wreg(w61, 232)   # BomberNanimon
    elif partner.species in (Species.Numemon, Species.Geremon, Species.Sukamon):
        raw.set_wreg(w61, 264)   # Raremon
    elif partner.species == Species.Mamemon:
        raw.set_wreg(w61, 27)    # MetalMamemon
    elif partner.species == Species.ExVeemon:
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
    elif partner.species == Species.Machinedramon:
        raw.set_wreg(w61, 289)   # Chaosdramon
    elif partner.species == Species.Greymon:
        raw.set_wreg(w61, 224)   # MetalGreymonVaccine
    elif partner.species == Species.Veedramon:
        raw.set_wreg(w61, 12)    # MetalGreymonVirus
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


@guardromon0.on_talk(when=not factory_kept_shut)
def remodel():
    raw.entity_walk_to_entity(partner, 1, tamer)
    tamer.arrived()
    engine.arg.set(0)
    usual_form()
    if engine.arg == 3:
        say(t5.u1)
        return
    raw.call_digimon_routine(DigimonRoutine.remodel)        # only asks
    if engine.arg == 2:
        say(t("remodel.once"))
        return
    if engine.arg == 0:
        say(t5.u1)
        return
    if partner.species in (Species.Nanimon, Species.Numemon, Species.Geremon, Species.Sukamon, Species.Mamemon, Species.ExVeemon,
                           Species.Dolphmon, Species.MasterTyrannomon, Species.MagnaAngemon, Species.Datamon):
        say(t("remodel.fee3000"))
        if not ask(yes=t5.m0.o0, no=t5.m0.o1):
            return
        if bits < 3000:
            say(t5.u2)
            return
        take(bits=3000)
    elif partner.species in (Species.Ninjamon, Species.MegaSeadramon, Species.WaruSeadramon, Species.Machinedramon):
        say(t("remodel.fee5000"))
        if not ask(yes=t5.m0.o0, no=t5.m0.o1):
            return
        if bits < 5000:
            say(t5.u2)
            return
        take(bits=5000)
    else:
        say(t("remodel.fee10000"))
        if not ask(yes=t5.m0.o0, no=t5.m0.o1):
            return
        if bits < 10000:
            say(t5.u2)
            return
        take(bits=10000)
    say(t5.u3)
    roll = random.roll(99)
    if roll <= 9:
        if partner.species in (Species.Nanimon, Species.Numemon, Species.Geremon, Species.Sukamon, Species.Mamemon, Species.Ninjamon,
                               Species.MegaSeadramon, Species.WaruSeadramon, Species.Airdramon):
            special_form()
            engine.arg.set(0)
            raw.call_digimon_routine(DigimonRoutine.remodel)
            if engine.arg == 1:
                say(t5.u4)
                change_form()
                return
            usual_form()        # the special form does not fit: the usual one
    if partner.species in (Species.Nanimon, Species.Numemon, Species.Geremon, Species.Sukamon, Species.Mamemon, Species.ExVeemon,
                           Species.Dolphmon, Species.MasterTyrannomon, Species.MagnaAngemon, Species.Datamon):
        if roll <= 49:
            say(t5.u6)
            change_form()
            return
    elif partner.species in (Species.Ninjamon, Species.MegaSeadramon, Species.WaruSeadramon):
        if roll <= 39:
            say(t5.u6)
            change_form()
            return
    elif roll <= 29:
        say(t5.u6)
        change_form()
        return
    say(t5.u8)
    tamer.say(t5.u9)
    say(t5.u10)
