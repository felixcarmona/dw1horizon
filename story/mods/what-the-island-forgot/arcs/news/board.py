# File City's Shell News board (script 208, the library the board's use tile jumps to): the issues Horizon adds are printed
# there too. Each one the tamer has not read yet (the same conditions and flags as Shellmon's talk, arcs/news/shellmon.py) is
# shown first, one after another, and sets its flag; then the original issues follow. Reading it here or from Shellmon is
# the same: it is told once, and the lone lookout's news is what sends the tamer to Hawkmon (arcs/residents/hawkmon.py).
from dw import *
from dw.names import *
from ...state import root1, root2, root3, m3_archive, news_r1, news_r2, news_r3, news_m3, news_kiwimon, news_hawkmon

lib = script(208)                 # no screen of the Screen list

@lib.on_use(2, when=shellmon_newspaper_started)
def board_news():
    if root1 and not news_r1:
        narrator.say("Extra, extra! Shell News! \"Great Canyon sinking!\"", "The high ground drops a little every night. Pretty clever of me to notice, huh?")
        news_r1.set()
    if root2 and not news_r2:
        narrator.say("Extra, extra! Shell News! \"Myotismon closes his collection!\"", "The famous bones are laid to rest under the mansion.",
                     "Nobody knows why. Except me, of course.")
        news_r2.set()
    if root3 and not news_r3:
        narrator.say("Extra, extra! Shell News! \"Freezeland thaw?\"", "Mr. M, interviewed by yours truly: \"I can go home.\"")
        news_r3.set()
    if m3_archive and not news_m3:
        narrator.say("Shell News Special! \"What the Factory remembers!\"", "Andromon's archive tells the whole war. Read all about it!")
        news_m3.set()
    if myotismon_freed and not recruited(Species.Kiwimon) and not news_kiwimon:
        narrator.say("Extra, extra! Shell News! \"Missing: Kiwimon!\"", "Last seen heading into the Galleries, looking for a meal.",
                     "Hungry and lost, if you ask me.")
        news_kiwimon.set()
    if recruited(Species.Birdramon) and not recruited(Species.Hawkmon) and not news_hawkmon:
        narrator.say("Extra, extra! Shell News! \"A lone lookout on the canyon ledge!\"", "Ever since Birdramon moved to the city, a small bird sits on the ledge at the canyon's entrance, watching everything.",
                     "Nobody has asked it what it sees yet. Go on, ask!")
        news_hawkmon.set()
