# Freezeland 93: Angemon, near where it was recruited in the original game; it lives in the city (city/jijimons-house-205.py).
from dw import *
from ...state import challenger, challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_ANGEMON

site = screen(Screen.freezeland_93)


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Angemon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home. Not while he is the Vault's door (the Wall of
# Hearts unrecruits him, possibly after the midnight pick): then no one waits.
angemon = site.npc(Species.Angemon, at=(350, -650), hp=4000, mp=4000, offense=400, defense=400, speed=400, brain=400, bits=300, range=0, still=True, when=challenger == CH_ANGEMON and recruited(Species.Angemon), alone=challenger == CH_ANGEMON and recruited(Species.Angemon))



@angemon.on_talk
def challenge_angemon():
    if challenger != CH_ANGEMON:
        say(t("challenge.home"))
        leave()
    else:
        if challenge_tried:
            say(t("angemon.challenge.retry"))
        else:
            say(t("angemon.challenge.intro1"), t("angemon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(1)
            if fight(angemon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("angemon.challenge.won"))
                give(Item.WhiteWing)
                give(bits=2500)
                narrator.say(t("angemon.challenge.reward"))
                challenger.add(CHALLENGE_BEATEN)
                run(1850, 1350)
                leave()
