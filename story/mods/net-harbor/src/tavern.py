# The Torn Net (302): Octomon, the third clue, the sleep until dawn; Hookmon at night. After the anchor: the party (Hookmon
# waits at any hour), then Octomon's three fish and his move to File City; from then on Gesomon runs the place.
from dw import *
from dw.names import *
from .state import *

tavern = new_screen(302, map="build/net-harbor-maps/screens/TAVN01.MAP")

octomon = tavern.npc(Species.Octomon, at=(0, -100), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                     when=not trigger(OCTO_JOINED))
# Hookmon sits by the right-hand table, off the only way between the door and Octomon: standing in that passage he left a
# Tamer with a big partner no way back after talking to Octomon (the partner filled the one gap beside him)
hookmon = tavern.npc(Species.Hookmon, at=(800, -650), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                     when=trigger(ANCHOR) and not trigger(PEACE) or clock.hour >= 20 or clock.hour < 5)
gesomon = tavern.npc(Species.Gesomon, at=(0, -100), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                     when=trigger(OCTO_JOINED))


# The anchor on the wall: three map objects (maps/harbor.py, TAVERN_ANCHOR_PIECES, art/tavern-anchor.png), hidden in the map
# and shown here (flag 0) once the party has put it back. The screen loads them hidden again every time it is entered.
def anchor_picture():
    dws("""
    set_obj_visibility(0, 0); set_obj_visibility(1, 0); set_obj_visibility(2, 0);
    """)


@tavern.on_enter
def tavern_enter():
    music(22)
    if trigger(PEACE):
        anchor_picture()


def to_half_past_five():
    # the game's own skip, hour by hour (food, poop and care stand still), to the first 04:mm or 05:mm before 05:30 ...
    while True:
        if clock.hour == 4 or clock.hour == 5 and clock.minute < 30:
            break
        raw.store_date(date_year)
        raw.add_minutes_to_date_at(date_year, 60)
        raw.advance_to_date_at(date_year)
    # ... then on to 05:30 of that day
    raw.store_date(date_year)
    raw.set_pstat(date_hour, 5)
    raw.set_pstat(date_minute, 30)
    raw.advance_to_date_at(date_year)


# A bowl of soup for the partner, the only food at the Tavern before Octomon leaves: the price and the effect of the cheapest
# dish of the File City restaurant (script 217: 400 bits, energy +35, tiredness -5, and its happiness and weight, without the
# stat gain). Refused when the bits are short (checked first, as there) or the partner is full.
def soup():
    octomon.say("Hot soup for your partner? 400 bits.")
    if ask(yes="Soup, 400 bits", no="No, thanks"):
        if bits < 400:
            octomon.say("Not enough bits. A bowl is 400.")
        elif partner_energy_full and not partner.hungry:
            partner.play(anim.refuse)
            octomon.say("Your partner isn't hungry. Come back later.")
        else:
            octomon.say("Here. Seaweed and all.")
            partner.sub(tiredness=5)
            partner.add(happiness=2)
            partner.add(energy=35)
            partner.add(weight=2)
            take(bits=400)
            narrator.say("{partner} slurps up the whole bowl.")
            partner.play(11, wait=True)


@octomon.on_talk(when=not trigger(BAIT), scene=True)
def octomon_clue():
    say("Sit down. There's no fish, but there's seaweed soup.")
    say("Some say monster. Some say tiny teeth. I say nobody has gone to look.")
    say("Want to see who cuts the net? Put bait in the big net. A sardine.")
    say("You catch one at the end of the pier with ordinary bait.")
    trigger(TOLD_BAIT).set()
    if not trigger(ANCHOVY_GIVEN) and not has(Item.Digisardine) and not has(Item.Digianchovy):
        say("Looking for bait? One fish left. It was my dinner. Take it.")
        give(Item.Digianchovy)
        narrator.say("Received a {item Item.Digianchovy}.")
        trigger(ANCHOVY_GIVEN).set()
    soup()


@octomon.on_talk(when=trigger(BAIT) and not trigger(DAWN), scene=True)
def octomon_sleep():
    say("Bait in the net? Then nothing happens until dawn, and waiting standing up is awful.")
    say("Stay and sleep. I'll wake you before the sun is up.")
    if ask(yes="Sleep until dawn", no="Not yet"):
        fade_to_white(1000)
        to_half_past_five()
        partner.add(hp=300)
        partner.add(mp=300)
        partner.set(tiredness=0)
        trigger(DAWN).set()
        fade_from_white(1000)
        say("Up. It's getting light. And I heard splashing on the pier.")
        # breakfast: the night's skip leaves the partner hungry, and a hunger that ends below the species' fed mark is a care
        # mistake. A full meal (the engine caps energy at the species' maximum, always above its fed mark) meets it; +40 did
        # not reach the fed mark of the many species whose mark is 41-60
        say("But first, breakfast. Nobody chases thieves on an empty stomach.")
        partner.add(energy=100)
        partner.play(11, wait=True)
    else:
        soup()


