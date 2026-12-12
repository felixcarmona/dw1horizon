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
            dws(r'''set_textbox_size(entity(0), 21, 10); show_textbox(page(text("what-the-island-forgot.6458bc48"), text("what-the-island-forgot.72cc1b8a"), text("what-the-island-forgot.69f98744"), text("what-the-island-forgot.c5879509"), text("what-the-island-forgot.0e34eecd"), text("what-the-island-forgot.ab04589e"), text("what-the-island-forgot.a3557309"), text("what-the-island-forgot.f6154318"))); fadeout_hud(0);''')
            match narrator.choose(back="Back", stop="Stop reading"):
                case "stop":
                    dws("return;")
            if not (myotismon_freed and not recruited(Species.Kiwimon)):
                break
            dws(r'''set_textbox_size(entity(0), 21, 10); show_textbox(page(text("what-the-island-forgot.17fa2593"), text("what-the-island-forgot.69346881"), text("what-the-island-forgot.2a8fe06c"), text("what-the-island-forgot.fed8682e"), text("what-the-island-forgot.9ecc8c95"), text("what-the-island-forgot.6a8225f5"))); fadeout_hud(0);''')
            match narrator.choose(back="Back", next="Next", stop="Stop reading"):
                case "stop":
                    dws("return;")
                case "back":
                    break
    elif myotismon_freed and not recruited(Species.Kiwimon):
        dws(r'''set_textbox_size(entity(0), 21, 10); show_textbox(page(text("what-the-island-forgot.17fa2593"), text("what-the-island-forgot.69346881"), text("what-the-island-forgot.2a8fe06c"), text("what-the-island-forgot.fed8682e"), text("what-the-island-forgot.9ecc8c95"), text("what-the-island-forgot.6a8225f5"))); fadeout_hud(0);''')
        match narrator.choose(back="Back", stop="Stop reading"):
            case "stop":
                dws("return;")
