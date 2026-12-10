# 158, Factorial Town: while the rebuilt Machinedramon waits (machinedramon.py; NEW DIGIMON on), the door leads to its
# room (160), whatever the town's state; otherwise the base's door (159 once the town reopened and the city has a cook,
# else 160).
from dw import *
from dw.names import *
from dw.base.factorial_town_158 import town


@town.on_use(1, when=trigger(50) and factory_giromon_beaten and garurumon_promise_days >= 20)
def to_machinedramon():
    raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
    if engine.arg != 0:
        swing_door(1)
        sound(8, 2)
        wait(1000)
        tamer.walk(-1999, 800, wait=False)
        warp(Screen.factorial_town_160, entry=0)
