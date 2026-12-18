# 363, the Cold Store: Zudomon, who waited in Freezeland, keeps the room cold and sells only fish
# (Black Trout and Digiseabass stay catch-only).
from dw import *
from ..state import new_challenger, CH_ZUDOMON

cold_store = new_screen(363, map="build/what-the-island-forgot-maps/screens/BARR07.MAP")
zudomon = cold_store.npc(Species.Zudomon, at=(0, 100), range=0, when=recruited(Species.Zudomon))


@zudomon.on_talk
def talk():
    say("I carry the catch in on my back. Every fish here was caught this week and kept cold.")
    shop(Item.Digianchovy, Item.Digisnapper, Item.DigiTrout, Item.Digicatfish)


# Resident challenges (content/tables/resident-challenges.json): the day Zudomon is out waiting at its old
# spot, it is not here.
@cold_store.on_enter
def challenger_out_zudomon():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_ZUDOMON:
        zudomon.leave()
