# The Shipyard (303): the gang. Gesomon and the Gizamon not found yet; Hookmon is never here, so the heap holds three models.
# Gesomon mends the nets here until Octomon leaves; then he runs the Tavern. After the gang's fight both Gizamon work here.
from dw import *
from .state import *

yard = new_screen(303, map="build/net-harbor-maps/screens/YARD01.MAP")

# A fight of three for a partner of about 800 in every stat and 8000 HP: won about 9 times in 10, losing about half the HP.
# Gesomon stays at 3500 HP: above it NORMAL's late-game step lifts an enemy's HP by a quarter. Bits about 450 per 1000 HP.
# Measured with live fights, see the README.
gesomon = yard.npc(Species.Gesomon, at=(0, -750), still=True, hp=3500, mp=2000, offense=1000, defense=470, speed=540, brain=100, bits=1600, range=0,
                   when=not trigger(OCTO_JOINED))
giz1 = yard.npc(Species.Gizamon, at=(-810, -670), still=True, hp=1300, mp=500, offense=690, defense=350, speed=470, brain=100, bits=570, range=0,
                when=not trigger(GIZ_A_DOWN) or trigger(GANG))
giz2 = yard.npc(Species.Gizamon, at=(845, -670), still=True, hp=1300, mp=500, offense=690, defense=350, speed=470, brain=100, bits=570, range=0,
                when=not trigger(GIZ_B_OUT) or trigger(GANG))


# The gate is shut until the thieves have run; then a chest waits in the corner.
@yard.on_enter
def yard_enter():
    music(22)
    if not trigger(CHASE):
        narrator.say("The gate is shut. A sign says: NO ENTRY. THE CAPTAIN.")
        warp(301, entry=2)
    else:
        spawn_chest(Item.DoubleFlop, at=(-1450, -250), opened=trigger(CHEST_YARD))


def gang_beaten():
    camera.on(gesomon, speed=20)
    camera.arrived()
    tamer.face(gesomon)
    gesomon.say("All right! Stop! It was us who cut the nets! All of them!")
    gesomon.say("All thirty-three! ...Or thirty-four. I lose count.")
    gesomon.say("But not the boats. Have you seen me? How would I sink a boat?")
    gesomon.say("It's the reef. It grinds its teeth. Listen! When the bell rings, the water goes down.")
    gesomon.say("At the end of the reef a passage opens. We don't go past the rocks. You go, you're so brave.")
    camera.on(tamer, speed=20)
    camera.arrived()
    trigger(GANG).set()


@gesomon.on_talk(when=not trigger(GANG), scene=True)
def the_gang():
    say("Well, well. A visitor.")
    say("Quick version. This port fishes. We collect. It's teamwork.")
    say("The trouble is, the team doesn't know.")
    if not trigger(GIZ_A_DOWN) and not trigger(GIZ_B_OUT):
        say("Boys. Show them the door.")
        if fight(gesomon, giz1, giz2, escape=False) == "won":
            gang_beaten()
    elif not trigger(GIZ_A_DOWN):
        say("...Where's your brother? Never mind. Show them the door.")
        if fight(gesomon, giz1, escape=False) == "won":
            gang_beaten()
    elif not trigger(GIZ_B_OUT):
        say("...Where's your brother? Never mind. Show them the door.")
        if fight(gesomon, giz2, escape=False) == "won":
            gang_beaten()
    else:
        say("Boys! ...Boys?")
        say("Well. I have ten arms. You don't.")
        if fight(gesomon, escape=False) == "won":
            gang_beaten()


@gesomon.on_talk(scene=True)
def gesomon_after():
    say("The nets don't mend themselves. I know, I know.")


@giz1.on_talk(when=trigger(GANG), scene=True)
def giz1_sweeping():
    say("I'm here. See? Not hiding. Sweeping.")


@giz1.on_talk(scene=True)
def giz1_talk():
    say("Boss said not to talk to you.")


@giz2.on_talk(when=trigger(GANG), scene=True)
def giz2_carrying():
    say("Thirty-four nets. Boss cut them, we carry them.")


@giz2.on_talk(scene=True)
def giz2_talk():
    say("Boss said not to talk to you.")
