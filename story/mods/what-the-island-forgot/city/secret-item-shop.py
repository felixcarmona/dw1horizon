# The Secret Item Shop (217): Ninjamon lives here.
# Resident challenges (content/tables/resident-challenges.json): the day Ninjamon is out waiting at its old spot,
# it is not here.
from dw import *
from dw.base.secret_item_shop import shop_ as secret_shop, ninjamon
from ..state import challenger, CH_NINJAMON


@secret_shop.on_enter(when=engine.game_beaten)
def challenger_out_ninjamon():
    if challenger == CH_NINJAMON:
        ninjamon.leave()
