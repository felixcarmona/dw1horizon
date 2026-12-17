# Ancient Speedy Region 85, the quiet end of the valley and where Armadillomon used to dig (they swapped places: Saberdramon,
# Armadillomon and Triceramon together need 208 KB of heap there and 192 KB are free, so Armadillomon went to 87): Triceramon pushes
# a rock. A hard fight, the strength of the Dino Region's Tyrannomon. Its home is the Forge (district/forge-workshop.py).
from dw import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_TRICERAMON

region = screen(Screen.ancient_speedy_region_85)
triceramon = region.npc(Species.Triceramon, at=(-600, 800), hp=3100, mp=2800, offense=420, defense=240, speed=200, brain=200, bits=1200,
                        range=0, still=True, when=not recruited(Species.Triceramon) or new_challenger == CH_TRICERAMON, alone=not recruited(Species.Triceramon) or new_challenger == CH_TRICERAMON)


# It stands to the lower right of the screen (the same spot is the recruit's and the challenge's).
# Measured on both screens by turning the model through 0..3584 and looking: 0 faces the bottom of the screen, 1024 the left, 2048 the
# top, 3072 the right, 512 steps between.
@region.on_enter(when=not recruited(Species.Triceramon) or new_challenger == CH_TRICERAMON)
def triceramon_faces():
    triceramon.turn(3584)
    wait(300)

# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Triceramon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home.

def challenge():
    if new_challenger != CH_TRICERAMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("triceramon.challenge.retry"))
        else:
            say(t("triceramon.challenge.intro1"), t("triceramon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(triceramon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("triceramon.challenge.won"))
                give(Item.HornHelmet)
                give(bits=4000)
                narrator.say(t("triceramon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(-150, -950)
                leave()


@triceramon.on_talk
def talk():
    if recruited(Species.Triceramon):
        challenge()
    else:
        say("It goes there.")
        tamer.say("Why there?")
        say("It goes there.")
        if fight(triceramon, escape=False) == "won":
            say("You have good shoulders. There is more rock in the city?")
            walk_away(-128, -1500, looks=3)
            send_to_city(line="Triceramon joined the city!", species=Species.Triceramon, camera=False)
