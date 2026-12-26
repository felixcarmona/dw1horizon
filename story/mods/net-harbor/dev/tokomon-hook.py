# Dev hook (DEV=1 builds only, never on a player's disc): Tokomon in Jijimon's house sends the tamer to Net Harbor's Dock
# (screen 300, its first arrival) so the port can be reached without playing to it.
from dw import *
from dw.base.jijimons_house import tokomon

toko = take_over(tokomon)


@toko.on_talk
def talk():
    warp(300, entry=0)
