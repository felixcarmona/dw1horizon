# The Shipyard (303): the gang. Gesomon and the Gizamon not found yet; Hookmon is never here, so the heap holds three models.
# Gesomon mends the nets here until Octomon leaves; then he runs the Tavern and the yard stands empty.
from dw import *
from .state import *

yard = new_screen(303, map="build/net-harbor-maps/screens/YARD01.MAP")

# Under the Breakwater's Ebidramon (3800 HP, 650 / 400 / 300) and under 3500 HP, where NORMAL's late-game step starts: a fight of
# three that a partner of about 4500 HP, 500 offense and 400 defense wins with some effort.
gesomon = yard.npc(Species.Gesomon, at=(0, -750), still=True, hp=3500, mp=2000, offense=820, defense=420, speed=500, brain=100, bits=1600, range=0,
                   when=not trigger(OCTO_JOINED))
giz1 = yard.npc(Species.Gizamon, at=(-810, -670), still=True, hp=1100, mp=500, offense=580, defense=320, speed=450, brain=100, bits=500, range=0,
                when=not trigger(GIZ_A_DOWN) and not trigger(GANG))
giz2 = yard.npc(Species.Gizamon, at=(845, -670), still=True, hp=1100, mp=500, offense=580, defense=320, speed=450, brain=100, bits=500, range=0,
                when=not trigger(GIZ_B_OUT) and not trigger(GANG))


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
    gesomon.say("All right! Stop! It was us who cut the nets! All of them! All thirty-three! ...Or thirty-four. I lose count.")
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


@giz1.on_talk(scene=True)
def giz1_talk():
    say("Boss said not to talk to you.")


@giz2.on_talk(scene=True)
def giz2_talk():
    say("Boss said not to talk to you.")
