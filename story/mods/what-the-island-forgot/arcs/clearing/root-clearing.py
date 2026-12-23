# 314, the Root Clearing: two Goblimon from the field next door (MAYO03's).
# Each won fight has a 25 % chance to leave Meat, matching the Goblimon food drop.
# Daily ground food: the three mushrooms of the forest script it replaces.
# Starmon, the Container House's recruit (district/container-house.py), waits at the lower left, by the spot the Council
# circled in the picture (circle centre (-1303, -1196); this tile, 37,61, is 70 units off with a free 3x3: tile 36,61 would
# cut off the pocket west of it in the route check). Far from both arrivals, (104, 3503) and (1697, -1858).
from dw import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_STARMON

clearing = new_screen(314, map="build/what-the-island-forgot-maps/screens/ROOT01.MAP")
goblin_east = clearing.npc(Species.Goblimon, at=(1642, 935), hp=400, mp=800, offense=160, defense=70, speed=50, brain=50, bits=300)
goblin_south = clearing.npc(Species.Goblimon, at=(750, -850), hp=400, mp=800, offense=160, defense=70, speed=50, brain=50, bits=300)
starmon = clearing.npc(Species.Starmon, at=(-1250, -1150), facing=3584, hp=1200, mp=2000, offense=300, defense=150, speed=130, brain=100, bits=300,
                       range=0, still=True, when=not recruited(Species.Starmon) or new_challenger == CH_STARMON,
                       alone=not recruited(Species.Starmon) or new_challenger == CH_STARMON)


@clearing.on_enter
def ground_food():
    if random.chance(2):
        spawn_item(Item.Deluxmushrm, at=(-50, -150))
    if random.chance(25):
        spawn_item(Item.Digimushrm, at=(350, -250))
    if random.chance(15):
        spawn_item(Item.Digimushrm, at=(1450, -1350))


def beaten():
    if random.chance(25):
        give(Item.Meat)


@goblin_east.on_talk
def talk():
    if fight(goblin_east) == "won":
        beaten()


@goblin_south.on_talk
def talk():
    if fight(goblin_south) == "won":
        beaten()


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Starmon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home.

def challenge():
    if new_challenger != CH_STARMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("starmon.challenge.retry"))
        else:
            say(t("starmon.challenge.intro1"), t("starmon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(starmon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("starmon.challenge.won"))
                give(Item.NorthStar)
                give(bits=2500)
                narrator.say(t("starmon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(-950, -1150)
                leave()


@starmon.on_talk
def talk():
    if recruited(Species.Starmon):
        challenge()
    else:
        say("Do you know how far I've fallen?")
        say("Never mind. Want to see some stars?")
        if fight(starmon, escape=False) == "won":
            say("A hit like that! The city must be full of stars.")
            walk_away(-950, -1150, looks=3)      # a tile centre of open ground three tiles east (an edge can leave him short and the scene waiting)
            send_to_city(line="Starmon joined the city!", species=Species.Starmon, camera=False)
