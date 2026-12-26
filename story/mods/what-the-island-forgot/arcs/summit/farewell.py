# 236/237, File City, the farewell. After the game's own ending the Analogman cycle starts at once (NEW DIGIMON on), and
# with the Grey Lord's doors opened (root2) Jijimon tells it before the game's own farewell.
from dw import *
from dw.text import text
from dw.names import *
from dw.base.file_city_236 import city_236, jijimon, greymon, airdramon
from ...state import root2

t51 = text.s192.sec51

# The game's own summit (one or two roots broken) ends with the original's station roll. With NEW DIGIMON on the
# post-game is the Analogman cycle instead, which the game's own ending starts: no station, Analogman back the
# next day, Machinedramon ready at once. This farewell runs after either ending; only the game's own leaves a station
# open with the clock at 0 and Koromon not recruited.
@city_236.section(51, when=engine.game_beaten and back_dimension_portal != 0 and days_since_passed_out == 0 and not recruited(Species.Koromon))
def the_cycle_after_the_games_ending():
    raw.call_digimon_routine(DigimonRoutine.new_digimon_check)
    if engine.arg != 0:
        back_dimension_portal.set(0)
        days_since_passed_out.set(19)
        if garurumon_promise_days < 20:
            if recruited(Species.Garurumon) or not garurumon_duel_promised:
                garurumon_promise_days.set(20)

@city_236.section(51, when=root2)
def what_changed():
    jijimon.say("They say the Grey Lord's doors stand open now.")
