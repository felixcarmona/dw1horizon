# 360, the Power Station: the battery that lights the Works. Datamon, from Factorial Town, reads the code Digimon are written
# in: his service, "Rewrite", is here.
# Once recruited, Andromon stands by the battery at night (19:00-07:00; its `when=` below; by day it is at Factorial Town 157,
# arcs/factory/andromon-power.py): the once-only greeting, the card duel offer and the remodel are here.
from dw import *
from ..state import challenger, new_challenger, CH_ANDROMON, CH_DATAMON

power_station = new_screen(360, map="build/what-the-island-forgot-maps/screens/BARR04.MAP")
datamon = power_station.npc(Species.Datamon, at=(400, -500), range=0, when=recruited(Species.Datamon))
# section 7: the remodel library (city/andromon-remodel.py) speaks as entity 7, Andromon's number on the top map too
andromon = power_station.npc(Species.Andromon160, at=(-300, -450), range=0, section=7,
                             when=(clock.hour >= 19 or clock.hour < 7) and recruited(Species.Andromon)
                             and challenger != CH_ANDROMON)     # that day: out at Factorial Town 161 (arcs/challenges/andromon.py)


# Datamon's Rewrite: the partner becomes the recolour of its species,
# for 1000 Bits, always, once per life and one way. The limit is its own, apart from Andromon's remodel. It is in this screen's own
# script: the dispenser's library (script 219) has no room left.
#
# Digimon routine `rewrite` answers in engine.arg: 2 this partner was already rewritten, 0 the options or the model do not
# allow the result, 1 it can (or it started). Stats, weight, care mistakes and battles stay; the partner line keeps one
# form, now the new species, so a rewind does not undo it.
#
# Species with two versions (the player picks): Agumon -> SnowAgumon, BlackAgumon; Ogremon -> Fugamon, Hyogamon;
# Nanimon -> BomberNanimon, Citramon. The result goes in w61 (any id).
# Not listed, because the recolour has no partner data yet (a partner needs its raise row): Betamon -> ModokiBetamon,
# Palmon -> Aruraumon, Goblimon -> Shamamon / SnowGoblimon, ToyAgumon -> ClearAgumon, Frigimon -> MudFrigimon,
# Vegiemon -> RedVegiemon / Weedmon, Unimon -> ShimaUnimon, Flarerizamon -> DarkLizardmon, Drimogemon -> NiseDrimogemon,
# Sukamon -> PlatinumSukamon, Kokatorimon -> Akatorimon, Mojyamon -> JungleMojyamon, Yanmamon -> SandYanmamon.
#
# test_datamon_rewrite.py holds the same table and plays every row.
def version():
    if partner.species == Species.Agumon:
        raw.set_wreg(w61, 71)    # SnowAgumon
    elif partner.species == Species.Gabumon:
        raw.set_wreg(w61, 82)    # Psychemon
    elif partner.species == Species.Patamon:
        raw.set_wreg(w61, 96)    # Tsukaimon
    elif partner.species == Species.Kunemon:
        raw.set_wreg(w61, 74)    # Dokunemon
    elif partner.species == Species.Penguinmon:
        raw.set_wreg(w61, 93)    # Muchomon
    elif partner.species == Species.Hagurumon:
        raw.set_wreg(w61, 251)   # Solarmon
    elif partner.species == Species.Elecmon:
        raw.set_wreg(w61, 256)   # VioletElecmon
    elif partner.species == Species.Otamamon:
        raw.set_wreg(w61, 233)   # RedOtamamon
    elif partner.species == Species.Greymon:
        raw.set_wreg(w61, 483)   # FeralGreymon
    elif partner.species == Species.Devimon:
        raw.set_wreg(w61, 100)   # IceDevimon
    elif partner.species == Species.Numemon:
        raw.set_wreg(w61, 87)    # Geremon
    elif partner.species == Species.Angemon:
        raw.set_wreg(w61, 85)    # Piddomon
    elif partner.species == Species.Birdramon:
        raw.set_wreg(w61, 106)   # Saberdramon
    elif partner.species == Species.Garurumon:
        raw.set_wreg(w61, 105)   # Gururumon
    elif partner.species == Species.Ogremon:
        raw.set_wreg(w61, 89)    # Fugamon
    elif partner.species == Species.Shellmon:
        raw.set_wreg(w61, 91)    # MoriShellmon
    elif partner.species == Species.Bakemon:
        raw.set_wreg(w61, 107)   # Soulmon
    elif partner.species == Species.Nanimon:
        raw.set_wreg(w61, 232)   # BomberNanimon
    elif partner.species == Species.Gatomon:
        raw.set_wreg(w61, 222)   # BlackGatomon
    elif partner.species == Species.Wizardmon:
        raw.set_wreg(w61, 242)   # Sorcermon
    elif partner.species == Species.Ninjamon:
        raw.set_wreg(w61, 489)   # Kogamon
    elif partner.species == Species.MetalGreymon:
        raw.set_wreg(w61, 12)    # VirusGreymon
    elif partner.species == Species.Monzaemon:
        raw.set_wreg(w61, 70)    # WaruMonzaemon
    elif partner.species == Species.Giromon:
        raw.set_wreg(w61, 90)    # Tekkamon
    elif partner.species == Species.Megadramon:
        raw.set_wreg(w61, 64)    # Gigadramon
    elif partner.species == Species.MegaSeadramon:
        raw.set_wreg(w61, 112)   # WaruSeadramon
    elif partner.species == Species.WereGarurumon:
        raw.set_wreg(w61, 484)   # WaruGururumon
    elif partner.species == Species.WarGreymon:
        raw.set_wreg(w61, 478)   # ChaosGreymon
    elif partner.species == Species.MetalGarurumon:
        raw.set_wreg(w61, 485)   # MetalGururumon
    elif partner.species == Species.Omnimon:
        raw.set_wreg(w61, 486)   # ZwartOmnimon
    else:
        engine.arg.set(3)        # no other version


