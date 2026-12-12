# File City's Shell News board (script 208, the library the board's use tile jumps to): the two issues Horizon adds that
# have a use (Kiwimon, the lone lookout) are printed there too. Each one the tamer has not read yet (the same conditions and flags as Shellmon's talk, arcs/news/shellmon.py) is
# shown first, one after another, and sets its flag; then the original issues follow. Reading it here or from Shellmon is
# the same: it is told once, and the lone lookout's news is what sends the tamer to Hawkmon (arcs/residents/hawkmon.py).
from dw import *
from dw.names import *
from ...state import news_kiwimon, news_hawkmon

lib = script(208)                 # no screen of the Screen list

@lib.on_use(2, when=shellmon_newspaper_started)
def board_news():
    if myotismon_freed and not recruited(Species.Kiwimon) and not news_kiwimon:
        narrator.say("Extra, extra! Shell News! \"Missing: Kiwimon!\"", "Last seen heading into the Galleries, looking for a meal.",
                     "Hungry and lost, if you ask me.")
        news_kiwimon.set()
    if recruited(Species.Birdramon) and not recruited(Species.Hawkmon) and not news_hawkmon:
        narrator.say("Extra, extra! Shell News! \"A lone lookout on the canyon ledge!\"", "Ever since Birdramon moved to the city, a small bird sits on the ledge at the canyon's entrance, watching everything.",
                     "Nobody has asked it what it sees yet. Go on, ask!")
        news_hawkmon.set()
