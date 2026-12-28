# Grey Lord's Mansion 52 (the way out of Overdell Cemetery): Mummymon (species 334, the new pool), the day he is the resident
# challenger and has not been beaten yet. The hall has a free slot (the hunters' ambush takes slot 1, he the next); while he waits the site has no wild Digimon (alone=, the rule of every resident challenge); the night the
# ambush is still to come he is not here (its scene loads a model the heap has no room for beside his). Any other day he is not here. He lives in the Clinic and on the upper square
# (city/mummymon-*.py) and visits the cemetery at night (arcs/challenges/bakemon.py).
from dw import *
from ...state import root2, ambush2_fought, new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_MUMMYMON

site = screen(Screen.grey_lords_mansion_52)

mummymon = site.npc(Species.Mummymon, at=(500, -1000), hp=2990, mp=3020, offense=395, defense=350, speed=300, brain=295, bits=300,
                    range=0, still=True, when=new_challenger == CH_MUMMYMON and not (root2 and not ambush2_fought),
                    alone=new_challenger == CH_MUMMYMON and not (root2 and not ambush2_fought))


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
                run(0, -1750)
                leave()
