# 160, Factorial Town, the wrecked computer room, after the ending (NEW DIGIMON on): the machines have
# rebuilt Machinedramon, and it waits where Giromon stood. Ready from the ending and again 20 days after each win; its
# clock is garurumon_promise_days (README.md: a daily counter the original reads only while Garurumon's fair duel is
# pending), set to 0 by a win; a lost fight leaves it, so the rematch is there on the next visit. 158's door leads here
# while it waits (machinedramon-door.py); Andromon tells of it (machinedramon-andromon.py). The sheet is the original's
# Machinedramon: HP and MP 9999, Offense 999, Defense, Speed and Brains 800, 9999 bits, no item (its drop chance is 0 %).
# Presence can test only saved state, so with NEW DIGIMON off (the base's door can lead here) it leaves on entering and
# Giromon stays: the original room.
from dw import *
from dw.names import *
from dw.base.factorial_town_160 import town, giromon
from ...state import MACHINEDRAMON_HERE

machinedramon = town.npc(Species.Machinedramon, at=(1257, 479), when=trigger(50) and factory_giromon_beaten and garurumon_promise_days >= 20,
                         hp=9999, mp=9999, offense=999, defense=800, speed=800, brain=800, bits=9999,
                         still=True, range=0, autotalk=False)


# Giromon (powered down here since the town reopened) is not in the room while Machinedramon is.
@town.on_enter(when=trigger(50))
def giromon_is_gone():
    pstat(MACHINEDRAMON_HERE).set(0)        # a stale value (the hunters share this scratch pstat) must not pass
    if trigger(50) and factory_giromon_beaten and garurumon_promise_days >= 20:
        raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
        if engine.arg != 0:
            pstat(MACHINEDRAMON_HERE).set(1)
            giromon.leave()
        else:
            machinedramon.leave()


# Only when the room was entered with the rebuilt Machinedramon in it (MACHINEDRAMON_HERE, set on entering): a game beaten
# before Giromon is the room's first fight, which sets factory_giromon_beaten in this very visit, and the NPC was not
# spawned then (the scene played on a missing Machinedramon: no model, an instant fight, Giromon gone).
@town.on_step(0, when=trigger(50) and factory_giromon_beaten and garurumon_promise_days >= 20)
def machinedramon_rebuilt():
    if pstat(MACHINEDRAMON_HERE) != 0:
        pstat(MACHINEDRAMON_HERE).set(0)
        raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
        if engine.arg != 0:
            tamer.face(machinedramon)
            partner.face(machinedramon)
            camera.to(1257, 479, speed=20)
            camera.arrived()
            narrator.say("Sparks crawled over the wrecked machines...")
            machinedramon.play(28)
            sound(8, 6)
            wait(1500)
            tamer.say("Machinedramon?! The machines rebuilt it!")
            if partner.species == Species.Chaosdramon:      # Analogman's prototype knows the Chaos Lord: no fight, it waits
                narrator.say("Machinedramon's eyes scanned {partner}...", "Then its engines went quiet.")
                tamer.say("It won't fight you, {partner}. It knows what you are.")
                wait(1000)
                warp(Screen.factorial_town_158, entry=1)     # out by the room's own exit: no step loop on the trigger
            elif fight(machinedramon, escape=False) == "won":
                machinedramon.play(43, wait=True)
                machinedramon.leave()
                garurumon_promise_days.set(0)
                tamer.say("It's down... But this factory never stops.")
            camera.on(tamer, speed=10)
            camera.arrived()
