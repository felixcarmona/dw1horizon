# Dragon Eye Lake (screen 8, the shore): Tortomon (species 261, a Champion) is walking, very slowly, toward the city and does not
# know it yet. He is on the shore at three different points on three different days, each time a little farther along; the
# third day he is asked to come along. Stage 0 (nothing said): the point (-1200, -200); after the first talk (TORTOMON_TALK1): (300, -500);
# after the second (TORTOMON_TALK2): (1800, 200). The next point stands only on a different game day than the last talk: the
# day of the talk is saved in the wide register w5 (a game day + 1) and the screen's setup, which cannot read it, shows the next
# point at any hour of that day; on_enter sends him away when the saved day is still today (his second talk the same visit says
# "ask me tomorrow"). He stands still on his idle clip. He is not a challenger and fights nobody.
# Agreed ("Come along"): he leaves the shore and walks to the city for three days or more; he joins on the first entry of the city on
# or after the third day (city/tortomon-square.py). The lake's own code (chest, Digimushrooms, vending machine, sign) is untouched.
from dw import *
from ...state import TORTOMON_TALK1, TORTOMON_TALK2, TORTOMON_AGREED

lake = screen(Screen.dragon_eye_lake_8)

tortomon1 = lake.npc(Species.Tortomon, at=(-1200, -200), range=0, still=True, autotalk=False, when=not trigger(TORTOMON_TALK1))
tortomon2 = lake.npc(Species.Tortomon, at=(300, -500), range=0, still=True, autotalk=False, when=trigger(TORTOMON_TALK1) and not trigger(TORTOMON_TALK2))
tortomon3 = lake.npc(Species.Tortomon, at=(1800, 200), range=0, still=True, autotalk=False, when=trigger(TORTOMON_TALK2) and not trigger(TORTOMON_AGREED))

GONE = 84      # scratch: today's number, counted down (the daily gifts' trick: a saved number is compared with constants only)
COUNT = 85     # scratch: how far w5 was counted down, to put it back
DAYS = 86      # scratch: the game days since the saved day, modulo 30 (0 = today; the day itself is never saved: today 1-30, 0 never)


def days_since():
    pstat(GONE).set(clock.day)
    pstat(GONE).add(1)
    pstat(COUNT).set(0)
    while pstat(GONE) >= 1:
        if w5 == 0:
            break
        pstat(GONE).sub(1)
        raw.sub_w(w5, 1)
        pstat(COUNT).add(1)
    if w5 >= 1:                  # the saved day is later in the month than today: it wrapped
        pstat(GONE).set(30)
        while w5 >= 1:
            raw.sub_w(w5, 1)
            pstat(GONE).sub(1)
            pstat(COUNT).add(1)
    while pstat(COUNT) >= 1:
        raw.add_w(w5, 1)
        pstat(COUNT).sub(1)
    pstat(DAYS).set(pstat(GONE))


def save_today():
    raw.set_wreg(w5, 0)
    pstat(GONE).set(clock.day)
    pstat(GONE).add(1)
    while pstat(GONE) >= 1:
        raw.add_w(w5, 1)
        pstat(GONE).sub(1)


@lake.on_enter(when=trigger(TORTOMON_TALK1) and not trigger(TORTOMON_AGREED))
def tortomon_moves_on_tomorrow():
    days_since()
    if pstat(DAYS) == 0:
        if not trigger(TORTOMON_TALK2):
            tortomon2.leave()
        else:
            tortomon3.leave()


def lake_talk():
    days_since()
    if not trigger(TORTOMON_TALK1):
        say(t("tortomon.lake.1a"), t("tortomon.lake.1b"))
        trigger(TORTOMON_TALK1).set()
        save_today()
    elif pstat(DAYS) == 0:
        say(t("tortomon.lake.today"))
    elif not trigger(TORTOMON_TALK2):
        say(t("tortomon.lake.2a"), t("tortomon.lake.2b"))
        trigger(TORTOMON_TALK2).set()
        save_today()
    else:
        say(t("tortomon.lake.3a"), t("tortomon.lake.3b"))
        if ask(yes=t("tortomon.lake.come"), no=t("tortomon.lake.never")):
            say(t("tortomon.lake.go"))
            trigger(TORTOMON_AGREED).set()
            save_today()
            leave()


@tortomon1.on_talk
def talk_at_first_point():
    lake_talk()


@tortomon2.on_talk
def talk_at_second_point():
    lake_talk()


@tortomon3.on_talk
def talk_at_third_point():
    lake_talk()
