# 313, the Infinity Engine room with the three roots broken (§3.9): the lights are dead and the program spits errors.
# The third notebook is read here too, and Devimon waits here as in the lit room (infinity-engine.py).
from dw import *
from dw.text import text
from dw.names import *
from ...state import new_challenger, new_challenge_tried, CHALLENGE_ARMED, CHALLENGE_BEATEN, CH_KNIGHTMON, notebook3, m5_notebook, m6_notebook, root2, devimon_fought

dark_room = new_screen(313, map="build/what-the-island-forgot-maps/screens/INFE02.MAP")
# Mt. Infinity's own Devimon fight (MGEN06 slot 5), moved here: its stats, not the species' plain wild row.
devimon = dark_room.npc(Species.Devimon130, at=(1000, 800), range=0, hp=6800, mp=6000, offense=780, defense=550,
                     speed=340, brain=250, bits=4800, when=root2 and mt_infinity_devimon_beaten and not devimon_fought)
t53 = text.s194.sec53

@devimon.on_talk(scene=True)
def the_debt_is_paid():
    face(tamer)
    tamer.face(devimon)
    say("Heh heh heh... The debt's paid. Nothing stops us now.")
    if ask(yes="Fight", no="Not now"):
        say(t53.u2)
        if fight(devimon, escape=False) != "won":
            return                # a lost battle wakes the tamer in Jijimon's house: Devimon waits here still
        say(t53.u3)
        devimon_fought.set()
        leave()

@dark_room.on_enter
def the_third_notebook():
    music(27)                     # Mt. Infinity's
    if not notebook3:
        tamer.say("It's all dark... Those red lights keep blinking. Something's broken.")
        if m5_notebook or m6_notebook:
            tamer.say("A notebook, in the same handwriting.")
        else:
            tamer.say("A notebook... It's in human writing!")
        tamer.say("\"The door opens from the other side. I have no other side.\"", "\"Then I will make the island my other side.\"")
        notebook3.set()
        tamer.say("The canyon, the mansion, the ice... They were all feeding this.", "And now there's nothing left to feed it.")


# Knightmon (post-game recruit) waits in front of the empty door, at the end of Mt. Infinity: it guards a door to nothing.
# The hardest fight of the residents, above the mountain's wild Digimon. Its home is the Guard House (district/guard-house.py).
# Resident challenges (content/tables/resident-challenges.json): once the game is beaten, the day Knightmon is the challenger
# and has not been beaten yet it waits here, stronger; any other day it is home. The dark room (313) has its own copy.
knightmon_dark = dark_room.npc(Species.Knightmon, at=(0, 1600), hp=4500, mp=5000, offense=720, defense=380, speed=300, brain=300, bits=2000,
                     range=0, still=True, when=not recruited(Species.Knightmon) or new_challenger == CH_KNIGHTMON, alone=not recruited(Species.Knightmon) or new_challenger == CH_KNIGHTMON)




def challenge_knightmon_dark():
    if new_challenger != CH_KNIGHTMON:
        say(t("challenge.home"))
        leave()
    else:
        if new_challenge_tried:
            say(t("knightmon.challenge.retry"))
        else:
            say(t("knightmon.challenge.intro1"), t("knightmon.challenge.intro2"))
        say(t("challenge.noitems"))
        if ask(yes=t("challenge.yes"), no=t("challenge.no")):
            new_challenge_tried.set()
            pstat(CHALLENGE_ARMED).set(2)
            if fight(knightmon_dark, escape=False) == "won":       # a lost one wakes the tamer at Jijimon's: it waits here all day
                say(t("knightmon.challenge.won"))
                give(Item.Protection)
                give(bits=4000)
                narrator.say(t("knightmon.challenge.reward"))
                new_challenger.add(CHALLENGE_BEATEN)
                run(250, 2100)
                leave()


@knightmon_dark.on_talk
def talk():
    if recruited(Species.Knightmon):
        challenge_knightmon_dark()
    else:
        say("Halt. Nobody passes.")
        tamer.say("Passes what? There's nothing behind you.")
        if fight(knightmon_dark, escape=False) == "won":
            say("My post is gone, but my oath is not. Name a wall and I will guard it.")
            walk_away(-250, 1000, looks=3)
            send_to_city(line="Knightmon joined the city!", species=Species.Knightmon, camera=False)
