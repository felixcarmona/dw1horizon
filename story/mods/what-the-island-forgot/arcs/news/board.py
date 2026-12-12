# File City's Shell News board (script 208, the library the board's use tile jumps to): the two issues Horizon adds that
# have a use (Kiwimon, the lone lookout) are printed there, and only there (Shellmon does not tell them). Each one the
# tamer has not read yet is shown first, one after another, and sets its flag; then the original issues follow. The lone
# lookout's news is what sends the tamer to Hawkmon (arcs/residents/hawkmon.py).
from dw import *
from dw.names import *
from ...state import news_kiwimon, news_hawkmon

lib = script(208)                 # no screen of the Screen list

@lib.on_use(2, when=shellmon_newspaper_started)
def board_news():
    # Issues 9 and 10 are laid out like the board's own pages: "Shell News No. N", a title, then short rows.
    if myotismon_freed and not recruited(Species.Kiwimon) and not news_kiwimon:
        news_kiwimon.set()
        narrator.say(page("Shell News No. 9", "Missing Digimon!", "Kiwimon was last seen heading", "into the Drill Tunnel looking for his",
                          "favorite meal, moldy meat. But he", "never got back. He must be starving!"))
    if recruited(Species.Birdramon) and not recruited(Species.Hawkmon) and not news_hawkmon:
        news_hawkmon.set()
        narrator.say(page("Shell News No. 10", "A Lone Lookout!", "Since Birdramon moved to the", "city, a small bird sits on the",
                          "ledge at the Great Canyon", "entrance, watching everything.", "Nobody has asked it what it",
                          "sees yet. We need to know!"))
