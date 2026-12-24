# The Python view of script 22 of DG.SCN: screen 21 Mt. Panorama Spore Area.
# Made from the disc by `dws story-base`; the source of the story since 2026-10-15: edit it (no file = no script). Keys only, never the
# game's words. `story-build` reads this file (lowered to DWS); mods import `dw.base`.
from dw import *
from dw.text import text
from dw.names import *

area = screen(Screen.mt_panorama_spore_area_21)

@area.on_enter
def enter():    # section 254
    roll = random.roll(99)
    if roll <= 9:
        spawn_item(Item.IceMushrm, at=(-3450, 650))
    roll = random.roll(99)
    if roll <= 19:
        spawn_item(Item.Digimushrm, at=(-50, 2150))
    roll = random.roll(99)
    if roll <= 19:
        spawn_item(Item.Digimushrm, at=(1350, -1750))
    roll = random.roll(99)
    if roll <= 19:
        spawn_item(Item.Digimushrm, at=(-2450, -1450))
    roll = random.roll(99)
    if roll <= 9:
        spawn_item(Item.Happymushrm, at=(3450, 50))
    # Council request (Panon): a ground spot on his red circle, 5% DeluxeMushroom only (tile 501 of content/ground-items.json)
    roll = random.roll(99)
    if roll <= 4:
        spawn_item(Item.Deluxmushrm, at=(-2050, -1950))

@area.on_step(10)
def step10():    # section 61
    warp(Screen.path_thru_mt_panorama_20, entry=0)
    return

# the section table, in the order of the original header
sections(254, 61)
