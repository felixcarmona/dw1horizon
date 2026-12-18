# Path Thru Mt. Panorama (screen 18, MIHA00): the stationary Goblimon in the middle of the path, the one at (-279, -1325), is gone (Panon's
# request): the day one (slot 0) and the night one (slot 4). The other Goblimon (412, -1867) and the Aruraumon and Gotsumon patrols stay.
from dw import *
from dw.base.path_thru_mt_panorama_18 import goblimon0, slot4

path = screen(Screen.path_thru_mt_panorama_18)


# The game places them in the setup by the hour (7 to 19 day: slot 0; otherwise night: slot 4); each steps away as the screen is entered.
@path.on_enter(when=weather.clear or not weather.clear)       # (always: the base's own entry code runs after it)
def no_stationary_goblimon():
    if clock.hour >= 7 and clock.hour < 19:
        goblimon0.leave()
    else:
        slot4.leave()
