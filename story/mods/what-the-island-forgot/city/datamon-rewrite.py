# Datamon's Rewrite, in the Power Station (district/power-station.py): the partner becomes the recolour of its species,
# for 1000 Bits, always, once per life and one way. The limit is its own, apart from Andromon's remodel. It lives in the
# dispenser's library (script 219); a library costs no memory while the screen runs.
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
from dw import *
from dw.text import text

lib = script(219)
datamon = entity(5)         # Datamon's number on screen 360 (the first new NPC there: slot 0)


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


@lib.section(56, when=engine.arg == 15)    # the library's argument (engine.arg), set by Datamon's talk (15)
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
    take(bits=1000)
    datamon.say(t("datamon.rewrite.processing"))
    hide_hud()
    engine.arg.set(1)
    raw.call_digimon_routine(DigimonRoutine.rewrite)
    wait(28500)
    datamon.say(t("datamon.rewrite.success"))
    tamer.say(t("datamon.rewrite.colours"))