@octomon.on_talk(when=trigger(DAWN) and not trigger(GANG), scene=True)
def octomon_dawn():
    say("Splashing on the pier. Go and look.")
    soup()


@octomon.on_talk(when=trigger(GANG) and not trigger(ANCHOR), scene=True)
def octomon_after():
    say("Seaweed soup. The port is quiet now. Good.")
    say("Quiet, but the nets are still empty. Whatever sinks the boats is still out there.")
    soup()


# The party: the anchor is back on the wall (talking to either of them)
def party():
    octomon.say("At last I've got something to put in the pot!")
    # the camera pans up to the wall (the anchor is at picture x 104..171, y 58..145, off screen from the door) and back
    camera.to(-991, 853, speed=20)
    camera.arrived()
    anchor_picture()
    hookmon.say("Look at the wall! LOOK at it!")
    narrator.say("The anchor hangs in its place again.")
    camera.on(tamer, speed=10)
    camera.arrived()
    hookmon.say("A captain pays his debts. And my boat is your boat.")
    give(bits=5000)
    give(Item.AbyssScale)
    narrator.say("Received 5000 bits and an Abyss Scale.")
    narrator.say(page("{color 7}Gesomon{color 1}, from the kitchen:", "They've got me washing up.", "Thirty-four nets,", "thirty-four days."))
    trigger(PEACE).set()


@octomon.on_talk(when=trigger(ANCHOR) and not trigger(PEACE), scene=True)
def octomon_party():
    party()


# Octomon's errand: one of each, asked once, then given one at a time
@octomon.on_talk(when=trigger(PEACE) and not trigger(OCTO_ASKED), scene=True)
def octomon_asks():
    say("Know how many eat here? Nine. Always the same nine. And they all like the same thing.")
    say("The Captain says lots of folk live in your city. And they eat meat every day. Only meat!")
    say("Bring me one of each: sardine, mackerel and tuna. If a dish worth the trip comes of it, I'm going.")
    say("Tuna won't bite just anything. Use a mackerel.")
    trigger(OCTO_ASKED).set()
    soup()


@octomon.on_talk(when=trigger(OCTO_ASKED), scene=True)
def octomon_pot():
    say("Sardine, mackerel, tuna. What have you got?")
    pick = pick_item(food=True)
    if pick == Item.Digisardine:
        if trigger(OCTO_SARDINE):
            say("That one's already in my pot.")
        else:
            take_picked()
            trigger(OCTO_SARDINE).set()
            say("A sardine. In it goes.")
    elif pick == Item.Digimackerel:
        if trigger(OCTO_MACKEREL):
            say("That one's already in my pot.")
        else:
            take_picked()
            trigger(OCTO_MACKEREL).set()
            say("A mackerel. In it goes.")
    elif pick == Item.Digituna:
        if trigger(OCTO_TUNA):
            say("That one's already in my pot.")
        else:
            take_picked()
            trigger(OCTO_TUNA).set()
            say("A tuna! In it goes. Mind your fingers.")
    elif pick is Picked.EMPTY or pick is Picked.CANCELLED:
        say("Come back with fish from the sea.")
    else:
        say("Not that. Sardine, mackerel and tuna, from the sea.")
    if not (trigger(OCTO_SARDINE) and trigger(OCTO_MACKEREL) and trigger(OCTO_TUNA)):
        soup()
    else:
        say("...Try it.")
        partner.add(energy=35)
        partner.add(happiness=10)
        partner.play(11, wait=True)
        narrator.say("{partner} eats. Its eyes light up.")
        say("That's settled. Gesomon, the Tavern is yours. Don't burn it down.")
        narrator.say(page("{color 7}Gesomon{color 1}, from the kitchen:", "Mine? MINE? ...And the nets?"))
        say("Those too.")
        # the Restaurant's door is built in File City once Meramon, Tyrannomon, Garurumon or Frigimon is recruited
        if not (recruited(Species.Meramon) or recruited(Species.Tyrannomon) or recruited(Species.Garurumon) or recruited(Species.Frigimon)):
            say("No Restaurant in your City yet? I'll wait.")
            say("When it opens, my pots go in.")
        trigger(OCTO_JOINED).set()
        send_to_city(line="Octomon joined File City!", species=Species.Octomon, prosperity=2)


@gesomon.on_talk(scene=True)
def gesomon_tavern():
    say("Welcome to The Torn Net! I tore them myself, so I earned the name.")


@hookmon.on_talk(when=trigger(ANCHOR) and not trigger(PEACE), scene=True)
def hookmon_party():
    party()


@hookmon.on_talk(when=trigger(PEACE), scene=True)
def hookmon_fatty():
    say("See her? Fatty. Back where she belongs. The best anchor on this sea.")
    say("Mind you, she's not going in the water again. Ever.")


@hookmon.on_talk(scene=True)
def hookmon_night():
    say("See that gap in the wall? That's where Fatty hung. My anchor. The best anchor on this sea.")
    say("I dropped her one stormy night and she never came up. I pulled, and something stronger pulled back.")
    say("That's how I know there's a monster. Nobody out-pulls me.")
