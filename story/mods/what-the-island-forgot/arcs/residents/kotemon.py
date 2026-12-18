# Ogre Fortress 130, the secret room behind the fortress (the Council moved Kotemon here from the gate yard, 2026-12): Kotemon
# trains alone. The room is only reached once the fortress has fallen (the way in, script 46's step 0, needs ogre_fortress_cleared),
# has no wild Digimon of its own, and its MAP_ENTRIES flag reads its NPC list (content/screens/130-ogre04.json, reads_digimon).
# A fight at the fortress's strength, with no running away. Its home is the Arena lobby (city/arena-lobby.py).
# Kotemon's home is the Arena lobby by day until the ending (city/arena-lobby.py); the lobby after the ending (screen 223) has
# no heap for it, so from then on it trains here in the secret room every day, and on a tournament day it is the challenger.
from dw import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_KOTEMON

yard = screen(Screen.ogre_fortress_130)
kotemon = yard.npc(Species.Kotemon, at=(-650, -2250), hp=2400, mp=1600, offense=480, defense=260, speed=120, brain=120, bits=300,
                   range=0, still=True, when=ogre_fortress_cleared, alone=not recruited(Species.Kotemon) or new_challenger == CH_KOTEMON)


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Kotemon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it only trains here (no fight: a spar here would pay the
# challenge's bits every time). Before the ending its home is the lobby, so it is not here.
@yard.on_enter(when=recruited(Species.Kotemon))
def challenge_away_kotemon():
    if not engine.game_beaten:
        kotemon.leave()


def challenge_kotemon():
    if new_challenger != CH_KOTEMON:
        say("The Arena lobby is too crowded now, so I train here in the secret room.", "Come back on a tournament day for a real fight.")
    else:
        if new_challenge_tried:
            say(t("kotemon.challenge.retry"))
        else:
            say(t("kotemon.challenge.intro1"), t("kotemon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(kotemon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("kotemon.challenge.won"))
                give(Item.MuscleYam)
                give(bits=1500)
                narrator.say(t("kotemon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(-100, -3350)
                leave()


@kotemon.on_talk
def talk():
    if recruited(Species.Kotemon):
        challenge_kotemon()
    else:
        say("One more thousand swings.")
        if fight(kotemon, escape=False) != "won":
            return                    # a lost battle wakes the tamer in Jijimon's house: Kotemon goes on swinging
        say("Teach me? No, I'll teach you. Where's the Arena?")
        walk_away(-100, -3350, looks=3)
        send_to_city(line="Kotemon joined the city!", species=Species.Kotemon, camera=False)
