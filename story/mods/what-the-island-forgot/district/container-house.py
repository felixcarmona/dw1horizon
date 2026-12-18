# 365, the Container House: the one real home of the Works. Starmon, fallen from Mt. Panorama's sky, and Bearmon, freed from the
# hunters' Kennel in the Seam (arcs/seam/kennel.py), share it.
from dw import *
from ..state import new_challenger, CH_STARMON, CH_BEARMON, STARMON_GREETED

container_house = new_screen(365, map="build/what-the-island-forgot-maps/screens/BARR09.MAP")
starmon = container_house.npc(Species.Starmon, at=(-250, -450), range=0, when=recruited(Species.Starmon))
bearmon = container_house.npc(Species.Bearmon, at=(300, -200), range=0, when=recruited(Species.Bearmon))


# Resident challenges (content/tables/resident-challenges.json): the day it is out waiting at its old spot, it is not here.
@container_house.on_enter
def challenger_out():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_STARMON:
        starmon.leave()
    if new_challenger == CH_BEARMON:
        bearmon.leave()


@starmon.on_talk
def talk():
    if not trigger(STARMON_GREETED):                      # the first talk only: a story bit (bit 0 of the saved wide register w2)
        say("We painted the round window ourselves. From it I can almost see where I fell from.", "A box is a house once somebody waits for you in it.")
        trigger(STARMON_GREETED).set()
    say("I know a thing or two about names. Stars get theirs from whoever looks up. Shall I give your partner a new one?")
    if ask(yes="A new name", no="Not now"):
        call(Routine.naming_and_intro, arg=3)             # the name box of Jijimon's rename (arg 3: the partner's name; an empty one is allowed)
        say("There. A name is a star somebody finally pointed at.")


@bearmon.on_talk
def talk():
    say("I remember my name, I remember the hills. Every morning I say both out loud, just in case.")
