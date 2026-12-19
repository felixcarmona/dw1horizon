"""ClearAgumon (98) in black with green eyes, still see-through: the recolour of its own disc texture that its size
row asks for (content/models/imports/sizes.json, a palette part {"finish": "tools.models.clearagumon"}).

Each brick colour turns into a grey (yellow light, blue mid, red dark, green charcoal, as on the black ToyAgumon of
Digital Card Battle), every palette entry keeping its semi-transparency bit. The black of the eyes turns green with a
black pupil, in three indices of the eye's own palette rows that are freed first: each held a brick shade next to
another one. The model is not touched.
"""
import colorsys

from mmd import Tim4

BRICK_ROWS = (0, 1, 2, 3)
# the texels of the white and grey bricks (palette row 4, their own indices): left alone. x0, y0, x1, y1, end excluded
GREY_BRICKS = ((24, 24, 48, 40), (80, 40, 96, 48), (96, 24, 128, 40))
MERGE = {2: 3, 4: 3, 5: 6}              # brick shade index -> the neighbouring shade that replaces it
EYE_RECT = (96, 160, 0, 24)             # texels u0, u1, v0, v1 of the eye faces
EYE_HALVES = ((128, 0), (96, 24))       # (first texel column, row in the whole eye) of the upper and lower half
EYE_ROWS = (0, 3)                       # palette rows of the eye's two halves
EYE_BLACK = 11                          # the index of the eye's black
GREY_INDICES = (11, 12, 13, 14, 15)     # the eye's black, greys and white
PUPIL, IRIS_DARK, IRIS_LIGHT = 2, 4, 5  # the indices MERGE frees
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


def finish(texture):
    """ClearAgumon's TIM bytes (its disc ALLTIM.TIM entry) -> the black one's."""
    tim = Tim4(texture)
    for v in range(tim.h):
        for u in range(tim.w):
            if not any(x0 <= u < x1 and y0 <= v < y1 for x0, y0, x1, y1 in GREY_BRICKS):
                tim.idx[v * tim.w + u] = MERGE.get(tim.idx[v * tim.w + u], tim.idx[v * tim.w + u])
    for r in BRICK_ROWS:
        tim.pal[r] = [_grey(c) for c in tim.pal[r]]
    for row in EYE_ROWS:
        for i, (r, g, b) in EYE_COLOURS.items():
            tim.pal[row][i] = b << 10 | g << 5 | r
    _paint_eyes(tim)
    return tim.to_bytes()
