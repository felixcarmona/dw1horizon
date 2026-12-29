# 37, the Great Canyon Top Area, east edge (step trigger 0): the game's own handler leads to Great Canyon 127 only while the canyon lift
# has not been ridden (flag 180), and its maphead stands Shellmon there only while the fortress lift was ridden back down (flag 181).
# Riding the fortress lift up, or the canyon lift Roof to 366 and "Down 2", leaves 180 set and 181 clear, which sent the tamer to
# bridge 39 where Shellmon is only a far decoration. With the Motor broken and the plea heard he is recruited on 127 by every way
# up: the edge leads there and sets 181, so the original maphead stands him on his rock (his own talk recruits him).
from dw import *
from dw.names import *
from dw.base.great_canyon_top_area_37 import area
from ...state import root1

@area.on_step(0, when=root1 and shellmon_plea_heard and not recruited(Species.Shellmon))
def to_shellmon():
    tamer.walk(4173, 2349, wait=False)
    ogre_fortress_elevator_ridden.set()
    warp(Screen.great_canyon_127, entry=0)
