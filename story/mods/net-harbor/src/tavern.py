# The Torn Net (302): Octomon, the third clue, the sleep until dawn; Hookmon at night.
from dw import *
from .state import *

tavern = new_screen(302, map="build/net-harbor-maps/screens/TAVN01.MAP")

octomon = tavern.npc(Species.Octomon, at=(0, -100), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0)
hookmon = tavern.npc(Species.Hookmon, at=(-900, -500), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100, bits=0, range=0,
                     when=clock.hour >= 20 or clock.hour < 5)


def one_hour_to_five():
    if clock.hour != 5:
        raw.store_date(date_year)
        raw.add_minutes_to_date_at(date_year, 60)
        raw.advance_to_date_at(date_year)


@octomon.on_talk(when=not trigger(BAIT), scene=True)
def octomon_clue():
    say("Sit down. There's no fish, but there's seaweed soup.")
    say("Some say monster. Some say tiny teeth. I say nobody has gone to look.")
    say("Want to see who cuts the net? Put bait in the big net. A sardine. You catch one at the end of the pier with ordinary bait.")
    trigger(TOLD_BAIT).set()
    if not trigger(ANCHOVY_GIVEN) and not has(Item.Digisardine) and not has(Item.Digianchovy):
        say("Looking for bait? One fish left. It was my dinner. Take it.")
        give(Item.Digianchovy)
        narrator.say("You received a {item Item.Digianchovy}.")
        trigger(ANCHOVY_GIVEN).set()


@octomon.on_talk(when=trigger(BAIT) and not trigger(DAWN), scene=True)
def octomon_sleep():
    say("Bait in the net? Then nothing happens until dawn, and waiting standing up is awful.")
    say("Stay and sleep. I'll wake you before the sun is up.")
    if ask(yes="Sleep until dawn", no="Not yet"):
        fade_to_white(1000)
        # the clock runs hour by hour to the first hour of 5 (the game's own skip: food, poop and care stand still)
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        one_hour_to_five()
        partner.add(hp=300)
        partner.add(mp=300)
        partner.sub(tiredness=5)
        trigger(DAWN).set()
        fade_from_white(1000)
        say("Up. It's getting light. And I heard splashing on the pier.")


@octomon.on_talk(when=trigger(DAWN) and not trigger(GANG), scene=True)
def octomon_dawn():
    say("Splashing on the pier. Go and look.")


@octomon.on_talk(scene=True)
def octomon_after():
    say("Seaweed soup. The port is quiet now. Good.")


@hookmon.on_talk(scene=True)
def hookmon_night():
    say("See that gap in the wall? That's where Fatty hung. My anchor. The best anchor on this sea.")
    say("I dropped her one stormy night and she never came up. I pulled, and something stronger pulled back.")
    say("That's how I know there's a monster. Nobody out-pulls me.")
