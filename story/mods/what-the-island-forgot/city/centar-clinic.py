# The Clinic (213): Mushroomon (Mt. Panorama's Spore Area) sits by the stools, clear of the door (arrival at (1078, 786)).
# Once per game day it gives a mushroom (a roll of 100: 40 3 Digimushroom, 30 5 Digimushroom, 15 2 Happy Mushroom, 10 2 Ice
# Mushroom, 5 1 Deluxe Mushroom); a missed day is lost. A full bag takes nothing and does not use the day.
from dw import *
from dw.base.centar_clinic import clinic, coelamon
from ..state import (challenger, new_challenger, CH_COELAMON, CH_MUSHROOMON,
                     MUSHROOMON_GIFT_DAY_0, MUSHROOMON_GIFT_DAY_1, MUSHROOMON_GIFT_DAY_2, MUSHROOMON_GIFT_DAY_3, MUSHROOMON_GIFT_DAY_4)

mushroomon = clinic.npc(Species.Mushroomon, at=(50, 1150), behaves_like=coelamon, when=recruited(Species.Mushroomon))


TODAY = 88            # scratch: 1 when Mushroomon has given today
LEFT = 89             # scratch: the countdown
SAVED = 87            # scratch: the saved day read back, then counted down with LEFT


def gift_was_today():
    pstat(TODAY).set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    pstat(SAVED).set(0)
    if trigger(MUSHROOMON_GIFT_DAY_0):
        pstat(SAVED).add(1)
    if trigger(MUSHROOMON_GIFT_DAY_1):
        pstat(SAVED).add(2)
    if trigger(MUSHROOMON_GIFT_DAY_2):
        pstat(SAVED).add(4)
    if trigger(MUSHROOMON_GIFT_DAY_3):
        pstat(SAVED).add(8)
    if trigger(MUSHROOMON_GIFT_DAY_4):
        pstat(SAVED).add(16)
    while pstat(LEFT) >= 1:
        if pstat(SAVED) == 0:
            break
        pstat(LEFT).sub(1)
        pstat(SAVED).sub(1)
    if pstat(LEFT) == 0 and pstat(SAVED) == 0:
        pstat(TODAY).set(1)


def mark_given():
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    if pstat(LEFT) >= 16:
        pstat(LEFT).sub(16)
        trigger(MUSHROOMON_GIFT_DAY_4).set()
    else:
        trigger(MUSHROOMON_GIFT_DAY_4).clear()
    if pstat(LEFT) >= 8:
        pstat(LEFT).sub(8)
        trigger(MUSHROOMON_GIFT_DAY_3).set()
    else:
        trigger(MUSHROOMON_GIFT_DAY_3).clear()
    if pstat(LEFT) >= 4:
        pstat(LEFT).sub(4)
        trigger(MUSHROOMON_GIFT_DAY_2).set()
    else:
        trigger(MUSHROOMON_GIFT_DAY_2).clear()
    if pstat(LEFT) >= 2:
        pstat(LEFT).sub(2)
        trigger(MUSHROOMON_GIFT_DAY_1).set()
    else:
        trigger(MUSHROOMON_GIFT_DAY_1).clear()
    if pstat(LEFT) >= 1:
        pstat(LEFT).sub(1)
        trigger(MUSHROOMON_GIFT_DAY_0).set()
    else:
        trigger(MUSHROOMON_GIFT_DAY_0).clear()


@mushroomon.on_talk
def talk():
    gift_was_today()
    if pstat(TODAY) == 1:
        say("Ah-choo! Nothing new has grown yet. Come back tomorrow.")
    else:
        say("Ah-choo! Excuse me. These grew from my spores overnight. Take them.")
        roll = random.roll(100)
        if roll < 40:
            give(Item.Digimushrm, 3)
        elif roll < 70:
            give(Item.Digimushrm, 5)
        elif roll < 85:
            give(Item.Happymushrm, 2)
        elif roll < 95:
            give(Item.IceMushrm, 2)
        else:
            give(Item.Deluxmushrm)
        if engine.item_did_not_fit:
            say("Your bag is full. Make some room first.")
        else:
            mark_given()
            if roll < 40:
                narrator.say("Received 3 {item Item.Digimushrm}.")
            elif roll < 70:
                narrator.say("Received 5 {item Item.Digimushrm}.")
            elif roll < 85:
                narrator.say("Received 2 {item Item.Happymushrm}.")
            elif roll < 95:
                narrator.say("Received 2 {item Item.IceMushrm}.")
            else:
                narrator.say("Received a {item Item.Deluxmushrm}.")


# Resident challenges (content/tables/resident-challenges.json): the day one of them is out waiting at its old
# spot, it is not here.
@clinic.on_enter(when=engine.game_beaten)
def challenger_out_coelamon_mushroomon():
    if challenger == CH_COELAMON:
        coelamon.leave()
    if new_challenger == CH_MUSHROOMON:
        mushroomon.leave()
