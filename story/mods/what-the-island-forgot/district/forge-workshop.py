# 362, the Forge: Candlemon, relit in the Lava Cave, keeps the fire and sells the disks it forges. Triceramon pushes
# the Forge's rock (its model and Digmon's do not fit the Stone Yard together). The stock is shared: Candlemon's regular disks
# alone, the super disks added once Triceramon is here, and either of them opens the shop.
from dw import *
from ..state import new_challenger, CH_CANDLEMON, CH_TRICERAMON

forge_workshop = new_screen(362, map="build/what-the-island-forgot-maps/screens/BARR06.MAP")
candlemon = forge_workshop.npc(Species.Candlemon, at=(0, -250), range=0, when=recruited(Species.Candlemon))
triceramon = forge_workshop.npc(Species.Triceramon, at=(500, -400), range=0, when=recruited(Species.Triceramon))


# Resident challenges (content/tables/resident-challenges.json): the day it is out waiting at its old spot, it is not here.
@forge_workshop.on_enter
def challenger_out():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_CANDLEMON:
        candlemon.leave()
    if new_challenger == CH_TRICERAMON:
        triceramon.leave()


@candlemon.on_talk
def talk():
    say("In the Lava Cave I nearly went out. Here I burn all day and make things that make you stronger.")
    if recruited(Species.Triceramon):
        shop(Item.OffDisk, Item.DefDisk, Item.HispeedDsk, Item.SOffDisk, Item.SDefDisk, Item.SSpeedDisk)
        return
    shop(Item.OffDisk, Item.DefDisk, Item.HispeedDsk)


@triceramon.on_talk
def talk():
    say("It goes there.", "...Good rock. Good city.")
    if recruited(Species.Candlemon):
        shop(Item.OffDisk, Item.DefDisk, Item.HispeedDsk, Item.SOffDisk, Item.SDefDisk, Item.SSpeedDisk)
        return
    shop(Item.SOffDisk, Item.SDefDisk, Item.SSpeedDisk)
