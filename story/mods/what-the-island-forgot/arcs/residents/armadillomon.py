# Ancient Speedy Region 87, next door to the Ancient Dino Region (it swapped places with Triceramon, whose bigger model asked
# for the Council's spot on 85): Armadillomon, half buried, is
# sure of its treasure and will not share the spot without a tussle. It is there only in a sandstorm (Panon's request), alone: the
# screen's wild Digimon are back in any other weather, and once it is recruited. Its home is the Treasure Hunt 209 (city/treasure-hunt.py).
from dw import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_ARMADILLOMON

valley = screen(Screen.ancient_speedy_region_87)
# It stands to the right of the screen (the same spot is the recruit's and the challenge's).
# Placed already facing that way (facing=, the .MAP's own heading), so it never turns in view. Measured on both screens by turning
# the model through 0..3584 and looking: 0 faces the bottom of the screen, 1024 the left, 2048 the top, 3072 the right.
armadillomon = valley.npc(Species.Armadillomon, at=(400, -1200), hp=1800, mp=2000, offense=300, defense=180, speed=150, brain=100, bits=600,
                          range=0, still=True, facing=3072, when=(weather.sandstorm and not recruited(Species.Armadillomon)) or new_challenger == CH_ARMADILLOMON,
                          alone=(weather.sandstorm and not recruited(Species.Armadillomon)) or new_challenger == CH_ARMADILLOMON)

# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Armadillomon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home.

def challenge():
    if new_challenger != CH_ARMADILLOMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("armadillomon.challenge.retry"))
        else:
            say(t("armadillomon.challenge.intro1"), t("armadillomon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(armadillomon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("armadillomon.challenge.won"))
                give(Item.GoldAcorn)
                give(bits=1500)
                narrator.say(t("armadillomon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(1050, -1150)
                leave()


@armadillomon.on_talk
def talk():
    if recruited(Species.Armadillomon):
        challenge()
    else:
        say("Treasure! I swear there's treasure right under here!")
        say("This is my hole! Find your own!")
        # Scripted battles keep the defeated NPC for its reply instead of fleeing first.
        if fight(armadillomon, escape=False) == "won":
            say("Nothing down there but more dirt anyway.")
            say("Somebody in the city must be hiding better things.")
            walk_away(-950, -1450, looks=3)
            send_to_city(line="Armadillomon joined the city!", species=Species.Armadillomon)
