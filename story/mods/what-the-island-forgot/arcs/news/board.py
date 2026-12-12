# File City's Shell News board (script 208, the library the board's use tile jumps to): Horizon's issues No. 9 (the missing
# Kiwimon) and No. 10 (the lone lookout) are pages of the board's own reading loop (story/base/zones/libraries/s208), shown
# while their conditions hold. Reading the board is what sets the flags the rest of the story waits for: the lone lookout's
# news is what sends the tamer to Hawkmon (arcs/residents/hawkmon.py).
from dw import *
from dw.names import *
from ...state import news_kiwimon, news_hawkmon

lib = script(208)                 # no screen of the Screen list

@lib.on_use(2, when=shellmon_newspaper_started)
def board_news():
    # The board reads newest first: No. 10, then No. 9, then Back goes on into the original issues (the base's own loop).
    if myotismon_freed and not recruited(Species.Kiwimon):
        news_kiwimon.set()
    if recruited(Species.Birdramon) and not recruited(Species.Hawkmon):
        news_hawkmon.set()
        while True:
            dws(r'''set_textbox_size(entity(0), 21, 10); show_textbox(page(text("shellnews.n10.0"), text("shellnews.n10.1"), text("shellnews.n10.2"), text("shellnews.n10.3"), text("shellnews.n10.4"), text("shellnews.n10.5"), text("shellnews.n10.6"), text("shellnews.n10.7"))); fadeout_hud(0);''')
            match narrator.choose(back="Back", stop="Stop reading"):
                case "stop":
                    dws("return;")
            if not (myotismon_freed and not recruited(Species.Kiwimon)):
                break
            dws(r'''set_textbox_size(entity(0), 21, 10); show_textbox(page(text("shellnews.n9.0"), text("shellnews.n9.1"), text("shellnews.n9.2"), text("shellnews.n9.3"), text("shellnews.n9.4"), text("shellnews.n9.5"))); fadeout_hud(0);''')
            match narrator.choose(back="Back", next="Next", stop="Stop reading"):
                case "stop":
                    dws("return;")
                case "back":
                    break
    elif myotismon_freed and not recruited(Species.Kiwimon):
        dws(r'''set_textbox_size(entity(0), 21, 10); show_textbox(page(text("shellnews.n9.0"), text("shellnews.n9.1"), text("shellnews.n9.2"), text("shellnews.n9.3"), text("shellnews.n9.4"), text("shellnews.n9.5"))); fadeout_hud(0);''')
        match narrator.choose(back="Back", stop="Stop reading"):
            case "stop":
                dws("return;")
