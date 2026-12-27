# The Dock (300): Hookmon and Crabmon by day, the big net at the pier's end, the thieves at dawn.
from dw import *
from .state import *

dock = new_screen(300, map="build/net-harbor-maps/screens/DOCK01.MAP")

# Day: the Captain and his net-mender. At dawn (DAWN set, not yet GANG) the Dock holds the thieves instead, so no big model is loaded then.
hookmon = dock.npc(Species.Hookmon, at=(1300, -900), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0, when=not trigger(DAWN) or trigger(GANG))
crabmon = dock.npc(Species.Crabmon, at=(-900, -800), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0, when=not trigger(DAWN) or trigger(GANG))

# The thieves. Gizamon A stays hidden in the patched boat and fights; the other two run to the Plaza (their copies stand there).
giz_a = dock.npc(Species.Gizamon, at=(-1800, -700), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=300, range=0,
                 when=trigger(DAWN) and not trigger(GANG) and not trigger(GIZ_A_DOWN))
giz_b = dock.npc(Species.Gizamon, at=(-150, -520), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=0, range=0,
                 when=trigger(DAWN) and not trigger(GANG) and not trigger(CHASE))
otamamon = dock.npc(Species.Otamamon, at=(-500, -430), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=0, range=0,
                    when=trigger(DAWN) and not trigger(GANG) and not trigger(CHASE))


# ---- Hookmon -------------------------------------------------------------------------------------------------------
@hookmon.on_talk(when=not trigger(GANG), scene=True)
def hookmon_before():
    if trigger(BAIT):
        say("Bait in the net? Good. Now we wait. Don't ask me how long.")
    elif trigger(ARRIVED) and not trigger(TOLD_BAIT):
        say("There it is. Four boats left. We had nine.")
        say("Ask anyone you like. Each one will tell you a different nonsense.")
    else:
        say("The Tavern's soup is hot. The net is empty. That's the whole port.")


@hookmon.on_talk(when=trigger(GANG), scene=True)
def hookmon_after():
    say("In MY shipyard? No wonder the ropes kept going missing!")
    say("And it wasn't them sinking the boats? Ha! A monster! I SAID so!")
    say("I'd go with you, but somebody has to watch this lot.")


# ---- Crabmon: clues, then the board ----------------------------------------------------------------------------------
@crabmon.on_talk(when=not trigger(GANG), scene=True)
def crabmon_clue():
    say("Thirty-one. Thirty-two. Thirty-three nets cut this month.")
    say("Look at the cuts. Clean. Small. Those are little teeth.")
    say("And they only cut when there's fish in. At dawn, before the boats go out.")
    say("The big net, at the end of the pier.")


@crabmon.on_talk(when=trigger(GANG) and not trigger(CRAB_ASKED), scene=True)
def crabmon_asks():
    say("Zero. Zero cut nets today. I don't know what to do with my claws.")
    say("We used to write down everyone's biggest fish. See the board? Nobody has touched it in years.")
    say("You have a rod. Catch a Digimackerel with the bait sardine and show it to me.")
    trigger(CRAB_ASKED).set()


@crabmon.on_talk(when=trigger(CRAB_ASKED) and not trigger(JOINED), scene=True)
def crabmon_waits():
    say("Show me a Digimackerel.")
    pick = pick_item()
    if pick == Item.Digimackerel:
        take_picked()
        say("A Digimackerel. Twenty-two. TWENTY-TWO! A record!")
        say("...Well, it's the only one. But it's a record.")
        say("Counting, that's what this is. Does your city have an Arena? And nobody keeps score? Savages!")
        say("I'm putting the board up right here on the quay. And I'll visit the city.")
        trigger(JOINED).set()
        send_to_city(line="Crabmon joined File City!", species=Species.Crabmon, prosperity=2)
    elif pick is Picked.EMPTY or pick is Picked.CANCELLED:
        say("Come back with a Digimackerel.")
    else:
        say("That's not it.")


# ---- The records board (after he has joined File City)
@crabmon.on_talk(when=trigger(JOINED), scene=True)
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


# ---- The big net (✕ on the end of the pier) ----------------------------------------------------------------------------
@dock.on_use(1, when=trigger(ARRIVED) and not trigger(BAIT))
def the_net():
    narrator.say("The big net of the port. It has a freshly sewn patch.")
    if ask(yes="Put a fish in", no="Leave it"):
        pick = pick_item()
        if pick == Item.Digisardine:
            take_picked()
            narrator.say("You left the sardine in the net.")
            trigger(BAIT).set()
            if clock.hour == 5 and clock.minute >= 30 or clock.hour == 6 or clock.hour == 7:
                trigger(DAWN).set()
                narrator.say("Something splashes by the net...")
        elif pick is Picked.EMPTY or pick is Picked.CANCELLED:
            pass
        else:
            narrator.say("Nobody wants that.")


@dock.on_use(1, when=trigger(BAIT))
def the_net_baited():
    narrator.say("The sardine is still in the net. Now it's a matter of waiting for dawn.")


# ---- The thieves at dawn ---------------------------------------------------------------------------------------------------
@dock.on_step(0, when=trigger(DAWN) and not trigger(GANG) and not trigger(CHASE))
def thieves():
    narrator.say("Something is splashing by the net.")
    giz_a.say("There's one! I told you there'd be one today!")
    giz_b.say("Cut, cut. I'll hold it.")
    otamamon.say("What if someone comes?")
    giz_a.say("Who's going to come? Nobody comes here any more...")
    giz_a.face(tamer)
    otamamon.say("Someone's coming!")
    giz_b.say("HIDE!")
    giz_b.leave()
    otamamon.leave()
    trigger(CHASE).set()


# Gizamon A hides in the patched boat; touched, it fights alone.
@giz_a.on_talk(scene=True)
def giz_a_hides():
    giz_a.say("I'm not here! Nobody's here!")
    if fight(giz_a, escape=True) == "won":
        trigger(GIZ_A_DOWN).set()
        giz_a.say("All right, all right! I give up!")
        giz_a.leave()


@giz_b.on_talk(scene=True)
def giz_b_busy():
    say("Cut, cut, cut.")


@otamamon.on_talk(scene=True)
def otamamon_busy():
    say("Hurry up!")
