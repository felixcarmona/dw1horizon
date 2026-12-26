# The Shipyard (303): the gang. Gesomon and the Gizamon not found yet; Hookmon is never here, so the heap holds three models.
from dw import *
from .state import *

yard = new_screen(303, map="build/net-harbor-maps/screens/YARD01.MAP")

gesomon = yard.npc(Species.Gesomon, at=(0, 600), still=True, hp=5000, mp=2000, offense=700, defense=550, speed=700, brain=100, bits=1500, range=0)
giz1 = yard.npc(Species.Gizamon, at=(-750, 650), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=300, range=0,
                when=not trigger(GIZ_A_DOWN) and not trigger(GANG))
giz2 = yard.npc(Species.Gizamon, at=(650, 650), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=300, range=0,
                when=not trigger(GIZ_B_OUT) and not trigger(GANG))


# The gate is shut until the thieves have run.
@yard.on_enter(when=not trigger(CHASE))
def gate_shut():
    narrator.say("The gate is shut. A sign says: NO ENTRY. THE CAPTAIN.")
    warp(301, entry=2)


def gang_beaten():
    gesomon.say("All right! Stop! It was us who cut the nets! All of them! All thirty-three! ...Or thirty-four. I lose count.")
    gesomon.say("But not the boats. Have you seen me? How would I sink a boat?")
    gesomon.say("It's the reef. It grinds its teeth. Listen! When the bell rings, the water goes down.")
    gesomon.say("At the end of the reef a passage opens. We don't go past the rocks. You go, you're so brave.")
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


@giz1.on_talk(scene=True)
def giz1_talk():
    say("Boss said not to talk to you.")


@giz2.on_talk(scene=True)
def giz2_talk():
    say("Boss said not to talk to you.")
