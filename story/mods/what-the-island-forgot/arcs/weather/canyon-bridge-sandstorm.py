# Great Canyon Bridge (screen 39, GCAN04): a second Ankylomon stands in the sandstorm (Panon's request), on the purple ring he marked on the
# lower-left rock, toward its upper-right so it stays more than 1000 units from the arrival at the Top Area bridge. The same visitor as the
# one at the Fortress Entrance (canyon-sandstorm.py): same stats, same fight, same Muscle Yam. It takes the screen's next free slot (2) and
# is there only in a sandstorm, so in any other weather nothing changes. It stays away once the Motor is broken (root1): Birdramon then waits
# here (arcs/canyon/birdramon.py) and the screen's heap has no room for both models.
from dw import *
from dw.base.great_canyon_bridge import bridge
from ...state import daily_gifts, root1

bridge_ankylomon = bridge.npc(Species.Ankylomon, at=(-2940, -1730), hp=3000, mp=3000, offense=450, defense=300, speed=150, brain=150, bits=900,
                              autotalk=True, flees=True, still=True,
                              when=not root1 and weather.sandstorm)


# The visitor fights as any wild Digimon (the open battle, fight()); a win has a 25 % chance of a stat item, one a game day,
# shared by all the weather visitors and counted in daily_gifts with Mushroomon and Pumpkinmon (see state.py).
TODAY = 88            # scratch: 1 when a weather visitor has given today
LEFT = 89             # scratch: the countdown
SAVED = 87            # scratch: daily_gifts counted down; then today's givers (0-7)
ME = 4                # A weather visitor's mark in daily_gifts (1 Mushroomon, 2 Pumpkinmon, 4 a weather visitor)


def gift_was_today():
    pstat(TODAY).set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    pstat(SAVED).set(daily_gifts)
    while pstat(SAVED) >= 8:
        if pstat(LEFT) == 0:
            break
        pstat(LEFT).sub(1)
        pstat(SAVED).sub(8)
    if pstat(LEFT) == 0 and pstat(SAVED) < 8:
        if pstat(SAVED) == 4 or pstat(SAVED) == 5 or pstat(SAVED) == 6 or pstat(SAVED) == 7:
            pstat(TODAY).set(1)
    else:
        pstat(SAVED).set(0)       # another day: nobody has given yet


def mark_given():
    gift_was_today()
    daily_gifts.set(0)
    pstat(LEFT).set(clock.day)
    pstat(LEFT).add(1)
    while pstat(LEFT) >= 1:
        daily_gifts.add(8)
        pstat(LEFT).sub(1)
    if pstat(SAVED) == 1 or pstat(SAVED) == 3 or pstat(SAVED) == 5 or pstat(SAVED) == 7:
        daily_gifts.add(1)
    if pstat(SAVED) == 2 or pstat(SAVED) == 3 or pstat(SAVED) == 6 or pstat(SAVED) == 7:
        daily_gifts.add(2)
    if pstat(SAVED) == 4 or pstat(SAVED) == 5 or pstat(SAVED) == 6 or pstat(SAVED) == 7:
        daily_gifts.add(4)
    daily_gifts.add(ME)


@bridge_ankylomon.on_talk
def visitor_fight():
    if fight() == "won":
        gift_was_today()
        if pstat(TODAY) == 0 and random.chance(25):
            give(Item.MuscleYam)
            if engine.item_did_not_fit:
                narrator.say("Your bag is full. Make some room first.")
            else:
                mark_given()
                narrator.say("Received a {item Item.MuscleYam}.")
