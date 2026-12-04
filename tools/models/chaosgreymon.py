"""ChaosGreymon (478) wears WarGreymon's body (373): same model, rig and clips, a darker palette.

The model is WarGreymon's imported base (content/models/imports/models.json, entry "twin"). Only the texture differs:
`recolour` rewrites palette entries of WarGreymon's own texture, so nothing of the game is stored here. Gold and orange
become dark grey and silver, blue becomes olive or near black, the green eyes turn red and the whites turn cool silver.
Pixels, polygons and the clip programs are untouched.
"""
import colorsys

from mmd import Tim4

CHEST_ROW = 2          # the chest plates take olive yellow


def _rgb(colour):
    return (colour & 31) << 3, (colour >> 5 & 31) << 3, (colour >> 10 & 31) << 3


def _pack(r, g, b):
    return min(31, max(0, int(r)) >> 3) | min(31, max(0, int(g)) >> 3) << 5 | min(31, max(0, int(b)) >> 3) << 10


def _entry(row, index, colour):
    """The new colour of one palette entry (0 stays transparent)."""
    if colour == 0:
        return colour
    r, g, b = _rgb(colour)
    hue, sat, val = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    hue *= 360
    light = val * 255
    silver = _pack(light * 0.88, light * 0.96, light * 1.15)
    olive = _pack(light * 0.72, light * 0.72, 0)
    out = colour
    if sat > 0.30 and 15 <= hue <= 75:                    # gold and orange
        if row == 1 and hue < 38 and val > 0.4:
            out = olive
        elif hue < 38 and val > 0.5:
            out = silver
        else:
            dark = light * 0.22 + 3
            out = _pack(dark, dark, dark * 1.05)
    elif sat > 0.30 and 200 <= hue <= 290:                # blue: near black on row 9 and row 4 (entry 13 of row 4 and every other row: olive)
        dark = light * 0.14
        out = _pack(dark, dark, dark * 1.1) if (row == 9 or (row == 4 and index != 13)) else olive
    elif sat > 0.30 and 70 < hue < 170:                   # green eyes -> red
        out = _pack(min(255, light * 1.6), light * 0.15, light * 0.2)
    elif sat <= 0.30 and light > 0x70:                    # whites and greys -> cool silver
        out = silver
    if row == CHEST_ROW and sat <= 0.30 and light > 0x70:
        out = olive
    return out


def recolour(texture):
    """WarGreymon's TIM bytes -> ChaosGreymon's."""
    tim = Tim4(texture)
    for row in range(tim.ch):
        tim.pal[row] = [_entry(row, i, c) for i, c in enumerate(tim.pal[row])]
    return tim.to_bytes()
