# 364, the Market Shed: Tapirmon, woken at Dragon Eye Lake, runs the stall (fruit and roots from all over the island) and
# sells a dream or two with them. Floramon, from the Native Forest, keeps the seed it guarded here: the Item Bank 211 has no
# heap for its model. The stall is one: Tapirmon's stock alone, Floramon's two items added once she is here, and either of them
# opens it (the Betamon and Coelamon shop works the same way).
from dw import *
from ..state import new_challenger, CH_FLORAMON, CH_TAPIRMON

market_shed = new_screen(364, map="build/what-the-island-forgot-maps/screens/BARR08.MAP")
tapirmon = market_shed.npc(Species.Tapirmon, at=(0, 100), range=0, when=recruited(Species.Tapirmon))
floramon = market_shed.npc(Species.Floramon, at=(400, -150), range=0, when=recruited(Species.Floramon))


@tapirmon.on_talk
def talk():
    say("Fresh from every corner of the island! The dreams are free. The fruit is not.")
    if recruited(Species.Floramon):
        shop(Item.BlueApple, Item.RedBerry, Item.SweetNut, Item.SuperVeggy, Item.Pricklypear, Item.BigBerry)
        return
    shop(Item.BlueApple, Item.RedBerry, Item.SweetNut, Item.SuperVeggy)


@floramon.on_talk
def talk():
    say("Tapirmon sells the dreams. I keep the seeds safe.", "Yours is growing. Everything grows here, even in the shade of a shed.")
    if recruited(Species.Tapirmon):
        shop(Item.BlueApple, Item.RedBerry, Item.SweetNut, Item.SuperVeggy, Item.Pricklypear, Item.BigBerry)
        return
    shop(Item.Pricklypear, Item.BigBerry)


# Resident challenges (content/tables/resident-challenges.json): the day one of them is out waiting at its old
# spot, it is not here.
@market_shed.on_enter
def challenger_out_floramon_tapirmon():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_FLORAMON:
        floramon.leave()
    if new_challenger == CH_TAPIRMON:
        tapirmon.leave()
