"""ChaosPiedmon (480) wears Piedmon's body (245): same model, rig and clips, a darker palette.

The model is Piedmon's imported base (content/models/imports/models.json, entry "twin"). Only the texture differs:
`recolour` rewrites palette entries of Piedmon's own texture, so nothing of the game is stored here. The red suit turns
black, yellow and green become steel and dark grey, the ribbons, trim and chest heart turn red, the hair becomes dull
olive with a red tip, and the scabbards on the back stay black. Row 13 (skin and face) is untouched, and so are the
pixels, polygons and clip programs.
"""
import colorsys

from mmd import Tim4

KEEP_ROW = 13          # skin and face
CHEST_ROW, SCABBARD_ROW, HAIR_ROW = 1, 9, 6
TRIM_ROWS = (11, 4)    # lacing and trim
THIGH_ROW = 11
TIP = {10: 1.0, 9: 0.7, 8: 0.4, 7: 0.15}     # hair palette entries that fade from olive to red


def _rgb(colour):
    return (colour & 31) << 3, (colour >> 5 & 31) << 3, (colour >> 10 & 31) << 3


def _pack(r, g, b):
    return min(31, max(0, int(r)) >> 3) | min(31, max(0, int(g)) >> 3) << 5 | min(31, max(0, int(b)) >> 3) << 10


def _red(light):
    return _pack(min(255, light * 1.1), light * 0.06, light * 0.06)


def _steel(light):
    return _pack(light * 0.88, light * 0.96, light * 1.15)


def _olive(light):
    return _pack(light * 0.62, light * 0.55, light * 0.28)


def _entry(row, colour):
    """The new colour of one palette entry (0 stays transparent)."""
    if colour == 0 or row == KEEP_ROW:
        return colour
    r, g, b = _rgb(colour)
    hue, sat, val = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    hue *= 360
    light = val * 255
    if sat <= 0.30:
        return colour
    if row == CHEST_ROW and 30 <= hue <= 75:
        return _red(light)
    if row == SCABBARD_ROW and 180 <= hue <= 300:
        dark = light * 0.14
        return _pack(dark, dark, dark * 1.05)
    if row in TRIM_ROWS and 30 <= hue <= 75:
        return _red(light)
    if row == THIGH_ROW and 70 < hue < 170:
        return _steel(light)
    if row == HAIR_ROW and 12 < hue <= 75:
        return _olive(light)
    if 35 <= hue <= 75:                                   # yellow: boots, swords
        return _steel(light)
    if 12 < hue < 35:                                     # orange flames
        return _olive(light)
    if 70 < hue < 170:                                    # green
        dark = light * 0.22 + 3
        return _pack(dark, dark, dark * 1.05)
    if (hue < 12 or hue >= 330) and row != 0:             # red suit
        dark = light * 0.1 + 2
        return _pack(dark, dark, dark * 1.05)
    if 180 <= hue <= 262:                                 # blue ribbons
        return _pack(min(255, light * 1.15), light * 0.1, light * 0.1)
    if 262 < hue <= 300:                                  # purple
        dark = light * 0.2
        return _pack(dark, dark, dark * 1.1)
    return colour


def recolour(texture):
    """Piedmon's TIM bytes -> ChaosPiedmon's."""
    original = Tim4(texture)
    tim = Tim4(texture)
    for row in range(tim.ch):
        tim.pal[row] = [_entry(row, c) for c in tim.pal[row]]
    for index, weight in TIP.items():           # the hair tip: olive fading to red
        light = max(_rgb(original.pal[HAIR_ROW][index]))
        red = (min(255, light * 1.1), light * 0.06, light * 0.06)
        olive = (light * 0.62, light * 0.55, light * 0.28)
        tim.pal[HAIR_ROW][index] = _pack(*[olive[k] * (1 - weight) + red[k] * weight for k in range(3)])
    return tim.to_bytes()
