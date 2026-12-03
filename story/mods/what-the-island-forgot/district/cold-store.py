# 363, the Cold Store: Mammothmon, who stood in Freezeland since before the ice, keeps the room cold and sells only fish
# (Black Trout and Digiseabass stay catch-only).
from dw import *
from ..state import new_challenger, CH_MAMMOTHMON

cold_store = new_screen(363, map="build/what-the-island-forgot-maps/screens/BARR07.MAP")
mammothmon = cold_store.npc(Species.Mammothmon, at=(0, 100), range=0, when=recruited(Species.Mammothmon))


@mammothmon.on_talk
def talk():
    say("I carried the ice in on my back. Every fish here was caught this week and kept cold.")
    shop(Item.Digianchovy, Item.Digisnapper, Item.DigiTrout, Item.Digicatfish)


# Resident challenges (content/tables/resident-challenges.json): the day Mammothmon is out waiting at its old
# spot, it is not here.
@cold_store.on_enter
def challenger_out_mammothmon():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_MAMMOTHMON:
        mammothmon.leave()
