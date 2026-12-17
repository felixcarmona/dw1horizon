# Freezeland 94 (the brief's 92 reads no NPC list): Zudomon has stood here in the snow. An end-game fight, the
# strength of Mt. Infinity's wild Digimon. Its home is the Cold Store (district/cold-store.py).
from dw import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_ZUDOMON

field = screen(Screen.freezeland_94)
zudomon = field.npc(Species.Zudomon, at=(0, 450), hp=4650, mp=4000, offense=640, defense=340, speed=250, brain=200, bits=1500,
                       range=0, still=True, when=not recruited(Species.Zudomon) or new_challenger == CH_ZUDOMON, alone=not recruited(Species.Zudomon) or new_challenger == CH_ZUDOMON)


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Zudomon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home (district/cold-store.py).

def challenge_zudomon():
    if new_challenger != CH_ZUDOMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("zudomon.challenge.retry"))
        else:
            say(t("zudomon.challenge.intro1"), t("zudomon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(zudomon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("zudomon.challenge.won"))
                give(Item.PowerIce)
                give(bits=4000)
                narrator.say(t("zudomon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(1500, 2450)
                leave()


@zudomon.on_talk
def talk():
    if recruited(Species.Zudomon):
        challenge_zudomon()
    else:
        say("I have waited in this snow a long time. Hammer or no hammer, let us see what you are made of.")
        if fight(zudomon, escape=False) == "won":
            say("A good fight. I will come to your town.")
            walk_away(-1350, 350, looks=3)
            send_to_city(line="Zudomon joined the city!", species=Species.Zudomon, camera=False)
