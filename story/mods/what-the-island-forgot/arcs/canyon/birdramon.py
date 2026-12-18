# R1's price (§3.2): with the Motor broken the high ground sinks and Birdramon's nest falls in. Birdramon comes down to the
# Great Canyon Top Area (37), on the flat rock slab right of the dark tower doorway (Panon's red circle), looking for whoever did it.
# The screen's three Goblimon never stand there and its three Weedmon step away while she waits (only Birdramon stays on it). After the fight it joins the city, still angry.
# Keep the original recruitment reward and city arrival (s124 section 51), including the prosperity-50 boundary.
from dw import *
from dw.base.great_canyon_top_area_37 import area, goblimon0, goblimon1, goblimon2, weedmon3, weedmon4, weedmon5
from ...state import root1

# The screen's arrivals are at (-100, -3200), (3000, 3000) and (-2245, 1483); the circle at (-418, 310) is over 2000 units from all.
birdramon = area.npc(Species.Birdramon, at=(-418, 310), range=0, autotalk=True, still=True,
                     when=root1 and not recruited(Species.Birdramon))


# No Goblimon on this screen at all, whatever the story (Council, Panon, 2026-12-18): the three of the base map step away every
# time the screen is entered (the condition is always true: a base screen's on_enter needs a when=).
@area.on_enter(when=root1 or not root1)
def no_goblimon():
    goblimon0.leave()
    goblimon1.leave()
    goblimon2.leave()


# Only Birdramon on the screen while she waits there (Panon): the three Weedmon step away too until she is recruited.
@area.on_enter(when=root1 and not recruited(Species.Birdramon))
def no_weedmon():
    weedmon3.leave()
    weedmon4.leave()
    weedmon5.leave()

@birdramon.on_talk(scene=True)
def the_culprit():
    face(tamer)
    tamer.face(birdramon)
    partner.face(birdramon)
    say("You. The ground under my nest went down in one night.", "Something under the canyon stopped. You were there.")
    tamer.say("The Motor... It was pushing the whole canyon up! It wasn't right!")
    say("Maybe. My house is gone all the same.")
    if fight(birdramon, escape=False) != "won":
        return                    # a lost battle wakes the tamer in Jijimon's house: Birdramon waits there still
    say("Heh... Not bad, kid.")
    say("I'm still angry. But I'll carry you. I'll work in the city.")
    sound(8, 13)                  # wings (the nest scene's): it flies off (walk_away after its battle hung the scene)
    wait(1000)
    leave()
    recruit(Species.Birdramon, prosperity=2)  # the extended pass supplies the usual join announcement
    # Birdramon is now recruited, so only the six Birdra Transport layouts of s124:51 can apply.
    if not recruited(Species.Angemon) and not recruited(Species.Monzaemon) and engine.prosperity < 50:
        if recruited(Species.Vegiemon):
            warp(Screen.file_city_173, entry=0)
        if recruited(Species.Palmon):
            warp(Screen.file_city_172, entry=0)
        warp(Screen.file_city_171, entry=0)
    if recruited(Species.Vegiemon):
        warp(Screen.file_city_179, entry=0)
    if recruited(Species.Palmon):
        warp(Screen.file_city_178, entry=0)
    warp(Screen.file_city_177, entry=0)
