# 97, the Ice Sanctuary's statue room (§3.7, §5.5): once Angemon is awake the voice that woke it ("You who seek my
# soul") is heard again, from under the pedestal, and the pedestal is the way down to the Wall of Hearts (310; 311, the
# melted wall, after "Stay"). The hidden hall 104 is not the way in: the post-game's Machinedramon stands there always.
from dw import *
from dw.base.ice_sanctuary_97 import sanctuary, slot0
from ...state import root3, vault_kept, thaw_told


# The band across the corridor (step 1) is also the only way on to the Sanctuary proper (BlueMeramon, the gym): the way
# down is offered until the tamer has answered, and never again stands in the way afterwards.
@sanctuary.on_step(1, when=recruited(Species.Angemon) and not root3 and not vault_kept)
def the_voice_below():
    narrator.say("From under the pedestal, a cold voice:", "\"Deeper... The hearts are kept deeper...\"")
    tamer.say("There's more down there! Let's go, {partner}!")
    warp(310, entry=0)

@sanctuary.on_step(1, when=root3 and not thaw_told)
def to_the_door():
    warp(311, entry=0)


# The pedestal's awakening (93:5) runs while Angemon is not recruited: talking to the statue, and on every climb back up
# from 98 once the voice was heard (94:51 warps here with then=5). After "Stay" Angemon is unrecruited on purpose (it keeps
# the door on 311 until it comes home by itself, city/jijimons-house.py), so the awakening must not run again and send it
# to the city at once.
@slot0.on_talk(when=root3 and not recruited(Species.Angemon))
def keeps_the_door_below():
    return
