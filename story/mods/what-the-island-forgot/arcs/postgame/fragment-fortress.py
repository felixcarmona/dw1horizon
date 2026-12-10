# The fortress station (screen 47): every win over ChaosGreymon pays DV Chip A, and the first of a playthrough Board
# Fragment1 too. This handler plays the station's scene (the base's section 60, its lines and moves) with the rewards
# after a win; it ends in the base's warp to File City, so the base's own scene does not play after it. Owning the
# fragment (bag or Item Keeper) is the saved record: it can't be dropped, sold or used (only stored at the Item Keeper,
# as the Frig Key), and New Game+ starts with an empty bag and an empty Keeper, so a new run wins it again. A full bag
# asks for an item to throw out, as the Frig Key does, until the reward fits. NEW DIGIMON off: the same (Machinedramon).
# In the Analogman cycle (fragment-portal.py; NEW DIGIMON on) the fragment is paid again once the summit's machine has
# taken it, and a win sends the portal on to the next General (the ice hall, then the basement, then the summit) instead
# of bringing Koromon back and resetting the 20 days.
from dw import *
from dw.names import *
from dw.text import text
from dw.base.ogre_fortress_47 import fortress, chaosgreymon, analogman

slot5 = entity(10)                # slot 5: the script spawns Agumon there

t60 = text.s047.sec60
frig = text.s063.sec5             # the Frig Key's scene: u13 is "Oops, I need to throw something out."


@fortress.section(60, when=back_dimension_portal == 3)   # the portal sent the tamer here (its only way in)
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
    # the base's point lies on a tile edge: the engine ends a walk only on the target's tile, and a General's longer
    # stride can overshoot it every tick and walk round it forever (a hang seen after a ChaosPiedmon win). Its
    # tile's centre (tools/dws/checks/walk_targets.py)
    chaosgreymon.walk(-150, 1050)
    chaosgreymon.play(43)
    wait(2000)
    # a lost fight wakes the tamer at Jijimon's; the reward comes where the base speaks first after the fight
    if engine.result == 1:
        # every win pays the DV Chip; the first of a playthrough (the fragment owned neither in the bag nor at the Item
        # Keeper) the Board Fragment too. The chip comes first: while the fragment is not in the bag a full bag holds
        # at most 9 of the 10 undroppable kinds, so the item menu always has a row to throw out for either. On a
        # rematch the bag can hold all ten (a 10-slot bag then has no row to throw out): the menu is offered once,
        # and a cancel leaves the chip behind.
        give(Item.DVChipA)
        if engine.item_did_not_fit:
            if (has(Item.BlueFlute) and has(Item.OldFishrod) and has(Item.AmazingRod) and has(Item.Leomonstone)
                    and has(Item.MansionKey) and has(Item.Gear) and has(Item.FrigKey) and has(Item.BoardFragment1)
                    and has(Item.BoardFragment2) and has(Item.BoardFragment3)):
                offer_once(Item.DVChipA)
            else:
                full_bag(Item.DVChipA)
        if not engine.item_did_not_fit:
            narrator.say("Received the {item Item.DVChipA}.")
        if not has(Item.BoardFragment1, keeper=True):
            give(Item.BoardFragment1)
            if engine.item_did_not_fit:
                full_bag(Item.BoardFragment1)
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
    raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
    if engine.arg != 0:                # the Analogman cycle: on to the next General (no Koromon, the clock runs on)
        back_dimension_portal.set(1)
        recruit(Species.Yuramon)
        narrator.say(page("{color 7}Analogman {color 1}", "Heh heh... One General down.", "The next waits in Freezeland."))
    else:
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


# A full bag: the Frig Key's way (the mansion basement's scene 5): the tamer's line, then the item menu until the item
# fits; a cancel, or a greyed (undroppable) row, offers the menu again.
def full_bag(item: Item):
    tamer.say(frig.u13)
    while engine.item_did_not_fit:
        engine.picker_mode.clear()
        call(Routine.choose_item)
        take_picked(all=True)
        give(item)


# The chip with every undroppable kind in the bag: the Frig Key's line and the item menu once.
def offer_once(item: Item):
    tamer.say(frig.u13)
    engine.picker_mode.clear()
    call(Routine.choose_item)
    take_picked(all=True)
    give(item)
