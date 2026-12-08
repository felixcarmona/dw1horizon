# The ice hall station (screen 104): ChaosSeadramon's rematch pays Board Fragment2 once. The same rule as the fortress
# (fragment-fortress.py): until the fragment is in the bag this handler plays the base's section 60 with the fragment
# after a win and ends in the base's warp; then the base plays as before. A full bag gives nothing and says so.
from dw import *
from dw.names import *
from dw.text import text
from dw.base.ice_sanctuary_104 import sanctuary, chaosseadramon, analogman

slot2 = entity(7)                 # slot 2: the script spawns Penguinmon there

t60 = text.s100.sec60


@sanctuary.section(60, when=not has(Item.BoardFragment2))
def station():
    wait(2000)
    camera.to(0, 1000, speed=20)
    tamer.play(15)
    wait(1000)
    tamer.say(t60.u0)
    analogman.say(t60.u1)
    tamer.say(t60.u2)
    analogman.arrived()
    analogman.leave()
    wait(1000)
    tamer.say(t60.u3)
    chaosseadramon.play(28)
    wait(2000)
    wait(2000)
    fight(chaosseadramon, escape=False)
    chaosseadramon.walk(0, 950)
    chaosseadramon.play(43)
    wait(2000)
    # a lost fight wakes the tamer at Jijimon's; the reward comes where the base speaks first after the fight
    if engine.result == 1:
        give(Item.BoardFragment2)
        if engine.item_did_not_fit:
            narrator.say("Your bag is full, so the fragment stays here. Win again with room in the bag.")
        else:
            narrator.say("Received the {item Item.BoardFragment2}.")
    tamer.say(t60.u4)
    tamer.face(chaosseadramon)
    chaosseadramon.arrived()
    tamer.arrived()
    chaosseadramon.leave()
    tamer.say(t60.u5)
    load(Species.Penguinmon176)
    spawn(Species.Penguinmon176, slot=2)
    slot2.say(t60.u6)
    slot2.face(tamer)
    wait(1000)
    slot2.say(t60.u7)
    recruit(Species.Koromon)
    back_dimension_portal.set(0)
    recruit(Species.Yuramon)
    days_since_passed_out.set(0)
    slot2.walk_away(3050, 950, looks=3)
    slot2.leave()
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
