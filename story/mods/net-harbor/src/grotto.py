# The Deep Grotto (306): the pool, the boss, the anchor. MetalSeadramon is two NPCs of one model: the full sheet (slot 0)
# and the one a Digituna weakens (slot 1). Both stand only so that their sheets load; on entering they are gone, and a
# sea fish thrown into the pool brings one of them up. Hookmon (slot 2) loads with them, gone too, and comes in for the last scene.
# A lost fight leaves everything as it was: the pool calls him again. Once beaten he lies on the shore (slot 0) until the
# anchor is out; then the scene ends in the Plaza.
from dw import *
from .state import *

grotto = new_screen(306, map="build/net-harbor-maps/screens/GROT01.MAP")

# The boss: 6000 HP, 900 / 700 / 800; on NORMAL the late-game step lifts its HP to about 8500. With a Digituna in him he
# starts at 3750 (about 3900 on NORMAL), hits softer (Offense 800) and pays less. Measured with live fights, see the README.
boss = grotto.npc(Species.MetalSeadramon, at=(820, 420), slot=0, still=True, hp=6000, mp=9000, offense=900, defense=700, speed=800, brain=800,
                  bits=2700, range=0, autotalk=False)
weak = grotto.npc(Species.MetalSeadramon, at=(820, 420), slot=1, still=True, hp=3750, mp=9000, offense=800, defense=700, speed=800, brain=800,
                  bits=1700, range=0, when=not trigger(BOSS_WON))
hookmon = grotto.npc(Species.Hookmon, at=(-1050, -350), slot=2, still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100,
                     bits=0, range=0, when=not trigger(ANCHOR))


@grotto.on_enter
def grotto_enter():
    music(26)
    trigger(TREMOR).set()                           # the Gallery's tremor line is for the way in; a way back through it stays quiet
    if not trigger(BOSS_WON):
        boss.leave()
        weak.leave()
    else:
        spawn(Species.MetalSeadramon, slot=0)       # placed again so that it talks on CIRCLE only (a placed NPC talks on touch)
    if not trigger(ANCHOR):
        hookmon.leave()


def rises():
    narrator.say("Plop. Bubbles.")
    wait(1000)
    narrator.say("The water rises.")


def wakes():
    camera.on(boss, speed=20)
    camera.arrived()
    boss.say("...Another one.")
    boss.say("They come. They throw their spikes. They go. They come. They throw their spikes.")
    boss.say("I haven't slept right through in years. You're not leaving.")


# After the win: the anchor (here, and at every talk until it is out)
def the_anchor():
    narrator.say("Hooks are stuck between its plates. Dozens. And under the fin, sunk halfway in, a whole anchor.")
    if ask(yes="Pull out the anchor", no="Step aside"):
        narrator.say("You pull...")
        wait(1000)
        sound(0, 7)
        narrator.say("It's out!")
        boss.say("...Ah.")
        boss.say("That's been there since a storm. Someone very stubborn pulled on me. I pulled harder.")
        boss.say("It itched. I scratched on whatever floated up there. I didn't know they were boats.")
        boss.say("...Well. I did know. But it itched a lot.")
        trigger(ANCHOR).set()
        spawn(Species.Hookmon, slot=2)
        camera.to(560, 380)                 # between where he stops and the boss: both in sight, clear of the text box
        hookmon.walk(320, 0, wait=False)            # to the pool's shore beside the boat
        hookmon.say("I followed you! I wasn't going to let you take all the glo...!")
        hookmon.arrived()
        camera.arrived()
        hookmon.say("FATTY!")
        boss.say("That was yours? You threw it.")
        hookmon.say("...")
        boss.say("Take the spikes off the reef. Fish with nets, away from the rocks.")
        boss.say("And I'll drive the fish into the bay for you. I've plenty.")
        hookmon.say("Deal! Tonight we eat at the Tavern! You won't fit, but we'll save you some.")
        warp(301, entry=1)
    else:
        boss.say("...Lovely.")


def beaten():
    trigger(BOSS_WON).set()
    camera.on(boss, speed=20)
    camera.arrived()
    boss.say("...All right. You win. Can I sleep now?")
    the_anchor()


def tuna():
    take(Item.Digituna)
    rises()
    spawn(Species.MetalSeadramon, slot=1)
    camera.on(weak, speed=20)
    camera.arrived()
    weak.say("...Tuna. I ate it so fast it disagreed with me.")
    weak.say("...Another one.")
    weak.say("They come. They throw their spikes. They go. They come. They throw their spikes.")
    weak.say("I haven't slept right through in years. You're not leaving.")
    if fight(weak, escape=False) == "won":
        weak.leave()
        spawn(Species.MetalSeadramon, slot=0)
        beaten()


def sea_fish():
    # the cheapest sea fish the tamer has goes in (the Digituna has its own choice)
    if has(Item.Digisardine):
        take(Item.Digisardine)
    elif has(Item.Digimackerel):
        take(Item.Digimackerel)
    elif has(Item.Digisquid):
        take(Item.Digisquid)
    elif has(Item.Digieel):
        take(Item.Digieel)
    else:
        take(Item.Digimarlin)
    rises()
    spawn(Species.MetalSeadramon, slot=0)
    wakes()
    if fight(boss, escape=False) == "won":
        beaten()


# The item menu does not open from a use tile (it hangs after the choice), so the pool offers what the bag holds instead.
@grotto.on_use(1, when=not trigger(BOSS_WON))
def the_pool():
    narrator.say("The pool is still. Nothing moves.")
    if has(Item.Digituna) and (has(Item.Digisardine) or has(Item.Digimackerel) or has(Item.Digisquid) or has(Item.Digieel) or has(Item.Digimarlin)):
        match narrator.choose(t="Throw in the Digituna", f="Throw in another sea fish", w="Wait"):
            case "t":
                tuna()
            case "f":
                sea_fish()
    elif has(Item.Digituna):
        if narrator.ask(yes="Throw in the Digituna", no="Wait"):
            tuna()
    elif has(Item.Digisardine) or has(Item.Digimackerel) or has(Item.Digisquid) or has(Item.Digieel) or has(Item.Digimarlin):
        if narrator.ask(yes="Throw in a sea fish", no="Wait"):
            sea_fish()
    else:
        narrator.say("Something big sleeps down there. A sea fish might wake it.")


@boss.on_talk(when=trigger(BOSS_WON) and not trigger(ANCHOR), scene=True)
def boss_anchor():
    the_anchor()


@boss.on_talk(scene=True)
def boss_after():
    say("I slept two days straight. I didn't know you could.")
