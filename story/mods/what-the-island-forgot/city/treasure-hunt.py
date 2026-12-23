# Treasure Hunt (209): Gabumon's home in the city, and Armadillomon's once it is recruited.
from dw import *
from dw.base.treasure_hunt import hunt, gabumon
from ..state import challenger, new_challenger, CH_GABUMON, CH_ARMADILLOMON


# Armadillomon stands on the purple circle left of the counter, facing the bottom of the screen (heading 3472, measured in the
# emulator by turning the model: the front of the model is at 3472, and its back, seen at 1424, is toward the camera). Its wild spot is the Ancient Speedy Region 87.
armadillomon = hunt.npc(Species.Armadillomon, at=(-450, 150), range=0, still=True, facing=3472, when=recruited(Species.Armadillomon))


@armadillomon.on_talk
def talk():
    say("Treasure! I swear there's treasure somewhere under this city!", "Drimogemon's tunnels go down a long way. I'm helping him find some buried treasures.")


# Resident challenges (content/tables/resident-challenges.json): the day Gabumon is out waiting at its old spot,
# it is not here.
@hunt.on_enter(when=engine.game_beaten)
def challenger_out_gabumon():
    if challenger == CH_GABUMON:
        gabumon.leave()
    if new_challenger == CH_ARMADILLOMON:
        armadillomon.leave()
