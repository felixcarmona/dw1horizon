# The Plaza (301): the hub. Gomamon and Syakomon by day; from the thieves' flight on, Otamamon and Gizamon B hide here.
# After the gang Otamamon carries the fish boxes by the market stand; after the party Syakomon sells again.
from dw import *
from .state import *

plaza = new_screen(301, map="build/net-harbor-maps/screens/PLAZ01.MAP")

gomamon = plaza.npc(Species.Gomamon, at=(-900, -300), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                    when=not trigger(CHASE) or trigger(GANG))
syakomon = plaza.npc(Species.Syakomon, at=(900, -300), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                     when=not trigger(CHASE) or trigger(GANG))
# Otamamon hides under the scale, Gizamon B behind the bell: from the flight on they are here (and stay, found or not)
otamamon = plaza.npc(Species.Otamamon, at=(-1770, -930), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=0, range=0,
                     when=trigger(CHASE) and not trigger(GANG))
giz_b = plaza.npc(Species.Gizamon, at=(1940, -1080), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=0, range=0,
                  when=trigger(CHASE) and not trigger(GANG))
# after the gang: Otamamon works at the market stand (its own slot; the copy under the scale keeps its own presence)
porter = plaza.npc(Species.Otamamon, at=(-700, -850), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=0, range=0,
                   when=trigger(GANG))


@gomamon.on_talk(when=trigger(PEACE), scene=True)
def gomamon_peace():
    say("Nobody drops hooks down there any more.")
    say("Well, a thousand are still stuck in him. But no new ones. Heh.")


@gomamon.on_talk(scene=True)
def gomamon_talk():
    say("Did the Captain bring you? Then he told you about the monster. Heh.")
    say("If I were you I'd look under the water, not over it.")


@syakomon.on_talk(when=trigger(PEACE), scene=True)
def syakomon_shop():
    say("...Today I'm selling. Thank you.")
    shop(Item.Meat, Item.SmRecovery, Item.MedRecovery, Item.MPFloppy, Item.Bandage, Item.PortPotty)


@syakomon.on_talk(when=trigger(GANG), scene=True)
def syakomon_after_gang():
    say("...I'm not selling. There's nothing to sell.")


@syakomon.on_talk(scene=True)
def syakomon_talk():
    say("...I'm not selling. There's nothing to sell.")
    say("...At dawn I hear laughing from the shipyard. The Captain says nobody's there.")


@otamamon.on_talk(when=not trigger(OTAMAMON_OUT), scene=True)
def otamamon_hiding():
    narrator.say("Someone is crying under the scale.")
    if ask(yes="Give food", no="Leave it"):
        pick = pick_item(food=True)
        if pick is Picked.EMPTY or pick is Picked.CANCELLED:
            narrator.say("You have nothing to give.")
        else:
            take_picked()
            narrator.say("Otamamon pokes out its snout and eats it.")
            otamamon.say("Thanks! ...No, wait! Don't eat me! I only hold things!")
            otamamon.say("The boss is in the shipyard! I didn't say anything!")
            trigger(OTAMAMON_OUT).set()
            give_bait_back()


@otamamon.on_talk(scene=True)
def otamamon_out():
    say("I only held the net. The boss is in the shipyard.")
    give_bait_back()


@porter.on_talk(when=trigger(PEACE), scene=True)
def porter_peace():
    say("I carry the boxes now. Full ones! ...I only ate one.")


@porter.on_talk(scene=True)
def porter_talk():
    say("I carry the boxes now. They're empty. Still heavy.")


# All three thieves found: Otamamon gives the bait back (once).
def give_bait_back():
    if trigger(GIZ_A_DOWN) and trigger(GIZ_B_OUT) and not trigger(BAIT_RETURNED):
        otamamon.say("Here. Your fish. It's bitten. Only a little.")
        give(Item.Digisardine)
        narrator.say("Received a {item Item.Digisardine}.")
        trigger(BAIT_RETURNED).set()


@giz_b.on_talk(when=not trigger(GIZ_B_OUT), scene=True)
def giz_b_hiding():
    narrator.say("Something is trembling behind the bell.")
    if ask(yes="Ring the bell", no="Leave it"):
        sound(0, 15)
        narrator.say("DONG!")
        giz_b.say("Stop! My ears are ringing! I give up!")
        trigger(GIZ_B_OUT).set()


@giz_b.on_talk(scene=True)
def giz_b_out():
    say("Don't ring it again. Please.")


# The tide (as on the Reef: the bell rings once, the first time the tamer is out on the port at 16:00-03:59 after the
# gang's fight), and things on the ground
@plaza.on_enter
def plaza_enter():
    music(1)
    if trigger(GANG) and not trigger(LOW_TIDE) and (clock.hour >= 16 or clock.hour < 4):
        sound(0, 15)
        narrator.say("DONG... DONG... The bell. The tide is going out.")
        trigger(LOW_TIDE).set()
    roll = random.roll(99)
    if roll <= 29:
        spawn_item(Item.Digimushrm, at=(-1300, -1500))
    roll = random.roll(99)
    if roll <= 19:
        spawn_item(Item.Digianchovy, at=(1300, -1450))
