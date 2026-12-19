"""PREVIEW ONLY: a black ClearAgumon (a possible future "BlackClearAgumon"). Nothing imports this and species 98 is
unchanged; no build or release reads it.

The colours are computed from ClearAgumon's own texture: each brick colour turns into a grey (yellow light, blue mid,
red dark, green charcoal, as on the black ToyAgumon of Digital Card Battle), every entry keeping its semi-transparency
bit, so the model is as see-through as ClearAgumon. The black of the eyes turns green with a black pupil: the four
eye faces move to two spare palette rows.
"""
import colorsys
import struct

from mmd import MMD, TMD, Tim4

BRICK_ROWS = (0, 1, 2, 3)
EYE_RECT = (96, 160, 0, 24)             # texels u0, u1, v0, v1 of the eye faces
EYE_HALVES = ((128, 0), (96, 24))       # (first texel column, row in the whole eye) of the upper and lower half
EYE_FACE_ROWS = {0: 5, 3: 6}            # palette row of an eye face -> the spare row it moves to
EYE_BLACK = 11                          # the index of the eye's black
GREY_INDICES = (11, 12, 13, 14, 15)     # the eye's black, greys and white
PUPIL, IRIS_DARK, IRIS_LIGHT = 2, 4, 5  # indices the eye faces leave free
EYE_COLOURS = {PUPIL: (1, 1, 1), IRIS_DARK: (2, 13, 5), IRIS_LIGHT: (9, 24, 9)}


def _grey(colour):
    """The grey of one brick colour, by its hue; greys and transparent stay."""
    r, g, b = (colour >> s & 31 for s in (0, 5, 10))
    h, s, v = colorsys.rgb_to_hsv(r / 31, g / 31, b / 31)
    if not colour or s < 0.3:
        return colour
    share = (0.30 if h > 0.95 or h < 0.06 else          # red
             0.68 if h < 0.22 else                      # yellow
             0.22 if h < 0.45 else                      # green
             0.46)                                      # blue
    level = max(1, round(31 * v * share))
    return colour & 0x8000 | level << 10 | level << 5 | level


def _paint_eyes(tim):
    """The one eye's black turns into a green iris round a black pupil. Its texture is in two halves, one per head
    brick (the red one above, the yellow one below), so it is painted as one picture."""
    _, _, v0, v1 = EYE_RECT
    eye = {(x, v - v0 + top): (u0 + x, v) for u0, top in EYE_HALVES for x in range(32) for v in range(v0, v1)}
    index = {p: tim.idx[v * tim.w + u] for p, (u, v) in eye.items()}
    black = [p for p, i in index.items() if i == EYE_BLACK]
    xs, ys = [x for x, y in black], [y for x, y in black]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    rx, ry = (max(xs) - min(xs) + 1) / 2, (max(ys) - min(ys) + 1) / 2
    for x, y in black:
        # the outline, where the black meets the brick, stays black
        if any(index.get((x + dx, y + dy), EYE_BLACK) not in GREY_INDICES for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            continue
        inner = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 0.22
        u, v = eye[x, y]
        tim.idx[v * tim.w + u] = PUPIL if inner else IRIS_DARK if y < cy else IRIS_LIGHT


def make(model, texture):
    """ClearAgumon's (MMD, TIM) -> the black preview's."""
    tim = Tim4(texture)
    for r in BRICK_ROWS:
        tim.pal[r] = [_grey(c) for c in tim.pal[r]]
    for row, spare in EYE_FACE_ROWS.items():
        tim.pal[spare] = list(tim.pal[row])
        for i, (r, g, b) in EYE_COLOURS.items():
            tim.pal[spare][i] = b << 10 | g << 5 | r
    _paint_eyes(tim)

    off_anim = struct.unpack_from('<I', model, 4)[0]
    tmd = TMD.parse(model, 8)
    u0, u1, v0, v1 = EYE_RECT
    for obj in tmd.objects:
        for prim in obj.prims:
            d = prim.decode()
            row = (d['cba'] >> 6) - tim.cy
            if row in EYE_FACE_ROWS and all(u0 <= u < u1 and v0 <= v < v1 for u, v in d['uv']):
                raw = bytearray(prim.raw)
                struct.pack_into('<H', raw, 6, d['cba'] & 63 | (tim.cy + EYE_FACE_ROWS[row]) << 6)
                prim.raw = bytes(raw)
    return model[:8] + tmd.build() + model[off_anim:], tim.to_bytes()
