# File City's dock (script 162, step 4): after the party Whamon's menu has one stop more, Net Harbor's Dock. Before it, or
# without Whamon, the base's ferry answers as it always did. The way back is Hookmon's choice on the Dock (dock.py).
from dw import *
from dw.names import *
from dw.text import text
from dw.base.file_city_168 import city_168, whamon
from .state import *

t55 = text.s162.sec55


@city_168.on_step(4, when=trigger(PEACE) and recruited(Species.Whamon))
def whamon_ferry():
    tamer.run(2550, 650, wait=False)
    partner.run(2189, 545, wait=False)
    tamer.arrived()
    partner.arrived()
    tamer.turn(2128)
    partner.turn(2128)
    wait(250)
    if not whamon_ferry_explained:
        whamon_ferry_explained.set()
        whamon.say(t55.u0)
    whamon.say("Factorial Town, the beach cave... or Net Harbor?")
    match narrator.choose(a=t55.m0.o0, b=t55.m0.o1, n="To Net Harbor", c=t55.m0.o2):
        case "a":
            warp(Screen.factorial_town_152, entry=1)
        case "b":
            warp(Screen.secret_beach_cave_142, entry=2, then=61)
        case "n":
            whamon.say("Net Harbor? Get on. You fit.")
            warp(300, entry=0)
        case "c" | _:
            pass
    partner.run(1184, 316, wait=False)
    wait(500)
    tamer.run(1556, 348)
    partner.arrived()
    camera.on(tamer, speed=10)
    camera.arrived()