@datamon.on_talk
def rewrite_partner():
    datamon.say(t("datamon.rewrite.intro"))
    engine.arg.set(0)
    raw.set_wreg(w61, 3)        # any species: a used rewrite answers 2 before the target is looked at
    raw.call_digimon_routine(DigimonRoutine.rewrite)
    if engine.arg == 2:
        datamon.say(t("datamon.rewrite.used"))
        return
    engine.arg.set(0)
    version()
    if engine.arg == 3:
        datamon.say(t("datamon.rewrite.none"))
        return
    raw.call_digimon_routine(DigimonRoutine.rewrite)        # only asks
    if engine.arg == 0:
        datamon.say(t("datamon.rewrite.none"))
        return
    datamon.say(t("datamon.rewrite.offer"))
    if not ask(yes=t("datamon.rewrite.yes"), no=t("datamon.rewrite.no")):
        datamon.say(t("datamon.rewrite.decline"))
        return
    if bits < 1000:
        datamon.say(t("datamon.rewrite.no_bits"))
        return
    if partner.species == Species.Agumon:
        datamon.say(t("datamon.rewrite.branch"))
        match choose(snow=t("datamon.rewrite.SnowAgumon"), black=t("datamon.rewrite.BlackAgumon")):
            case "snow":
                pass
            case "black":
                raw.set_wreg(w61, 482)
            case _:
                datamon.say(t("datamon.rewrite.decline"))
                return
    elif partner.species == Species.Ogremon:
        datamon.say(t("datamon.rewrite.branch"))
        match choose(fuga=t("datamon.rewrite.Fugamon"), hyoga=t("datamon.rewrite.Hyogamon")):
            case "fuga":
                pass
            case "hyoga":
                raw.set_wreg(w61, 72)
            case _:
                datamon.say(t("datamon.rewrite.decline"))
                return
    elif partner.species == Species.Nanimon:
        datamon.say(t("datamon.rewrite.branch"))
        match choose(bomber=t("datamon.rewrite.BomberNanimon"), citra=t("datamon.rewrite.Citramon")):
            case "bomber":
                pass
            case "citra":
                raw.set_wreg(w61, 487)
            case _:
                datamon.say(t("datamon.rewrite.decline"))
                return
    engine.arg.set(0)
    raw.call_digimon_routine(DigimonRoutine.rewrite)        # asks again: the second version may be refused
    if engine.arg == 0:
        datamon.say(t("datamon.rewrite.none"))
        return
    take(bits=1000)
    datamon.say(t("datamon.rewrite.processing"))
    hide_hud()
    engine.arg.set(1)
    raw.call_digimon_routine(DigimonRoutine.rewrite)
    wait(28500)
    datamon.say(t("datamon.rewrite.success"))
    tamer.say(t("datamon.rewrite.colours"))


@andromon.on_talk
def remodel():
    # in the dispenser's library (city/andromon-remodel.py)
    engine.arg.set(13)      # the library's argument
    jump_to_script(219, 54)


# Resident challenges (content/tables/resident-challenges.json): the day one of them is out waiting at its old
# spot, it is not here.
@power_station.on_enter
def challenger_out_datamon():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_DATAMON:
        datamon.leave()
    if pstat(139) == 4:                # "Not now" to Andromon's card duel: it offers again on the next visit
        pstat(139).set(0)
