# The Treasure Hunt (209, Drimogemon's dig): Divermon lives here once he has joined File City (REEF; until then he waits by
# his broken boat on the Reef, reef.py). Drimogemon digs the ground; Divermon dives the sea: the same price and the same
# wait as Drimogemon's normal plan (2000 bits, back the next day), and a find from the sea. The table (per 100):
#   40 a fish (Digisardine or Digimackerel), 25 MP Floppy or Med. recovery, 15 Bandage, Medicine or Port. potty,
#   10 Digituna, 7 Restore, 3 a rare one (Red Shell, Hard Scale, Waterbottle or a Coral charm).
# What it gives is worth less than it costs (tools/economy_audit.py, 'Sea expedition'). Drimogemon's and Gabumon's
# services are untouched; the two plans run side by side.
# Room on the heap: here his model keeps only what an NPC who talks uses (NPC_TALK_ONLY in npc_anim_trim.c). At
# (-600, -200), on the west floor, the entry still reaches the whole cave and Gabumon (tools/maps/reach.py, radius 100 and 250).
from dw import *
from dw.names import *
from dw.base.treasure_hunt import hunt
from .state import *

divermon = hunt.npc(Species.Divermon, at=(-600, -200), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100,
                    bits=0, range=0, when=trigger(REEF))


# The original engine cannot compare the clock with a saved number, and the saved counters are all taken, so the day he
# set out is kept in five triggers (DIVE_DAY1-16, binary) and counted down against today's (as the island's weather visitors
# do): scratch pstats, set before each use.
SAME = 88             # scratch: 1 when today is the day he set out
LEFT = 89             # scratch: today's day, counted down
SAVED = 87            # scratch: the saved day, counted down with LEFT


def keep_today():
    pstat(LEFT).set(clock.day)
    if pstat(LEFT) >= 16:
        trigger(DIVE_DAY16).set()
        pstat(LEFT).sub(16)
    else:
        trigger(DIVE_DAY16).clear()
    if pstat(LEFT) >= 8:
        trigger(DIVE_DAY8).set()
        pstat(LEFT).sub(8)
    else:
        trigger(DIVE_DAY8).clear()
    if pstat(LEFT) >= 4:
        trigger(DIVE_DAY4).set()
        pstat(LEFT).sub(4)
    else:
        trigger(DIVE_DAY4).clear()
    if pstat(LEFT) >= 2:
        trigger(DIVE_DAY2).set()
        pstat(LEFT).sub(2)
    else:
        trigger(DIVE_DAY2).clear()
    if pstat(LEFT) >= 1:
        trigger(DIVE_DAY1).set()
    else:
        trigger(DIVE_DAY1).clear()


def set_out_today():
    pstat(SAVED).set(0)
    if trigger(DIVE_DAY16):
        pstat(SAVED).add(16)
    if trigger(DIVE_DAY8):
        pstat(SAVED).add(8)
    if trigger(DIVE_DAY4):
        pstat(SAVED).add(4)
    if trigger(DIVE_DAY2):
        pstat(SAVED).add(2)
    if trigger(DIVE_DAY1):
        pstat(SAVED).add(1)
    pstat(SAME).set(0)
    pstat(LEFT).set(clock.day)
    while pstat(LEFT) >= 1:
        if pstat(SAVED) == 0:
            break
        pstat(LEFT).sub(1)
        pstat(SAVED).sub(1)
    if pstat(LEFT) == 0 and pstat(SAVED) == 0:
        pstat(SAME).set(1)


def sea_find():
    roll = random.roll(99)
    if roll <= 19:
        give(Item.Digisardine)
        narrator.say("You received a {item Item.Digisardine}.")
    elif roll <= 39:
        give(Item.Digimackerel)
        narrator.say("You received a {item Item.Digimackerel}.")
    elif roll <= 51:
        give(Item.MPFloppy)
        narrator.say("You received an {item Item.MPFloppy}.")
    elif roll <= 64:
        give(Item.MedRecovery)
        narrator.say("You received a {item Item.MedRecovery}.")
    elif roll <= 69:
        give(Item.Bandage)
        narrator.say("You received a {item Item.Bandage}.")
    elif roll <= 74:
        give(Item.Medicine)
        narrator.say("You received a {item Item.Medicine}.")
    elif roll <= 79:
        give(Item.PortPotty)
        narrator.say("You received a {item Item.PortPotty}.")
    elif roll <= 89:
        give(Item.Digituna)
        narrator.say("You received a {item Item.Digituna}.")
    elif roll <= 96:
        give(Item.Restore)
        narrator.say("You received a {item Item.Restore}.")
    else:
        say("Look at this! Something rare from the deep.")
        roll = random.roll(3)
        if roll == 0:
            give(Item.RedShell)
            narrator.say("You received a {item Item.RedShell}.")
        elif roll == 1:
            give(Item.HardScale)
            narrator.say("You received a {item Item.HardScale}.")
        elif roll == 2:
            give(Item.Waterbottle)
            narrator.say("You received a {item Item.Waterbottle}.")
        else:
            give(Item.CoralCharm)
            narrator.say("You received a {item Item.CoralCharm}.")


@divermon.on_talk(scene=True)
def expedition():
    if trigger(DIVE_OUT):
        set_out_today()
        if pstat(SAME) == 1:
            say("The sea takes its time. Come back tomorrow, the find will be here.")
        else:
            trigger(DIVE_OUT).clear()
            say("Back from the deep! Here is what the sea gave me.")
            sea_find()
    else:
        say("Drimogemon digs, I dive! A sea expedition: 2000 bits, back tomorrow with whatever the sea gives.")
        if ask(yes="Send him, 2000 bits", no="Not now"):
            if bits < 2000:
                say("Diving gear isn't free. 2000 bits, please.")
            else:
                take(bits=2000)
                trigger(DIVE_OUT).set()
                keep_today()
                say("Off I go! See you tomorrow.")
        else:
            say("The sea will wait.")
