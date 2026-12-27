# The Reef (304): ShellNumemon on his rock; Divermon by his broken boat until he leaves for File City, then Submarimon,
# the taxi to the cave. Never all three: the heap holds ShellNumemon and one of the other two.
# The tide: from the gang's fight on, the sea covers the way to the cave until the Plaza's bell rings (the first time the
# tamer is out on the port at 16:00-03:59 after the fight: on entering the Dock, the Plaza or here, or at the cave's
# gate, Divermon or the pools). Then it stays out, whatever the hour, until the party. After the party the clock rules
# it: out from 04:00 to 08:59 and from 16:00 to 20:59, and Submarimon takes the tamer at any hour.
from dw import *
from .state import *

reef = new_screen(304, map="build/net-harbor-maps/screens/REEF01.MAP")

shell = reef.npc(Species.ShellNumemon, at=(-1000, 1200), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0)
diver = reef.npc(Species.Divermon, at=(760, -800), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                 when=not trigger(REEF))
sub = reef.npc(Species.Submarimon, at=(1400, 500), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
               when=trigger(REEF))


def tide():
    if trigger(GANG) and not trigger(LOW_TIDE) and (clock.hour >= 16 or clock.hour < 4):
        sound(0, 15)
        narrator.say("DONG... DONG... The bell in the Plaza.")
        narrator.say("The sea is going out. Wet sand and rock show between the pools.")
        trigger(LOW_TIDE).set()


@reef.on_enter
def reef_enter():
    music(1)
    tide()
    roll = random.roll(99)
    if roll <= 29:
        spawn_item(Item.Digimushrm, at=(-1200, -1000))
    roll = random.roll(99)
    if roll <= 19:
        spawn_item(Item.Digianchovy, at=(-200, 1200))


def high_tide():
    narrator.say("The tide is in. The sea covers the way to the cave.")
    tamer.walk(1150, 150)


# The way to the cave, across the east neck
@reef.on_step(0)
def cave_gate():
    tide()
    if trigger(PEACE):
        if clock.hour >= 21 or clock.hour < 4:
            high_tide()
        elif clock.hour >= 9 and clock.hour < 16:
            high_tide()
    elif not trigger(LOW_TIDE):
        narrator.say("The sea covers the rocks here. There is no way through.")
        tamer.walk(1150, 150)
    elif not trigger(REEF):
        diver.say("Hey! Wait! The water's down! Help me look among the pools first. Please?")
        tamer.walk(1150, 150)


@reef.on_use(1)
def the_hook():
    narrator.say("A hook as big as you, stuck in the rock. A letter is carved on it: H.")


@reef.on_use(2)
def the_pools():
    tide()
    if trigger(PLATE) or trigger(REEF):
        narrator.say("Pools. Crabs. Weed.")
    elif not trigger(LOW_TIDE):
        narrator.say("Pools and rocks. With the tide in you can't see the bottom.")
    else:
        narrator.say("Between the pools something shines: a brass plate. It says SARDINE.")
        trigger(PLATE).set()


@shell.on_talk(scene=True)
def shell_talk():
    say("Hello.")
    say("Yes, I've seen it. It's long. It shines. It goes under the boats and scratches itself.")
    say("No, I haven't told anyone. Nobody asked me.")


@diver.on_talk(when=trigger(PLATE), scene=True)
def diver_joins():
    say("The Sardine! ...It's cleaner than when it floated.")
    say("When she sank I went down after her and stayed a while. There's everything down there.")
    say("As a fisher I'm so-so. As a diver I'm good. I'm going to your city: nobody there goes to the bottom.")
    say("At the Treasure Hunt. Drimogemon digs; I dive.")
    trigger(REEF).set()
    send_to_city(line="Divermon joined File City!", species=Species.Divermon, prosperity=2)


@diver.on_talk(scene=True)
def diver_talk():
    tide()
    if trigger(LOW_TIDE):
        say("The water's down! My plate must be somewhere among the pools. Look for it, would you?")
    else:
        say("My boat is here, broken in two. She was called the Sardine. She had a brass plate on the bow.")
        say("With the tide in you can't see a thing among the pools. Wait for the bell.")


@sub.on_talk(scene=True)
def sub_taxi():
    say("...To the cave? Get on.")
    if ask(yes="Get on", no="Not now"):
        warp(305, entry=0)
