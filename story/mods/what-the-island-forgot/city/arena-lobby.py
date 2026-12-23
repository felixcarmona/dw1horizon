# The Arena lobby, both of its screens: 208 until the ending, 223 after it (every way in loads 223 once engine.game_beaten is
# set, and there Airdramon and MetalGreymon stand beside Greymon). Kotemon (Ogre Fortress) trains here by day once beaten where
# it swings alone. Kotemon stands on 208 only: 223 has no heap for
# its 87 KB model next to Airdramon and MetalGreymon (195 KB needed, 192 KB free), so after the ending it trains at the Ogre
# Fortress gate instead (arcs/residents/kotemon.py), every day.
# Kotemon offers a spar, as often as asked (100 bits a win, 150 with the battle bonus; less than a wild fight). A battle starts
# only once every bystander on screen has walked off it (BTL_handleBattleIntro): Greymon behind its desk cannot, and the lobby's
# battles never began; Greymon steps out for the spar, and the spar ends by loading the screen again at entry 2 (clear of
# Kotemon, on no step tile), which puts Greymon back at its desk. Kotemon is the only resident here by day, so no never-spawned
# NPC is sent off (leave() on one crashes).
from dw import *
from dw.base.arena_lobby_208 import lobby_208 as lobby208, greymon as greymon208
from dw.base.arena_lobby_223 import lobby_223 as lobby223, greymon as greymon223

# Keep its body box clear of entry 2 at (482, 165), the desk and the route to the door.
kotemon208 = lobby208.npc(Species.Kotemon, at=(850, -650), behaves_like=greymon208, bits=100, when=recruited(Species.Kotemon) and clock.hour < 20)
# Hagurumon runs the online link (docs/handoff/online-battles-plan.md 2.9), on both screens: the smallest model (5 bones).
# It stands against the west wall, the same point on both floors. At (-650, 650) it sat in the neck between entry 3's
# bay and the floor: a flood with a large partner's body (radius 250, tools/maps/reach.py) from entry 2 no longer reached entry 3.
# At (-1050, -250) every entry stays reachable from every other with the tamer (radius 100) and with radius 250.
online208 = lobby208.npc(Species.Hagurumon, at=(-1050, -250), behaves_like=greymon208)
online223 = lobby223.npc(Species.Hagurumon, at=(-1050, -250), behaves_like=greymon223)


@kotemon208.on_talk
def talk():
    say("A thousand swings at the Ogre Fortress, and you still beat me.", "So I teach here now, and I wait for a tournament day.")
    if ask(yes="Let's spar", no="Not now"):
        greymon208.leave()                # it always stands here; leave() needs an NPC that was spawned
        if fight(kotemon208) == "won":
            say("Good! Now back to my thousand swings. Come back whenever you want another round.")
        else:
            say("Your guard dropped. Come back stronger.")
        warp(Screen.arena_lobby_208, entry=2)    # Greymon is back at its desk (without it the desk's text has no speaker)


# The online link: the menu lives in the library script 203 (city/online-link.py); script 168 has no room for it.
@online208.on_talk
def talk():
    pstat(240).set(0x80)      # the library's guard: the link's status first
    jump_to_script(203, 1)


@online223.on_talk
def talk():
    pstat(240).set(0x80)
    jump_to_script(203, 2)
