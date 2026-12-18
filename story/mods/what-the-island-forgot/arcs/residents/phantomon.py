# Grey Lord's Mansion 56, Soulmon's gallery, at night only (the brief's 60 reads no NPC list): Phantomon carries things for
# those who no longer need them. A fight at the Mansion's strength. Its home is the Secret Item Shop (city/secret-item-shop.py).
from dw import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_PHANTOMON

gallery = screen(Screen.grey_lords_mansion_56)
# No Soulmon either while Phantomon waits at night (alone=): the Council's rule for every Horizon recruit.
phantomon = gallery.npc(Species.Phantomon, at=(-500, -400), hp=3400, mp=3600, offense=620, defense=330, speed=130, brain=250, bits=700,
                        range=0, still=True, when=clock.hour >= 20 or recruited(Species.Phantomon), alone=(clock.hour >= 20 and not recruited(Species.Phantomon)) or new_challenger == CH_PHANTOMON)


# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Phantomon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home (city/secret-item-shop.py).
@gallery.on_enter(when=recruited(Species.Phantomon))
def challenge_away_phantomon():
    if not engine.game_beaten or new_challenger != CH_PHANTOMON:
        phantomon.leave()


def challenge_phantomon():
    if new_challenger != CH_PHANTOMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("phantomon.challenge.retry"))
        else:
            say(t("phantomon.challenge.intro1"), t("phantomon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(phantomon, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("phantomon.challenge.won"))
                give(Item.EnemyRepel)
                give(bits=4000)
                narrator.say(t("phantomon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(1150, 650)
                leave()


@phantomon.on_talk
def talk():
    if recruited(Species.Phantomon):
        challenge_phantomon()
    else:
        say("I carry things for those who no longer need them.")
        if fight(phantomon, escape=False) == "won":
            say("Your name stays on my list a little longer. Do you have a shop for me?")
            walk_away(850, -150, looks=3)
            send_to_city(line="Phantomon joined the city!", species=Species.Phantomon, camera=False)
