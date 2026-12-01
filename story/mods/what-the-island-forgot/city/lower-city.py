# Lower File City (script 163, its 24 screens share one cast): the game's residents here who go out as challengers after the ending.
from dw import *
from dw.base.file_city_180 import city_180, city_181, betamon, elecmon, kunemon, ogremon, shellmon, bakemon, megadramon
from ..state import challenger, CH_ELECMON, CH_KUNEMON, CH_OGREMON, CH_SHELLMON, CH_BAKEMON, CH_MEGADRAMON


# Resident challenges (content/tables/resident-challenges.json): the day one of them is out waiting at its old
# spot, it is not here.
@city_180.on_enter(when=engine.game_beaten)
def challenger_out_residents():
    if challenger == CH_ELECMON:
        elecmon.leave()
    if challenger == CH_KUNEMON:
        kunemon.leave()
    if challenger == CH_OGREMON:
        ogremon.leave()
    if challenger == CH_SHELLMON:
        shellmon.leave()
    if challenger == CH_BAKEMON:
        bakemon.leave()
    if challenger == CH_MEGADRAMON:
        megadramon.leave()


# The Betamon and Coelamon shop with both here: Recovery, MP Floppy, Meat, Various and Autopilot (the base also sold Med
# Recovery). One of them alone keeps the base's three items. Same lines as the base's (the counter and Betamon's talk),
# only for the case where the shop opens, the intro lines having been said. Script 163 serves screens 180-203; the counter
# (use trigger 1) exists from 181 on, so the handler hangs on city_181 (the same section 81 for every screen).
@city_181.on_use(1, when=recruited(Species.Betamon) and recruited(Species.Coelamon) and betamon_shop_met.coelamon_joined
                          and not recruited(Species.Patamon) and not recruited(Species.Biyomon)
                          and not recruited(Species.Unimon) and not recruited(Species.Monochromon))
def small_shop_counter():
    tamer.turn(1024)
    sound(0, 0)
    wait(250)
    raw.set_textbox_origin(-628, 0, 2226)
    shop_stock.sm_recovery.set()
    shop_stock.mp_floppy.set()
    shop_stock.various.set()
    shop_stock.auto_pilot.set()
    shop_stock.meat.set()
    engine.picker_mode.clear()
    call(Routine.shop, arg=255)
    shop_stock.sm_recovery.clear()
    shop_stock.mp_floppy.clear()
    shop_stock.various.clear()
    shop_stock.auto_pilot.clear()
    shop_stock.meat.clear()
    dws("return;")    # the base's own counter code must not open its shop after this one


@betamon.on_talk(when=recruited(Species.Betamon) and recruited(Species.Coelamon) and betamon_shop_met.coelamon_joined
                          and not recruited(Species.Patamon) and not recruited(Species.Biyomon)
                          and not recruited(Species.Unimon) and not recruited(Species.Monochromon))
def small_shop_talk():
    shop(Item.SmRecovery, Item.MPFloppy, Item.Meat, Item.Various, Item.AutoPilot)
