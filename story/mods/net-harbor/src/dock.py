# The Dock (300): Hookmon and Crabmon by day, the big net at the pier's end, the thieves at dawn.
from dw import *
from dw.names import *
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


# ---- Crabmon's records board: one block, kept apart from where he stands ------------------------------------------------
# A def is used only in the file that has it, so moving Crabmon to a File City building is moving this block and the
# `board` handler below into that building's file (with his NPC there, `when=trigger(JOINED)`), and giving dock.py's
# Crabmon `when=... and not trigger(JOINED)`. The sizes are the Pier records the fishing keeps (saved): routine fish_record
# puts the record of one kind, in cm, in the engine's argument (pstat 254), and a line prints it with {pstat 254}. Kinds:
# 0 sardine, 1 mackerel, 2 tuna, 3 puffer, 4 marlin, 5 squid. A fish never caught on the Pier has no record (0): it is
# not written and pays nothing.
def crab_record_joke():
    call(Routine.fish_record, arg=1)
    if pstat(254) == 0:
        say("A Digimackerel. A fine one. A record!")
    else:
        say("A Digimackerel. Let me measure... {pstat 254} centimetres. A record!")
    say("...Well, it's the only one. But it's a record.")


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


# ---- Hookmon -------------------------------------------------------------------------------------------------------
# A post-game player who never took the Old Rod (Trash Mountain) cannot fish the bait: Hookmon lends his spare, as the
# original gives the rod (the rod trigger and the one that keeps it off Trash Mountain).
@hookmon.on_talk(when=trigger(ARRIVED) and not have_old_fishrod and not have_amazing_rod, scene=True)
def hookmon_rod():
    say("No rod? On a pier? Here. My spare one. Don't lose it.")
    sound(0, 7)
    have_old_fishrod.set()
    old_fishrod_picked_up.set()
    narrator.say("You received a fishing rod.")
    say("Stand at the edge, face the water, and FISH. Your partner has to be awake for it.")


@hookmon.on_talk(when=not trigger(GANG), scene=True)
def hookmon_before():
    if trigger(BAIT):
        say("Bait in the net? Good. Now we wait. Don't ask me how long.")
    elif trigger(ARRIVED) and not trigger(TOLD_BAIT):
        say("There it is. Four boats left. We had nine.")
        say("Ask anyone you like. Each one will tell you a different nonsense.")
    else:
        say("The Tavern's soup is hot. The net is empty. That's the whole port.")
    sail_home()


@hookmon.on_talk(when=trigger(GANG) and not trigger(ANCHOR), scene=True)
def hookmon_after():
    say("In MY shipyard? No wonder the ropes kept going missing!")
    say("And it wasn't them sinking the boats? Ha! A monster! I SAID so!")
    say("I'd go with you, but somebody has to watch this lot.")
    sail_home()


@hookmon.on_talk(when=trigger(ANCHOR) and not trigger(PEACE), scene=True)
def hookmon_tonight():
    say("Tonight! At the Tavern! Go on, they're waiting!")
    sail_home()


@hookmon.on_talk(scene=True)
def hookmon_peace():
    say("Nets out past the rocks, and the fish come to us. What a sea!")
    sail_home()


# Whamon puts the tamer down at his own dock, on the lower city as it has grown (the base's return from the beach cave picks
# the screen the same way).
def whamon_dock():
    if not recruited(Species.Agumon):
        warp(Screen.file_city_204, entry=0)
    if not recruited(Species.Angemon) and not recruited(Species.Monzaemon) and engine.prosperity < 50:
        if not recruited(Species.Birdramon):
            if recruited(Species.Vegiemon):
                warp(Screen.file_city_170, entry=6)
            if recruited(Species.Palmon):
                warp(Screen.file_city_169, entry=6)
            warp(Screen.file_city_168, entry=6)
        if recruited(Species.Vegiemon):
            warp(Screen.file_city_173, entry=6)
        if recruited(Species.Palmon):
            warp(Screen.file_city_172, entry=6)
        warp(Screen.file_city_171, entry=6)
    if not recruited(Species.Birdramon):
        if recruited(Species.Vegiemon):
            warp(Screen.file_city_176, entry=6)
        if recruited(Species.Palmon):
            warp(Screen.file_city_175, entry=6)
        warp(Screen.file_city_174, entry=6)
    if recruited(Species.Vegiemon):
        warp(Screen.file_city_179, entry=6)
    if recruited(Species.Palmon):
        warp(Screen.file_city_178, entry=6)
    warp(Screen.file_city_177, entry=6)


# The way home: Hookmon's boat to Coela Point, free; after the party, Whamon too, if he lives in File City (he waits
# off the pier and puts the tamer down at his own dock).
def sail_home():
    if trigger(PEACE) and recruited(Species.Whamon):
        match choose(a="Boat to Coela Point", b="Whamon to File City", c="Stay"):
            case "a":
                warp(Screen.coela_point, entry=0)
            case "b":
                say("Whamon's waiting past the breakwater. Big fellow. He'll take you.")
                whamon_dock()
            case _:
                pass
    elif ask(yes="Boat to Coela Point", no="Stay"):
        warp(Screen.coela_point, entry=0)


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
        crab_record_joke()
        say("Counting, that's what this is. Does your city have an Arena? And nobody keeps score? Savages!")
        say("I'm putting the board up right here on the quay. And I'll visit the city.")
        trigger(JOINED).set()
        send_to_city(line="Crabmon joined File City!", species=Species.Crabmon, prosperity=2)
    elif pick is Picked.EMPTY or pick is Picked.CANCELLED:
        say("Come back with a Digimackerel.")
    else:
        say("That's not it.")


# ---- The records board (after he has joined File City): the block at the top holds it, so it moves with him in one place
@crabmon.on_talk(when=trigger(JOINED), scene=True)
def board():
    crab_board()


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
    camera.to(-1000, -560, speed=20)
    camera.arrived()
    giz_a.say("There's one! I told you there'd be one today!")
    giz_b.say("Cut, cut. I'll hold it.")
    otamamon.say("What if someone comes?")
    giz_a.say("Who's going to come? Nobody comes here any more...")
    giz_a.face(tamer)
    otamamon.say("Someone's coming!")
    giz_b.say("HIDE!")
    giz_b.leave()
    otamamon.leave()
    camera.on(tamer, speed=20)
    camera.arrived()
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


# ---- The tide's bell (as on the Reef) and things on the ground, as on the original's shores (rolled on every visit)
@dock.on_enter
def dock_ground():
    music(1)
    if trigger(GANG) and not trigger(LOW_TIDE) and (clock.hour >= 16 or clock.hour < 4):
        sound(0, 15)
        narrator.say("DONG... DONG... The bell in the Plaza. The tide is going out.")
        trigger(LOW_TIDE).set()
    roll = random.roll(99)
    if roll <= 29:
        spawn_item(Item.Digimushrm, at=(-1300, -1300))
    roll = random.roll(99)
    if roll <= 19:
        spawn_item(Item.Digianchovy, at=(700, -1350))
