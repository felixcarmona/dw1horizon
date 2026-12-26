# The Clinic (213): Coelamon's home in the city.
from dw import *
from dw.base.centar_clinic import clinic, coelamon
from ..state import challenger, CH_COELAMON


# Resident challenges (content/tables/resident-challenges.json): the day Coelamon is out waiting at its old spot,
# it is not here.
@clinic.on_enter(when=engine.game_beaten)
def challenger_out_coelamon():
    if challenger == CH_COELAMON:
        coelamon.leave()
