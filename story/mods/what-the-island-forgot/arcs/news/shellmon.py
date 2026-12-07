# File City's lower town, Shellmon the newsman (script 163, §3.8): each root broken makes the news once, the next time
# the tamer talks to Shellmon; then its own talk. Kiwimon's "Missing" notice runs once Myotismon is freed, until it is
# recruited, so a tamer who has already walked the Galleries knows to go back (arcs/residents/kiwimon.py). Once Birdramon has
# joined the city, the news of a lone lookout on the Great Canyon ledge is what sends the tamer to Hawkmon (arcs/residents/hawkmon.py).
from dw import *
from dw.names import *
from dw.base.file_city_180 import shellmon
from ...state import root1, root2, root3, m3_archive, news_r1, news_r2, news_r3, news_m3, news_kiwimon, news_hawkmon
# The same issues are also read on File City's board (arcs/news/board.py), which sets the same flags: keep both in step.

@shellmon.on_talk(when=shellmon_newspaper_started and root1 and not news_r1)
def canyon_sinking():
    say("Extra, extra! Shell News! \"Great Canyon sinking!\"", "The high ground drops a little every night. Pretty clever of me to notice, huh?")
    news_r1.set()

@shellmon.on_talk(when=shellmon_newspaper_started and root2 and not news_r2)
def doors_open():
    say("Extra, extra! Shell News! \"Myotismon closes his collection!\"", "The famous bones are laid to rest under the mansion.",
        "Nobody knows why. Except me, of course.")
    news_r2.set()

@shellmon.on_talk(when=shellmon_newspaper_started and root3 and not news_r3)
def freezeland_thaw():
    say("Extra, extra! Shell News! \"Freezeland thaw?\"", "Mr. M, interviewed by yours truly: \"I can go home.\"")
    news_r3.set()

@shellmon.on_talk(when=shellmon_newspaper_started and m3_archive and not news_m3)
def what_the_factory_remembers():
    say("Shell News Special! \"What the Factory remembers!\"", "Andromon's archive tells the whole war. Read all about it!")
    news_m3.set()

@shellmon.on_talk(when=shellmon_newspaper_started and myotismon_freed and not recruited(Species.Kiwimon) and not news_kiwimon)
def kiwimon_missing():
    say("Extra, extra! Shell News! \"Missing: Kiwimon!\"", "Last seen heading into the Galleries, looking for a meal.",
        "Hungry and lost, if you ask me.")
    news_kiwimon.set()

@shellmon.on_talk(when=shellmon_newspaper_started and recruited(Species.Birdramon) and not recruited(Species.Hawkmon) and not news_hawkmon)
def hawkmon_ledge():
    say("Extra, extra! Shell News! \"A lone lookout on the canyon ledge!\"", "Ever since Birdramon moved to the city, a small bird sits on the ledge at the canyon's entrance, watching everything.",
        "Nobody has asked it what it sees yet. Go on, ask!")
    news_hawkmon.set()
