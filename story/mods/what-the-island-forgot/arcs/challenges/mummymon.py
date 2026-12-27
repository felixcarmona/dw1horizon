# Overdell 34: Mummymon (species 334, the new pool), the day he is the resident challenger and has not been beaten yet. The
# screen has no free slot, so he takes over the third Dark Lizardmon's (the day one at (1198, 3593)); while he waits, the
# screen's other wild Digimon stay away (alone=) and the Tsukaimon of the night do not stand with him. Any other day the
# slot is that wild Digimon again, as in the base. He lives in the Clinic and on the upper square (city/mummymon-*.py).
from dw import *
from dw.base.overdell import darklizardmon3
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_MUMMYMON

mummymon = take_over(darklizardmon3, species=Species.Mummymon, at=(1198, 3593), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                     brain=295, bits=300, still=True,
                     when=new_challenger == CH_MUMMYMON, alone=new_challenger == CH_MUMMYMON)


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten and every new resident is recruited
# (he is the only one), the day Mummymon is the challenger and has not been beaten yet he waits here, stronger.
@mummymon.on_talk
def challenge_mummymon():
    if new_challenger != CH_MUMMYMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("mummymon.challenge.retry"))
        else:
            say(t("mummymon.challenge.intro1"), t("mummymon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(mummymon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: he waits here all day
                say(t("mummymon.challenge.won"))
                give(Item.RestPillow)
                give(bits=4000)
                narrator.say(t("mummymon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(2900, 3350)
                leave()
