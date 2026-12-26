# The Python view of script 165 of DG.SCN: screen 205 Jijimon's house.
# Made from the disc by `dws story-base`; the source of the story since 2026-10-15: edit it (no file = no script). Keys only, never the
# game's words. `story-build` reads this file (lowered to DWS); mods import `dw.base`.
from dw import *
from dw.text import text
from dw.names import *

house = screen(Screen.jijimons_house_205)
jijimon = house.npc(Species.Jijimon, slot=0)
angemon = house.npc(Species.Angemon142, slot=1)
tokomon = house.npc(Species.Tokomon, slot=2)
t20 = text.s165.sec20
t5 = text.s165.sec5
t7 = text.s165.sec7
t82 = text.s178.sec82    # the rest menu of the first house (218), shared
t85 = text.s165.sec85

@house.on_enter
def enter():    # section 254
    if engine.death_map_entry == 0:    # a normal entry, not the load behind a death: no old keepsake may reach a later death
        engine.rite_keepsake.set(0)

@house.on_step(3)
def step3():    # section 54
    jump_to_script(193, 55)

@jijimon.on_talk
def talk():    # section 5
    if not recruited(Species.Koromon) and not recruited(Species.Punimon) and back_dimension_portal != 0:
        if recruited(Species.Botamon) and recruited(Species.Yuramon):
            say(t5.u0)
            tamer.say(t5.u1)
            say(t5.u2)
            tamer.say(t5.u3)
            say(t5.u4)
            if not recruited(Species.Agumon):
                return
            jump_to_script(210, 51)
    if recruited(Species.Koromon) and not recruited(Species.Punimon):
        say(t5.u5)
        tamer.say(t5.u6)
        say(t5.u7)
        tamer.say(t5.u8)
        say(t5.u9)
        tamer.say(t5.u10)
        give(Item.ChainMelon)
        if engine.item_did_not_fit:
            if has(Item.SpikeClub, 99):
                return
            tamer.say(t5.u11)
            pick_item()
            take_picked(all=True)
            give(Item.ChainMelon)
        tamer.say(t5.u12)
        days_since_passed_out.set(0)
        recruit(Species.Punimon)
        return
    if engine.game_beaten and not recruited(Species.Botamon):
        say(t5.u13)
        tamer.say(t5.u14)
        say(t5.u15)
        tamer.say(t5.u16)
        say(t5.u17)
        recruit(Species.Botamon)
    if not recruited(Species.Agumon):
        return
    jump_to_script(210, 51)

@angemon.on_talk
def talk():    # section 6
    jump_to_script(211, 8)

@house.section(20)
def sec20():    # section 20
    camera.to(183, 221, speed=20)
    camera.arrived()
    wait(1000)
    partner.add(hp=9999)
    partner.add(mp=9999)
    engine.no_escape.clear()
    jijimon.play(29)
    wait(250)
    jijimon.say(t20.u0)
    jijimon.play(anim.idle)

@house.on_step(20)
def step20():    # section 71
    jump_to_script(212, 71)

@house.on_step(21)
def step21():    # section 72
    jump_to_script(212, 72)

@house.on_step(22)
def step22():    # section 73
    jump_to_script(212, 73)

