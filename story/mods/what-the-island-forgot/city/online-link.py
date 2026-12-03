# The Arena lobby's online link (city/arena-lobby.py: Hagurumon, online208 and online223), in the library script 203: the
# menu takes about 5 KB a speaker, and script 168 (both lobby screens' script, 11 KB already) holds 16 KB. A library costs
# no memory while the screen runs; it is read when the talk jumps (section 1 for screen 208, 2 for 223: the speaker's
# entity number differs, 13 and 14, the lobby NPCs' numbers in script 168). Section 3 is the warp to the room's map, one
# copy that every match start jumps to (online_match is inlined at each call: the chain in each would overflow the script).
from dw import *

lib = script(203)                 # no screen of the Screen list (Freezeland's slide jumps to its section 51)
hagurumon208 = entity(13)
hagurumon223 = entity(14)


# The online room menu. Routine 0x12 (the DGET overlay read on both lobby screens, dget.c onlineLobbyTick) takes pstat 240 =
# 0x80 + an operation, asks Horizon Play through the lobby block of the 8 MB mailbox, and answers in pstat 240:
#   0 off (2 MB, or not Horizon Play with online on), 1 no link to the server, 2 in no room, 3 a room waiting for a second
#   player, 4 a full room this player made, 5 a full room this player joined, 6 the match is on, 7 won, 8 lost, 9 a draw
#   (a result not acknowledged yet), 10 the server refused or did not answer, 11 cancelled.
# Operations: 0 the state, 1 make a room, 2 join one (the code entry box), 3 start the match, 4 leave the room, 5 show the
# room's code and members until something changes (or cancel; only while the room waits, 3 or 5: otherwise it answers the
# state at once), 6 the result was told, 7 the room's map (16 + its place in dget.c's OL_MAPS). Making a room opens the map list
# first (the game's own area names; cancel answers 11).
# The fight is on the room's map: both players warp there and walk into its wild Digimon with whatever partner they have;
# the battle starts online there, each player's own partner, its stats and techniques, against the other's
# (online_dress.c dresses the fight in both).
def online(op):
    pstat(240).set(op)
    call(Routine.tournament_calendar, arg=0xfd)     # the boxes open over the tamer


def online_match(who):
    who.say("The match is on! I'm sending you to your room's map.",
        "Walk into the wild Digimon there. Each of you fights with your own partner.")
    pstat(240).set(0x80)
    jump_to_script(203, 3)      # the warp to the room's map: one copy for every way here (online_match is inlined in each)


def online_room(who):
    online(0x85)        # the code and the members, until the room changes
    if pstat(240) == 4:
        online_full(who)
    elif pstat(240) == 5:
        who.say("Your friend's room is full. Wait here for them to start.")
        online(0x85)
        if pstat(240) == 6:
            online_match(who)
    elif pstat(240) == 6:
        online_match(who)
    elif pstat(240) == 10:
        who.say("The link broke. Try again in a moment.")


def online_full(who):
    match who.choose(start="Start the match", leave="Leave the room", no="Not now"):
        case "start":
            online(0x83)
            if pstat(240) == 6:
                online_match(who)
            else:
                who.say("The server did not start it. Try again in a moment.")
        case "leave":
            online(0x84)
            who.say("Room closed.")
        case _:
            pass


def online_talks(who):
    online(0x80)
    if pstat(240) == 0:
        who.say("I link tamers who are far apart for online battles.",
            "Online battles only work in the Horizon Play player, with online turned on.")
    elif pstat(240) == 1:
        who.say("I can't reach the online server right now. Check your connection and come back.")
    elif pstat(240) >= 7 and pstat(240) <= 9:
        if pstat(240) == 7:
            who.say("You won your online battle! Well fought.")
        elif pstat(240) == 8:
            who.say("You lost your online battle. Train and try again!")
        else:
            who.say("Your online battle was a draw.")
        online(0x86)
    elif pstat(240) == 6:
        online_match(who)
    elif pstat(240) == 2:
        who.say("I link tamers who are far apart for online battles.")
        match who.choose(make="Make a room", join="Join a room", no="Not now"):
            case "make":
                who.say("Pick the map to fight on.")
                online(0x81)
                if pstat(240) == 3:
                    who.say("Here is your room's code. Tell it to your friend.")
                    online_room(who)
                elif pstat(240) == 11:
                    pass
                else:
                    who.say("The server did not answer. Try again in a moment.")
            case "join":
                who.say("Enter your friend's room code: pick each letter, then OK.")
                online(0x82)
                if pstat(240) == 3 or pstat(240) == 4 or pstat(240) == 5:
                    online_room(who)
                elif pstat(240) == 10:
                    who.say("No room has that code.")
            case _:
                pass
    elif pstat(240) == 3:
        who.say("Your room is waiting for a second tamer.")
        online_room(who)
    elif pstat(240) == 4:
        online_full(who)
    elif pstat(240) == 5:
        who.say("You're in your friend's room. Wait for them to start.")
        if who.ask(yes="Wait", no="Leave the room"):
            online_room(who)
        else:
            online(0x84)
    else:
        who.say("The link broke. Try again in a moment.")


@lib.section(1, when=pstat(240) == 0x80)    # set by the talk that jumps here
def online208():
    online_talks(hagurumon208)


@lib.section(2, when=pstat(240) == 0x80)    # set by the talk that jumps here
def online223():
    online_talks(hagurumon223)


@lib.section(3, when=pstat(240) == 0x80)    # set by online_match, which jumps here
def online_warp():
    online(0x87)        # the room's map, in dget.c's OL_MAPS order; each arrival the nearest to its wild Digimon
    if pstat(240) == 17:
        warp(Screen.tropical_jungle_11, entry=0)        # Aruraumon
    elif pstat(240) == 18:
        warp(Screen.great_canyon_entrance, entry=0)     # Goblimon
    elif pstat(240) == 19:
        warp(Screen.gear_savanna_72, entry=0)           # Patamon
    elif pstat(240) == 20:
        warp(Screen.freezeland_90, entry=0)             # SnowAgumon
    elif pstat(240) == 21:
        warp(Screen.misty_trees_116, entry=2)           # MoriShellmon
    elif pstat(240) == 22:
        warp(Screen.great_canyon_128, entry=0)          # Goblimon
    elif pstat(240) == 23:
        warp(Screen.geko_swamp_138, entry=1)            # Yanmamon
    else:
        warp(Screen.native_forest_0, entry=1)           # 16 (or no map): the west way in, near the wild ModokiBetamon
