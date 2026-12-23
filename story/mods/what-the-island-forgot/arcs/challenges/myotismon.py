# Grey Lord's Mansion 55: Myotismon, near where it was recruited in the original game; at night (00:00-05:00) it haunts File City's top map (city/myotismon.py).
from dw import *
from dw.names import *
from ...state import challenger, challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_MYOTISMON

site = screen(Screen.grey_lords_mansion_55)


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Myotismon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home. Not once the newspaper has retired him
# (myotismon_missing, set after the midnight pick): the tamer says he is not here, so no one waits.
myotismon_challenger = site.npc(Species.Myotismon, at=(300, 1950), hp=5600, mp=4800, offense=660, defense=530, speed=510, brain=570, bits=300, range=0, still=True, when=challenger == CH_MYOTISMON and not myotismon_missing, alone=challenger == CH_MYOTISMON and not myotismon_missing)


from dw.names import *
from dw.base.grey_lords_mansion_55 import myotismon as home_myotismon

# The mansion's own Myotismon (slot 0, placed while SkullGreymon is kept or he is freed and not retired) steps away on the day
# the challenger waits, so two Myotismon never stand there. Same condition as the base placement.
@site.on_enter(when=challenger == CH_MYOTISMON and (recruited(Species.SkullGreymon) or (myotismon_freed and not myotismon_missing)))
def challenge_away_home_myotismon():
    home_myotismon.leave()



@myotismon_challenger.on_talk
def challenge_myotismon():
    if challenger != CH_MYOTISMON:
        say(t("challenge.home"))
        leave()
    else:
        if challenge_tried:
            say(t("myotismon.challenge.retry"))
        else:
            say(t("myotismon.challenge.intro1"), t("myotismon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(1)
            if fight(myotismon_challenger, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("myotismon.challenge.won"))
                give(Item.BlackWing)
                give(bits=4000)
                narrator.say(t("myotismon.challenge.reward"))
                challenger.add(CHALLENGE_BEATEN)
                run(-1250, 950)
                leave()