@house.on_use(5)
def use5():    # section 85
    if not save_machine_explained:
        save_machine_explained.set()
        tamer.say(t85.u0)
        jijimon.face(tamer)
        tamer.face(jijimon)
        wait(250)
        jijimon.say(t85.u1)
        tamer.turn(0)
        wait(250)
        return
    if (engine.game_beaten or engine.new_game_plus_unlocked) and not engine.machine_new_explained:   # what saving the island added
        engine.machine_new_explained.set()
        jijimon.face(tamer)
        tamer.face(jijimon)
        wait(250)
        jijimon.say(text.ngplus.intro_1)
        jijimon.say(text.ngplus.intro_2)
        tamer.turn(0)
        wait(250)
    narrator.say(text.machine.ask)
    if engine.game_beaten or engine.new_game_plus_unlocked:   # more than the rite behind its row
        match narrator.choose(s=text.machine.save, c=text.machine.record, d=text.rite.menu, b=text.machine.exit):
            case "s":
                hide_hud()
                engine.new_game_plus.set(2)   # the machine's save screen
                call(Routine.save_machine)
                return
            case "c":
                hide_hud()
                engine.new_game_plus.set(3)   # the machine's battle registration
                call(Routine.save_machine)
                return
            case "d":
                if engine.game_beaten and engine.new_game_plus_unlocked:   # a New Game Plus run that saved the island again
                    if partner.level < Level.champion:
                        match narrator.choose(d=text.rite.menu_locked, r=text.rewind.menu, e=text.ngplus.menu, b=text.machine.exit):
                            case "d":
                                jump_to_script(212, 74)
                            case "r":
                                jump_to_script(212, 76)
                            case "e":
                                jump_to_script(212, 75)
                            case _:
                                return
                    else:
                        match narrator.choose(d=text.rite.menu, r=text.rewind.menu, e=text.ngplus.menu, b=text.machine.exit):
                            case "d":
                                jump_to_script(212, 74)
                            case "r":
                                jump_to_script(212, 76)
                            case "e":
                                jump_to_script(212, 75)
                            case _:
                                return
                elif engine.new_game_plus_unlocked:   # a New Game Plus run: the partner can be rewound
                    if partner.level < Level.champion:
                        match narrator.choose(d=text.rite.menu_locked, r=text.rewind.menu, b=text.machine.exit):
                            case "d":
                                jump_to_script(212, 74)
                            case "r":
                                jump_to_script(212, 76)
                            case _:
                                return
                    else:
                        match narrator.choose(d=text.rite.menu, r=text.rewind.menu, b=text.machine.exit):
                            case "d":
                                jump_to_script(212, 74)
                            case "r":
                                jump_to_script(212, 76)
                            case _:
                                return
                else:   # every run must save the island before it can restart
                    if partner.level < Level.champion:
                        match narrator.choose(d=text.rite.menu_locked, e=text.ngplus.menu, b=text.machine.exit):
                            case "d":
                                jump_to_script(212, 74)
                            case "e":
                                jump_to_script(212, 75)
                            case _:
                                return
                    else:
                        match narrator.choose(d=text.rite.menu, e=text.ngplus.menu, b=text.machine.exit):
                            case "d":
                                jump_to_script(212, 74)
                            case "e":
                                jump_to_script(212, 75)
                            case _:
                                return
            case _:
                return
    elif partner.level < Level.champion:   # greyed: choosing it, Jijimon says why not yet
        match narrator.choose(s=text.machine.save, c=text.machine.record, d=text.rite.menu_locked, b=text.machine.exit):
            case "s":
                hide_hud()
                engine.new_game_plus.set(2)   # the machine's save screen
                call(Routine.save_machine)
                return
            case "c":
                hide_hud()
                engine.new_game_plus.set(3)   # the machine's battle registration
                call(Routine.save_machine)
                return
            case "d":
                jump_to_script(212, 74)
            case _:
                return
    else:
        match narrator.choose(s=text.machine.save, c=text.machine.record, d=text.rite.menu, b=text.machine.exit):
            case "s":
                hide_hud()
                engine.new_game_plus.set(2)   # the machine's save screen
                call(Routine.save_machine)
                return
            case "c":
                hide_hud()
                engine.new_game_plus.set(3)   # the machine's battle registration
                call(Routine.save_machine)
                return
            case "d":
                jump_to_script(212, 74)
            case _:
                return

@tokomon.on_talk
def talk():    # section 7
    if not recruited(Species.Whamon) and ogre_fortress_cleared:
        say(t7.u0)
    elif invisible_bridge_rumor_heard and invisible_bridge_crossed:
        say(t7.u1)
    elif engine.prosperity >= 6:
        say(t7.u2)
    else:
        say(t7.u3)
    # Horizon: this house has no couch, so Tokomon offers the rest of the first house (218 section 82, routine 0x39)
    say(t7.u4)
    while True:
        match narrator.choose(a=t82.m1.o0, b=t82.m1.o1, c=t82.m1.o2, d=t82.m1.o3):
            case "a":
                engine.arg.set(1)
                call(Routine.rest)
                break
            case "b":
                engine.arg.set(2)
                call(Routine.rest)
                if engine.menu_result != 3:    # 3: the hour box was cancelled: back to the menu
                    break
            case "c":
                narrator.say(t82.u2)
                match narrator.choose(a=t82.m2.o0, b=t82.m2.o1):
                    case "a":
                        engine.arg.set(3)
                        call(Routine.rest)
                        if engine.menu_result != 3:
                            break
            case "d" | _:
                return
    if engine.menu_result == 1:    # woke early: an evolution is due
        narrator.say(t82.u4)
    elif engine.menu_result == 2:    # woke early: the lifetime is nearly over
        narrator.say(t82.u5)
    else:
        narrator.say(t82.u3)
    warp(Screen.jijimons_house_205, entry=1)
    return

@house.on_step(0)
def step0():    # section 51
    tamer.walk(-470, -1970, wait=False)
    if not recruited(Species.Agumon):
        warp(Screen.file_city_204, entry=2)
    if not recruited(Species.Angemon) and not recruited(Species.Monzaemon) and engine.prosperity < 50:
        if not recruited(Species.Birdramon):
            if recruited(Species.Vegiemon):
                warp(Screen.file_city_170, entry=2)
            if recruited(Species.Palmon):
                warp(Screen.file_city_169, entry=2)
            warp(Screen.file_city_168, entry=2)
        if recruited(Species.Vegiemon):
            warp(Screen.file_city_173, entry=2)
        if recruited(Species.Palmon):
            warp(Screen.file_city_172, entry=2)
        warp(Screen.file_city_171, entry=2)
    if not recruited(Species.Birdramon):
        if recruited(Species.Vegiemon):
            warp(Screen.file_city_176, entry=2)
        if recruited(Species.Palmon):
            warp(Screen.file_city_175, entry=2)
        warp(Screen.file_city_174, entry=2)
    if recruited(Species.Vegiemon):
        warp(Screen.file_city_179, entry=2)
    if recruited(Species.Palmon):
        warp(Screen.file_city_178, entry=2)
    warp(Screen.file_city_177, entry=2)

# the section table, in the order of the original header
sections(254, 54, 5, 6, 20, 71, 72, 73, 85, 7, 51)
