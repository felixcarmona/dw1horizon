# The Dock (300): Hookmon and Crabmon by day, the big net at the pier's end, the thieves at dawn.
from dw import *
from dw.names import *
from .state import *

dock = new_screen(300, map="build/net-harbor-maps/screens/DOCK01.MAP")

# Day: the Captain and his net-mender. At dawn (DAWN set, not yet GANG) the Dock holds the thieves instead, so no big model is loaded then.
hookmon = dock.npc(Species.Hookmon, at=(1300, -900), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0, when=not trigger(DAWN) or trigger(GANG))
# Crabmon stands on the Dock until he joins File City (JOINED); then he keeps his records board in the Arena lobby.
crabmon = dock.npc(Species.Crabmon, at=(-900, -800), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                   when=(not trigger(DAWN) or trigger(GANG)) and not trigger(JOINED))

# The thieves. Gizamon A stays hidden in the patched boat and fights; the other two run to the Plaza (their copies stand there).
giz_a = dock.npc(Species.Gizamon, at=(-1800, -700), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=300, range=0,
                 when=trigger(DAWN) and not trigger(GANG) and not trigger(GIZ_A_DOWN))
giz_b = dock.npc(Species.Gizamon, at=(-150, -520), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=0, range=0,
                 when=trigger(DAWN) and not trigger(GANG) and not trigger(CHASE))
otamamon = dock.npc(Species.Otamamon, at=(-500, -430), still=True, hp=1200, mp=500, offense=450, defense=350, speed=600, brain=100, bits=0, range=0,
                    when=trigger(DAWN) and not trigger(GANG) and not trigger(CHASE))


# Crabmon's records board is in the Arena lobby (city-arena-lobby-223.py), where he lives once he has joined File City.
def crab_record_joke():
    call(Routine.fish_record, arg=1)
    if pstat(254) == 0:
        say("A Digimackerel. A fine one. A record!")
    else:
        say("A Digimackerel. Let me measure... {pstat 254} centimetres. A record!")
    say("...Well, it's the only one. But it's a record.")


# ---- Hookmon -------------------------------------------------------------------------------------------------------
# A post-game player who never took the Old Rod (Trash Mountain) cannot fish the bait: Hookmon lends his spare, as the
# original gives the rod (the rod trigger and the one that keeps it off Trash Mountain).
@hookmon.on_talk(when=trigger(ARRIVED) and not have_old_fishrod and not have_amazing_rod, scene=True)
def hookmon_rod():
    say("No rod? On a pier? Here. My spare one. Don't lose it.")
    sound(0, 7)
    have_old_fishrod.set()
    old_fishrod_picked_up.set()
    narrator.say("Received a fishing rod.")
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
    say("You have a rod. Put a Digisardine on the hook, catch a Digimackerel and show it to me.")
    trigger(CRAB_ASKED).set()


@crabmon.on_talk(when=trigger(CRAB_ASKED) and not trigger(JOINED), scene=True)
def crabmon_waits():
    say("Show me a Digimackerel.")
    pick = pick_item()
    if pick == Item.Digimackerel:
        take_picked()
        crab_record_joke()
        say("Counting, that's what this is. Does your city have an Arena? And nobody keeps score? Savages!")
        # the Arena door exists in File City only once Greymon is recruited; the board is there whenever it opens
        if recruited(Species.Greymon):
            say("I'm putting the board up in your Arena's lobby, by the trophies. Everyone will see it!")
        else:
            say("Your City has no Arena yet? Then I'll wait.")
            say("When it opens, my board goes up in the lobby.")
        trigger(JOINED).set()
        send_to_city(line="Crabmon joined File City!", species=Species.Crabmon, prosperity=2)
    elif pick is Picked.EMPTY or pick is Picked.CANCELLED:
        say("Come back with a Digimackerel.")
    else:
        say("That's not it.")


# ---- The big net (✕ on the end of the pier) ----------------------------------------------------------------------------
@dock.on_use(1, when=trigger(ARRIVED) and not trigger(BAIT))
def the_net():
    # The item menu does not open from a use tile (it hangs after the choice), so the net asks for the sardine by name.
    narrator.say("The big net of the port. It has a freshly sewn patch.")
    if not has(Item.Digisardine):
        narrator.say("A fish in it would make good bait. Something small, like a sardine.")
    elif ask(yes="Put the Digisardine in", no="Leave it"):
        take(Item.Digisardine)
        narrator.say("You left the sardine in the net.")
        trigger(BAIT).set()
        if clock.hour == 5 and clock.minute >= 30 or clock.hour == 6 or clock.hour == 7:
            trigger(DAWN).set()
            narrator.say("Something splashes by the net...")


@dock.on_use(1, when=trigger(PEACE))
def the_net_full():
    narrator.say("The big net of the port. It is heavy with fish.")


@dock.on_use(1, when=trigger(DAWN))
def the_net_after_dawn():
    narrator.say("The big net of the port. The sardine is gone.")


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
