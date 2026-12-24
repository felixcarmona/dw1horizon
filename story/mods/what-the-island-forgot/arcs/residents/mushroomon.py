# Mt. Panorama's Spore Area 21 (on the main route): Mushroomon sneezes spores at whoever passes. A fight at the mountain's wild
# strength; its home is the Clinic (city/centar-clinic.py). It stands on the spot the Council circled (the lower left of the
# screen), already facing up and to the right (facing=2560: 2048 is the top of the screen, 3072 the right, see README.md).
from dw import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_MUSHROOMON

area = screen(Screen.mt_panorama_spore_area_21)
mushroomon = area.npc(Species.Mushroomon, at=(-1750, -1050), hp=1200, mp=2000, offense=300, defense=150, speed=120, brain=100, bits=300,
                      range=0, still=True, facing=2560, when=not recruited(Species.Mushroomon) or new_challenger == CH_MUSHROOMON, alone=not recruited(Species.Mushroomon) or new_challenger == CH_MUSHROOMON)


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Mushroomon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home (city/centar-clinic.py).

def challenge_mushroomon():
    if new_challenger != CH_MUSHROOMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("mushroomon.challenge.retry"))
        else:
            say(t("mushroomon.challenge.intro1"), t("mushroomon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(mushroomon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("mushroomon.challenge.won"))
                give(Item.Deluxmushrm)
                give(bits=1500)
                narrator.say(t("mushroomon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(-1250, 300)
                leave()


@mushroomon.on_talk
def talk():
    if recruited(Species.Mushroomon):
        challenge_mushroomon()
    else:
        say("Ah... ah... AH-CHOO!")
        tamer.say("Cough, cough! What is all this dust?")
        say("Spores. Nobody stays on their feet for long around me.")
        if fight(mushroomon, escape=False) == "won":
            say("You're not sick. Interesting. I could learn medicine from you.")
            walk_away(-750, -1050, looks=3)
            send_to_city(line="Mushroomon joined the city!", species=Species.Mushroomon, camera=False)
