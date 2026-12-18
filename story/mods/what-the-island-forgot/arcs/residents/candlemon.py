# Lava Cave 125: Candlemon, its flame nearly out. A friendly fight, weaker than the zone's. Its home is the Forge
# (district/forge-workshop.py).
from dw import *
from dw.base.lava_cave_125 import demimeramon
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_CANDLEMON

cave = screen(Screen.lava_cave_125)
candlemon = cave.npc(Species.Candlemon, at=(2500, -650), hp=700, mp=1200, offense=200, defense=90, speed=80, brain=80, bits=200,
                     range=0, still=True, when=not recruited(Species.Candlemon) or new_challenger == CH_CANDLEMON, alone=not recruited(Species.Candlemon) or new_challenger == CH_CANDLEMON)


# Nobody else stands in the cave while Candlemon waits (the Council's rule for every Horizon recruit): the cave's own DemiMeramon
# (it trades card 30 for bits) leaves as the screen opens and is back once Candlemon has joined, except on his challenge day.
@cave.on_enter(when=not recruited(Species.Candlemon) or new_challenger == CH_CANDLEMON)
def demimeramon_away():
    demimeramon.leave()


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Candlemon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home.

def challenge():
    if new_challenger != CH_CANDLEMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("candlemon.challenge.retry"))
        else:
            say(t("candlemon.challenge.intro1"), t("candlemon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            demimeramon.leave()       # the screen's own DemiMeramon wanders over: left on the field it can stand in the partner's way as the fight starts, and the battle never begins
            if fight(candlemon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("candlemon.challenge.won"))
                give(Item.Fireball)
                give(bits=1500)
                narrator.say(t("candlemon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(2950, 550)
                leave()


@candlemon.on_talk
def talk():
    if recruited(Species.Candlemon):
        challenge()
    else:
        say("Too hot to die, too small to burn.")
        say("Give me a good fight. It's the only thing that still lights me.")
        demimeramon.leave()           # see the challenge: nothing else on the field while the fight starts
        if fight(candlemon, escape=False) == "won":
            say("That lit me up! Have you got a forge?")
            walk_away(2650, -1850, looks=3)
            send_to_city(line="Candlemon joined the city!", species=Species.Candlemon, camera=False)
