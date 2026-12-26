# The Arena lobby after the ending (223): Crabmon and the fishing records board, once he has joined File City (dock.py).
# The board in its simplest honest form: the tamer shows a sea fish, it pays its prize once. (Centimetres and the lake's fish are not read:
# the game's scripts have no way to read the fishing records yet.)
from dw import *
from dw.base.arena_lobby_223 import lobby_223 as lobby, greymon
from .state import *

crabmon = lobby.npc(Species.Crabmon, at=(950, 50), behaves_like=greymon, when=trigger(JOINED))


@crabmon.on_talk(scene=True)
def board():
    say("The board is up! Biggest fish, written down. Show me one and I'll write it in.")
    if ask(yes="Show a fish", no="Not now"):
        pick = pick_item()
        if pick == Item.Digisardine:
            say("A Digisardine. A fine one. Written down!")
            if not trigger(PRIZE_SARDINE):
                trigger(PRIZE_SARDINE).set()
                give(bits=500)
                narrator.say("Received 500 bits.")
        elif pick == Item.Digimackerel:
            say("A Digimackerel. Written down! Records are records.")
            if not trigger(PRIZE_MACKEREL):
                trigger(PRIZE_MACKEREL).set()
                give(bits=1000)
                narrator.say("Received 1000 bits.")
        elif pick == Item.Digituna:
            say("A Digituna! Now that's a fish. Written down!")
            if not trigger(PRIZE_TUNA):
                trigger(PRIZE_TUNA).set()
                give(bits=2000)
                narrator.say("Received 2000 bits.")
        elif pick is Picked.EMPTY or pick is Picked.CANCELLED:
            pass
        else:
            say("That's not on the board.")
        if trigger(PRIZE_SARDINE) and trigger(PRIZE_MACKEREL) and trigger(PRIZE_TUNA) and not trigger(PRIZE_CHARM):
            say("All three sea records on the board! This is for you.")
            trigger(PRIZE_CHARM).set()
            give(Item.CoralCharm)
            narrator.say("You received a {item Item.CoralCharm}.")
