"""ChaosSeadramon (479) wears MetalSeadramon's body (211): same model, rig and clips, a darker palette.

The model is MetalSeadramon's imported base (content/models/imports/models.json, entry "twin"). Only the texture
differs: `recolour` rewrites palette entries of MetalSeadramon's own texture, so nothing of the game is stored here.
The gold armour turns steel, the mane turns red and the grey parts turn near black. Pixels, polygons and clip
programs are untouched.
"""
from mmd import Tim4

GOLD = {0: range(9, 16), 1: range(9, 16), 3: range(9, 16), 4: range(12, 16)}    # armour: palette row -> entries
MANE = range(1, 12)                                                            # row 4
GREY = {0: range(2, 9), 1: range(7, 9), 2: range(7, 16), 3: range(2, 5)}


def _rgb(colour):
    return (colour & 31) << 3, (colour >> 5 & 31) << 3, (colour >> 10 & 31) << 3


def _pack(r, g, b):
    return min(31, int(r) >> 3) | min(31, int(g) >> 3) << 5 | min(31, int(b) >> 3) << 10


def recolour(texture):
    """MetalSeadramon's TIM bytes -> ChaosSeadramon's."""
    tim = Tim4(texture)
    for row, entries in GOLD.items():
        for i in entries:
            light = sum(_rgb(tim.pal[row][i])) / 3 * 1.35
            tim.pal[row][i] = _pack(light * 0.88, light * 0.96, light * 1.15)
    for i in MANE:
        light = sum(_rgb(tim.pal[4][i])) / 3
        tim.pal[4][i] = _pack(light * 3.2, light * 0.35, light * 0.4)
    for row, entries in GREY.items():
        for i in entries:
            value = 3 + sum(_rgb(tim.pal[row][i])) / 3 / 216.0 * 40
            tim.pal[row][i] = _pack(value * 0.95, value * 0.95, value * 1.08)
    return tim.to_bytes()
