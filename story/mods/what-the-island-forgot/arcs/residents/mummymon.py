# Overdell Cemetery 35: Mummymon (recruit 334). By night, once Bakemon and Centarumon live in the city, he stands on the left
# lawn beside the round grave, coming apart; three Bandage hold him together and he asks to live in the city. No fight: he is
# talked to on touch (a talk handler on a slot he takes over from the base's Soulmon at (-1143, 977): the screen has no free
# slot on the original engine; the mist visitor owns slot 6, this takes slot 5). He keeps away from the mist, the departed
# partner's spirit (trigger 635) and the resident challenger Bakemon, who share the screen (see arcs/weather/cemetery-mist.py).
# By day nobody stands here (a trailing bandage to examine would need a use trigger the map does not have). He lives in the
# Clinic by day and on the upper square by night (city/mummymon-*.py); beaten later he waits in Overdell (arcs/challenges/mummymon.py).
from dw import *
from dw.base.overdell_cemetery import soulmon5
from ...state import challenger, CH_BAKEMON, MUMMYMON_MET

mummymon = take_over(soulmon5, species=Species.Mummymon, at=(-2169, 343), hp=2990, mp=3020, offense=395, defense=350, speed=300,
                     brain=295, bits=300, still=True,
                    when=(clock.hour >= 19 or clock.hour <= 6) and recruited(Species.Bakemon) and recruited(Species.Centarumon)
                    and not recruited(Species.Mummymon) and not trigger(635) and challenger != CH_BAKEMON and not weather.mist)


@mummymon.on_talk
def meet_mummymon():
    if not has(Item.Bandage, 3):
        if not trigger(MUMMYMON_MET):
            say(t("mummymon.cem.meet1"), t("mummymon.cem.meet2"), t("mummymon.cem.meet3"))
            trigger(MUMMYMON_MET).set()
            tamer.say(t("mummymon.cem.short.tamer"))
            say(t("mummymon.cem.short"))
        else:
            say(t("mummymon.cem.again"))
    else:
        if not trigger(MUMMYMON_MET):
            say(t("mummymon.cem.meet1"), t("mummymon.cem.meet2"), t("mummymon.cem.meet3"))
            trigger(MUMMYMON_MET).set()
        else:
            say(t("mummymon.cem.again"))
        if ask(yes=t("mummymon.cem.give"), no=t("mummymon.cem.keep")):
            take(Item.Bandage, 3)
            say(t("mummymon.cem.thanks1"), t("mummymon.cem.thanks2"), t("mummymon.cem.thanks3"))
            walk(-2100, -300)
            walk(-1500, -1200)
            walk(-900, -2000)
            walk(-663, -2500)
            leave()
            recruit(Species.Mummymon, prosperity=3)
