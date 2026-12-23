# 162, Factorial Town, the remodelling machine (§3.5): its Guardromon is gone, Andromon remodels in the city. And Datamon sorts
# the scrap behind the machine into piles only it understands (arcs/residents/README.md; its home: district/power-station.py),
# a fight at the town's strength.
from dw import *
from dw.base.factorial_town_162 import guardromon0
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_DATAMON

machine_room = screen(Screen.factorial_town_162)
datamon = machine_room.npc(Species.Datamon, at=(950, -1450), hp=4000, mp=4200, offense=700, defense=370, speed=320, brain=350, bits=1300,
                           range=0, still=True, when=not recruited(Species.Datamon) or new_challenger == CH_DATAMON, alone=not recruited(Species.Datamon) or new_challenger == CH_DATAMON)

# The Guardromon at the remodelling machine is gone (the Council, 2026-12): Andromon does its remodel in File City
# (city/andromon-remodel.py), whoever keeps the power on.
@machine_room.on_enter(when=engine.prosperity >= 0)       # always: a handler on the base's screen needs a guard
def guardromon_gone():
    guardromon0.leave()


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Datamon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home.

def challenge():
    if new_challenger != CH_DATAMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("datamon.challenge.retry"))
        else:
            say(t("datamon.challenge.intro1"), t("datamon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(datamon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("datamon.challenge.won"))
                give(Item.CyberPart)
                give(bits=4000)
                narrator.say(t("datamon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(3150, -850)
                leave()


@datamon.on_talk
def talk():
    if recruited(Species.Datamon):
        challenge()
    else:
        say("Everything lost ends up in a file. I keep the files.")
        if fight(datamon, escape=False) == "won":
            say("You are worth a file of your own.")
            walk_away(-50, -2650, looks=3)
            send_to_city(line="Datamon joined the city!", species=Species.Datamon, camera=False)
