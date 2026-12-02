# 359, the Guard House: the Works' watch post. Knightmon, who guarded a door to nothing on Mt. Infinity, has a wall to guard now.
from dw import *
from dw.names import date_year
from ..state import new_challenger, CH_KNIGHTMON

guard_house = new_screen(359, map="build/what-the-island-forgot-maps/screens/BARR03.MAP")
knightmon = guard_house.npc(Species.Knightmon, at=(-500, -400), range=0, when=recruited(Species.Knightmon))


# Knightmon's service: for 10000 bits it drills the partner for one hour (the clock moves on an hour, as with Centarumon's
# rest) and the partner learns the technique brains training would teach it next (digimon routine brains_lesson: the
# brains gym's own pick from its specialties and its own technique list, without the gym's roll). It saves time and adds no
# power. With nothing left that brains training could teach, it is refused without charge.
@knightmon.on_talk
def talk():
    if clock.hour >= 20 or clock.hour < 5:
        say("Night watch. The map on the wall is the whole island, every road you have walked.")
    else:
        say("My oath outlived my door. This post watches the stairs.", "Nobody comes up that I do not see.")
    say("For 10000 Bits I drill your partner for one hour.", "It learns the technique the brains gym would teach it next.")
    if not ask(yes="Drill it", no="No thanks"):
        return
    if bits < 10000:
        say("Ten thousand Bits. Not one less.")
        return
    raw.call_digimon_routine(DigimonRoutine.brains_lesson)
    if engine.arg == 255:
        say("No drill of mine can teach your partner more.")
        return
    take(bits=10000)
    say("One hour of drills. Well done.", t("knightmon.lesson.learned"))    # {move 254}: the technique (engine.arg)
    raw.store_date(date_year)
    raw.add_minutes_to_date_at(date_year, 60)
    raw.advance_to_date_at(date_year)
    warp(359, entry=0)


# Resident challenges (content/tables/resident-challenges.json): the day Knightmon is out waiting at its old
# spot, it is not here.
@guard_house.on_enter
def challenger_out_knightmon():
    engine.music_mode.set(0)
    music(28)                     # File City's, as on the city's own screens
    if new_challenger == CH_KNIGHTMON:
        knightmon.leave()
