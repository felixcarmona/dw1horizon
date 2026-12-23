# 361, the Scrap Office: Wizardmon, from the Grey Lord's Mansion, reads Datamon's files aloud.
# Pumpkinmon, from the Toy Mansion's nights, gives one hot vegetable once per game day (a roll of 100: 16 each Muscle Yam,
# Calm Berry, Power Fruit, Power Ice, Speed Leaf and Sage Fruit, 4 Deluxe Mushroom); a missed day is lost. A full bag
# takes nothing and does not use the day: he asks again, and the day stays open. Trick or Treat: either
# answer, then half of the days there is no treat (that uses the day).
from dw import *
from ..state import new_challenger, CH_WIZARDMON, CH_PUMPKINMON, PUMPKINMON_GIFT_DAY_0, PUMPKINMON_GIFT_DAY_1, PUMPKINMON_GIFT_DAY_2, PUMPKINMON_GIFT_DAY_3, PUMPKINMON_GIFT_DAY_4

scrap_office = new_screen(361, map="build/what-the-island-forgot-maps/screens/BARR05.MAP")
wizardmon = scrap_office.npc(Species.Wizardmon, at=(0, -250), range=0, when=recruited(Species.Wizardmon))
pumpkinmon = scrap_office.npc(Species.Pumpkinmon, at=(450, -650), range=0, when=recruited(Species.Pumpkinmon))


# Resident challenges (content/tables/resident-challenges.json): the day it is out waiting at its old spot, it is not here.
@scrap_office.on_enter
def challenger_out():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_WIZARDMON:
        wizardmon.leave()
    if new_challenger == CH_PUMPKINMON:
        pumpkinmon.leave()


@wizardmon.on_talk
def talk():
    say("Datamon files what is lost, and I read the files aloud.", "In the Mansion the pages went blank. Here the words stay.")


TODAY = 88            # scratch: 1 when Pumpkinmon has given today
LEFT = 89             # scratch: the countdown
CHOSE = 86            # scratch: 1 when the tamer answered Trick
SAVED = 87            # scratch: the saved day read back, then counted down with LEFT


def gift_was_today():
    pstat(TODAY).set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    pstat(SAVED).set(0)
    if trigger(PUMPKINMON_GIFT_DAY_0):
        pstat(SAVED).add(1)
    if trigger(PUMPKINMON_GIFT_DAY_1):
        pstat(SAVED).add(2)
    if trigger(PUMPKINMON_GIFT_DAY_2):
        pstat(SAVED).add(4)
    if trigger(PUMPKINMON_GIFT_DAY_3):
        pstat(SAVED).add(8)
    if trigger(PUMPKINMON_GIFT_DAY_4):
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
        trigger(PUMPKINMON_GIFT_DAY_4).set()
    else:
        trigger(PUMPKINMON_GIFT_DAY_4).clear()
    if pstat(LEFT) >= 8:
        pstat(LEFT).sub(8)
        trigger(PUMPKINMON_GIFT_DAY_3).set()
    else:
        trigger(PUMPKINMON_GIFT_DAY_3).clear()
    if pstat(LEFT) >= 4:
        pstat(LEFT).sub(4)
        trigger(PUMPKINMON_GIFT_DAY_2).set()
    else:
        trigger(PUMPKINMON_GIFT_DAY_2).clear()
    if pstat(LEFT) >= 2:
        pstat(LEFT).sub(2)
        trigger(PUMPKINMON_GIFT_DAY_1).set()
    else:
        trigger(PUMPKINMON_GIFT_DAY_1).clear()
    if pstat(LEFT) >= 1:
        pstat(LEFT).sub(1)
        trigger(PUMPKINMON_GIFT_DAY_0).set()
    else:
        trigger(PUMPKINMON_GIFT_DAY_0).clear()


def give_treat(roll: int):
    if roll < 16:
        give(Item.MuscleYam)
    elif roll < 32:
        give(Item.CalmBerry)
    elif roll < 48:
        give(Item.PowerFruit)
    elif roll < 64:
        give(Item.PowerIce)
    elif roll < 80:
        give(Item.SpeedLeaf)
    elif roll < 96:
        give(Item.SageFruit)
    else:
        give(Item.Deluxmushrm)


@pumpkinmon.on_talk
def talk():
    gift_was_today()
    if pstat(TODAY) == 1:
        say("One Trick or Treat a day, or it's not fair. Try again tomorrow.")
        return
    while True:                              # a full bag: his line, then the question again, the day not used
        say("Trick or Treat?")
        pstat(CHOSE).set(0)
        match choose(a="Trick", b="Treat"):      # the odds are the same for both: half of the days there is a treat
            case "a":
                pstat(CHOSE).set(1)
            case "b":
                pass
            case _:                              # the cancel button leaves: the day is not used
                return
        if random.roll(100) >= 50:
            mark_given()
            if pstat(CHOSE) == 1:
                say("Too bad you don't want a Treat")
            else:
                say("Trick! No item for you today")
            return
        roll = random.roll(100)
        give_treat(roll)
        if not engine.item_did_not_fit:
            break
        say("Your bag is full, come try again when you have the space")
    if pstat(CHOSE) == 1:
        say("It was a Trick! Here is your Treat")
    else:
        say("Here is your Treat")
    mark_given()
    if roll < 16:
        narrator.say("Received a {item Item.MuscleYam}.")
    elif roll < 32:
        narrator.say("Received a {item Item.CalmBerry}.")
    elif roll < 48:
        narrator.say("Received a {item Item.PowerFruit}.")
    elif roll < 64:
        narrator.say("Received a {item Item.PowerIce}.")
    elif roll < 80:
        narrator.say("Received a {item Item.SpeedLeaf}.")
    elif roll < 96:
        narrator.say("Received a {item Item.SageFruit}.")
    else:
        narrator.say("Received a {item Item.Deluxmushrm}.")
