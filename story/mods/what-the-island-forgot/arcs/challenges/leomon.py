# Gear Savanna 78: Leomon's resident challenge (it lives at Birdra Transport, city/birdra-transport.py).
from dw import *
from ...state import challenger, challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_LEOMON

savanna = screen(Screen.gear_savanna_78)

# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Leomon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home, at Birdra Transport (city/birdra-transport.py).
leomon = savanna.npc(Species.Leomon, at=(-50, 3150), hp=1500, mp=1490, offense=250, defense=205, speed=205, brain=180, bits=300, range=0, still=True, when=challenger == CH_LEOMON, alone=challenger == CH_LEOMON)



@leomon.on_talk
def challenge_leomon():
    if challenger != CH_LEOMON:
        say(t("challenge.home"))
        leave()
    else:
        if challenge_tried:
            say(t("leomon.challenge.retry"))
        else:
            say(t("leomon.challenge.intro1"), t("leomon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(1)
            if fight(leomon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("leomon.challenge.won"))
                give(Item.Flamingmane)
                give(bits=2500)
                narrator.say(t("leomon.challenge.reward"))
                challenger.add(CHALLENGE_BEATEN)
                run(-1650, 1250)
                leave()
