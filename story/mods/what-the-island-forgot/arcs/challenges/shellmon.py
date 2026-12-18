# Great Canyon 127: Shellmon, recruited here in the original game; it lives in the city (city/lower-city.py).
from dw import *
from dw.names import *
from dw.base.great_canyon_127 import shellmon as home_shellmon
from ...state import root1, challenger, challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_SHELLMON

site = screen(Screen.great_canyon_127)


# Shellmon (stuck on his rock) only shows up once the Motor is broken (root1, set in arcs/canyon/engine-room.py): the base's
# maphead puts him here as soon as the plea is heard and the fortress lift ridden back, so until the Motor goes he is taken
# away again as the screen opens. His own talk (the original, base script) is what recruits him. A save that left the
# Motor alone gets him as soon as it breaks it; a save that broke it already is unchanged.
@site.on_enter(when=ogre_fortress_elevator_ridden and shellmon_plea_heard and not root1 and not recruited(Species.Shellmon))
def shellmon_waits_for_the_motor():
    home_shellmon.leave()


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Shellmon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home.
# No wild Goblimon either while the recruit Shellmon waits (the Motor broken, himself not yet in the city): `alone=` keeps the screen's wilds away.
shellmon = site.npc(Species.Shellmon, at=(2150, -1400), hp=2500, mp=2500, offense=250, defense=250, speed=250, brain=250, bits=300, range=0, still=True, when=challenger == CH_SHELLMON, alone=(root1 and not recruited(Species.Shellmon)) or challenger == CH_SHELLMON)



@shellmon.on_talk
def challenge_shellmon():
    if challenger != CH_SHELLMON:
        say(t("challenge.home"))
        leave()
    else:
        if challenge_tried:
            say(t("shellmon.challenge.retry"))
        else:
            say(t("shellmon.challenge.intro1"), t("shellmon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(1)
            if fight(shellmon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("shellmon.challenge.won"))
                give(Item.RedShell)
                give(bits=2500)
                narrator.say(t("shellmon.challenge.reward"))
                challenger.add(CHALLENGE_BEATEN)
                run(650, -2100)
                leave()
