# The Arena lobby after the ending (223): Crabmon keeps the Pier's records board beside the trophy tables, once he has
# joined File City (JOINED; until then he stands on the Dock, dock.py). The sizes are the Pier records the fishing keeps
# (saved): routine fish_record puts the record of one kind, in cm, in the engine's argument (pstat 254), and a line prints
# it with {pstat 254}. Kinds: 0 sardine, 1 mackerel, 2 tuna, 3 puffer, 4 marlin, 5 squid. A fish never caught on the Pier
# has no record (0): it is not written and pays nothing. Each kind pays once; all six give the Coral charm.
# Room on the heap: here his model keeps only what an NPC who talks uses (NPC_TALK_ONLY in npc_anim_trim.c drops its
# battle and technique animations on this screen), so he fits beside Greymon, Airdramon, VirusGreymon and Hagurumon.
# At (750, -1100), between the trophy tables and Airdramon, every entry still reaches every other (tamer radius 100 and a
# large partner's 250, tools/maps/reach.py).
from dw import *
from dw.names import *
from dw.base.arena_lobby_223 import lobby_223
from .state import *

crabmon = lobby_223.npc(Species.Crabmon, at=(750, -1100), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100,
                        bits=0, range=0, when=trigger(JOINED))


def no_record():
    say("Hm. That one isn't from the pier. Only pier fish go on the board.")


def crab_board():
    say("The board is up! Biggest fish of the pier, written down. Show me one.")
    if ask(yes="Show a fish", no="Not now"):
        pick = pick_item()
        if pick == Item.Digisardine:
            call(Routine.fish_record, arg=0)
            if pstat(254) == 0:
                no_record()
            else:
                say("Digisardine. Your best: {pstat 254} cm. Written down!")
                if not trigger(PRIZE_SARDINE):
                    trigger(PRIZE_SARDINE).set()
                    give(bits=500)
                    narrator.say("Received 500 bits.")
        elif pick == Item.Digimackerel:
            call(Routine.fish_record, arg=1)
            if pstat(254) == 0:
                no_record()
            else:
                say("Digimackerel. Your best: {pstat 254} cm. Written down!")
                if not trigger(PRIZE_MACKEREL):
                    trigger(PRIZE_MACKEREL).set()
                    give(bits=1000)
                    narrator.say("Received 1000 bits.")
        elif pick == Item.Digituna:
            call(Routine.fish_record, arg=2)
            if pstat(254) == 0:
                no_record()
            else:
                say("A Digituna! Your best: {pstat 254} cm. Now that's a fish!")
                if not trigger(PRIZE_TUNA):
                    trigger(PRIZE_TUNA).set()
                    give(bits=2000)
                    narrator.say("Received 2000 bits.")
        elif pick == Item.Digipuffer:
            call(Routine.fish_record, arg=3)
            if pstat(254) == 0:
                no_record()
            else:
                say("Digipuffer. Your best: {pstat 254} cm. Don't squeeze it.")
                if not trigger(PRIZE_PUFFER):
                    trigger(PRIZE_PUFFER).set()
                    give(bits=1000)
                    narrator.say("Received 1000 bits.")
        elif pick == Item.Digisquid:
            call(Routine.fish_record, arg=5)
            if pstat(254) == 0:
                no_record()
            else:
                say("Digisquid. Your best: {pstat 254} cm. A night catch!")
                if not trigger(PRIZE_SQUID):
                    trigger(PRIZE_SQUID).set()
                    give(bits=1000)
                    narrator.say("Received 1000 bits.")
        elif pick == Item.Digimarlin:
            call(Routine.fish_record, arg=4)
            if pstat(254) == 0:
                no_record()
            else:
                say("A DIGIMARLIN! Your best: {pstat 254} cm! My claws are shaking!")
                if not trigger(PRIZE_MARLIN):
                    trigger(PRIZE_MARLIN).set()
                    give(bits=3000)
                    narrator.say("Received 3000 bits.")
        elif pick is Picked.EMPTY or pick is Picked.CANCELLED:
            pass
        else:
            say("That's not a sea fish. The board is for the sea.")
        if trigger(PRIZE_SARDINE) and trigger(PRIZE_MACKEREL) and trigger(PRIZE_TUNA) and trigger(PRIZE_PUFFER) \
                and trigger(PRIZE_SQUID) and trigger(PRIZE_MARLIN) and not trigger(PRIZE_CHARM):
            say("All six sea records on the board! This is for you.")
            trigger(PRIZE_CHARM).set()
            give(Item.CoralCharm)
            narrator.say("You received a {item Item.CoralCharm}.")


@crabmon.on_talk(scene=True)
def board():
    crab_board()
