# Digimon Bridge 9: Etemon's banana stall. The original sold one gold banana for 50 000 bits per talk and only when the tamer had
# the bits; now the talk opens an ordinary shop with gold bananas and orange bananas, with no limit on either (the Council,
# 2026-12). The shop buys and sells at the items' own prices (content/items), so there is no way to turn bits into more bits.
from dw import *
from dw.base.digimon_bridge_9 import etemon
from dw.text import text

t8 = text.s010.sec8
stall = take_over(etemon)


@stall.on_talk
def talk():
    say(t8.u0)
    shop(Item.GoldBanana, Item.OrangeBana)
