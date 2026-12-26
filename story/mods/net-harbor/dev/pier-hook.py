# Dev hook (DEV=1 builds of the net-harbor prototype only): Tokomon in Jijimon's house sends the player to the Pier
# (screen 369), the grey-box fishing test screen, or to the Engine Room (screen 300).
from dw import *
from dw.base.jijimons_house import tokomon

toko = take_over(tokomon)


@toko.on_talk
def talk():
    if ask(yes="Pier", no="Engine Room"):
        warp(369, entry=0)
    warp(300, entry=0)
