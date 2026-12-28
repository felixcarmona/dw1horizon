# The way in: Hookmon waits with his boat at Coela Point once the game is cleared (the slot of the second Agumon there,
# which the Point's script spawns for a fight on touch; its place is his now). The trip is free, every time.
# Post-game only: GAME_CLEARED is the game's own "beaten once" flag. With EXTENDED STORY off the disc plays the original
# story's script copy, which has none of the mods, so he is never there.
from dw import *
from dw.base.coela_point import point
from dw.base.coela_point import slot5
from .state import *

hookmon = take_over(slot5, species=Species.Hookmon, at=(1100, 560), when=trigger(GAME_CLEARED), flees=True, still=True)

@hookmon.on_talk(when=not trigger(ARRIVED), scene=True)
def first_call():
    say("Hey! You there! Are you the one who beat the machine on the mountain?")
    say("Captain Hookmon, of Net Harbor. Best harbour on this sea. Only one, too.")
    say("No fish for a month. Something cuts our nets and sinks our boats.")
    say("I say it's a monster. My crew say I'm mad. Come and see for yourself.")
    if ask(yes="Get in the boat", no="Not now"):
        trigger(ARRIVED).set()
        warp(300, entry=0)
    say("I'll be here. Nothing else to do. No fish!")

@hookmon.on_talk(scene=True)
def next_trip():
    say("Net Harbor? The ride is free. Always.")
    if ask(yes="Get in the boat", no="Not now"):
        warp(300, entry=0)
