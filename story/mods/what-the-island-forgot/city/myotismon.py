# Myotismon on File City's top map (script 162), from 00:00 to 05:00: it stands in slot 2 of the twelve screens, where
# Andromon used to (who it is and where: content/maps/TWNA02.json, screen 13; when: L231 in story/base/maphead/hooks.py). Its talk
# and card duel are in the dispenser's library (script 219 section 55, city/myotismon-talk.py): script 162 has no room for them.
from dw import *
from dw.base.file_city_168 import myotismon
from ..state import root2

@myotismon.on_talk(when=root2)     # it stands there only after root2 (L231)
def talk():
    engine.arg.set(14)      # the library's argument
    jump_to_script(219, 55)
