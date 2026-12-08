# The fortress station (screen 47): ChaosGreymon's rematch pays Board Fragment1 once. Until the fragment is in the bag
# this handler plays the station's scene (the base's section 60, its lines and moves) and gives the fragment after a
# win; it ends in the base's warp to File City, so the base's own scene does not play after it. With the fragment in
# the bag the base plays as before. The fragment never leaves the bag (no drop, sale, keeper or use), so having it is
# the saved record: New Game+ starts with an empty bag, so a new run can win it again. A full bag gives nothing and
# says so: the next win here gives it.
from dw import *
from dw.names import *
from dw.text import text
from dw.base.ogre_fortress_47 import fortress, chaosgreymon, analogman

slot5 = entity(10)                # slot 5: the script spawns Agumon there

t60 = text.s047.sec60


@fortress.section(60, when=not has(Item.BoardFragment1))
def station():
    wait(2000)
    camera.to(-200, 320, speed=20)
    tamer.play(15)
    wait(1000)
    tamer.say(t60.u0)
    analogman.say(t60.u1)
    tamer.say(t60.u2)
    analogman.arrived()
    analogman.leave()
    wait(1000)
    tamer.say(t60.u3)
    chaosgreymon.play(28)
    wait(2000)
    fight(chaosgreymon, escape=False)
    chaosgreymon.walk(-156, 1092)
    chaosgreymon.play(43)
    wait(2000)
    # a lost fight wakes the tamer at Jijimon's; the reward comes where the base speaks first after the fight
    if engine.result == 1:
        give(Item.BoardFragment1)
        if engine.item_did_not_fit:
            narrator.say("Your bag is full, so the fragment stays here. Win again with room in the bag.")
        else:
            narrator.say("Received the {item Item.BoardFragment1}.")
    tamer.say(t60.u4)
    tamer.face(chaosgreymon)
    chaosgreymon.arrived()
    tamer.arrived()
    chaosgreymon.leave()
    tamer.say(t60.u5)
    load(Species.Agumon)
    spawn(Species.Agumon, slot=5)
    slot5.say(t60.u6)
    slot5.face(tamer)
    wait(1000)
    slot5.say(t60.u7)
    recruit(Species.Koromon)
    back_dimension_portal.set(0)
    recruit(Species.Yuramon)
    days_since_passed_out.set(0)
    slot5.walk_away(320, -1546, looks=3)
    slot5.leave()
    glances.set(0)
    tamer.play(16)
    wait(2000)
    tamer.say(t60.u8)
    wait(1000)
    back_to_the_city()


def back_to_the_city():
    # the base's warp: the File City layout the recruits have built
    if not recruited(Species.Angemon) and not recruited(Species.Monzaemon) and engine.prosperity < 50:
        if not recruited(Species.Birdramon):
            if recruited(Species.Vegiemon):
                warp(Screen.file_city_170, entry=0)
            if recruited(Species.Palmon):
                warp(Screen.file_city_169, entry=0)
            warp(Screen.file_city_168, entry=0)
        if recruited(Species.Vegiemon):
            warp(Screen.file_city_173, entry=0)
        if recruited(Species.Palmon):
            warp(Screen.file_city_172, entry=0)
        warp(Screen.file_city_171, entry=0)
    if not recruited(Species.Birdramon):
        if recruited(Species.Vegiemon):
            warp(Screen.file_city_176, entry=0)
        if recruited(Species.Palmon):
            warp(Screen.file_city_175, entry=0)
        warp(Screen.file_city_174, entry=0)
    if recruited(Species.Vegiemon):
        warp(Screen.file_city_179, entry=0)
    if recruited(Species.Palmon):
        warp(Screen.file_city_178, entry=0)
    warp(Screen.file_city_177, entry=0)
