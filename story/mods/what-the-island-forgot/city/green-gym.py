# Green Gym 112: the game's residents here who go out as challengers after the ending, and Kotemon's home once recruited.
from dw import *
from dw.text import text
from dw.base.green_gym import gym, kabuterimon, kuwagamon, koromon
from ..state import challenger, new_challenger, CH_KABUTERIMON, CH_KUWAGAMON, CH_KOTEMON, CARD_RIVAL_KOROMON


# Kotemon (Ogre Fortress 130) trains on the grass above the path, under the big dojo sign (the purple circle Panon marked; world
# -1500, 450 = tile 34,45, open ground). It faces the bottom of the screen. It offers a spar as often as asked (100 bits a win).
kotemon = gym.npc(Species.Kotemon, at=(-1500, 450), range=0, still=True, facing=0, bits=100, when=recruited(Species.Kotemon))


@kotemon.on_talk
def talk():
    say("A thousand swings at the Ogre Fortress, and you still beat me.", "So I teach here now, and I wait for a tournament day.")
    if ask(yes="Let's spar", no="Not now"):
        if fight(kotemon) == "won":
            say("Good! Now back to my thousand swings. Come back whenever you want another round.")
        else:
            say("Your guard dropped. Come back stronger.")


# Resident challenges (content/tables/resident-challenges.json): the day one of them is out waiting at its old
# spot, it is not here.
@gym.on_enter(when=engine.game_beaten)
def challenger_out_kabuterimon_kuwagamon_kotemon():
    if challenger == CH_KABUTERIMON:
        kabuterimon.leave()
    if challenger == CH_KUWAGAMON:
        kuwagamon.leave()
    if new_challenger == CH_KOTEMON:
        kotemon.leave()


# Koromon keeps Digmon company once Kotemon is recruited: it leaves the gym and stands in the Stone Yard (district/stone-yard.py),
# where its talk and its card duel go on. Before that it stays here, as in the original game.
@gym.on_enter(when=recruited(Species.Kotemon))
def koromon_to_the_stone_yard():
    koromon.leave()


# Card rival (deck 29, docs/mods/card-duels.md): Koromon, at the Green Gym (the Stone Yard once Kotemon is recruited, district/stone-yard.py). Until it is beaten it offers its duel first; "Not now" goes
# on into its own talk, and pstat 139 (card_duel_result, unsaved) = 4 keeps the offer away until the screen loads again.
@koromon.on_talk(when=pstat(162) != 0 and not trigger(CARD_RIVAL_KOROMON) and pstat(139) != 4)
def card_duel_koromon():
    tamer.say(t("card_duel.offer"))
    if ask(yes=text.s219.sec51.m2.o0, no=text.s219.sec51.m0.o1):
        pstat(138).set(29)
        jump_to_script(219, 52)
    pstat(139).set(4)
    return koromon.talk()


@gym.on_enter(when=pstat(139) == 4)
def card_duel_offer_again():
    pstat(139).set(0)
