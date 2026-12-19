"""The V-H cup's banner (cup 44), composed from the player's own Version cup banners (nothing of them is in the
repository).

    compose(v0, v1) -> a 256x128 8-bit TIM, from the TIM bytes of STDDAT/GRADE/CAPVO.TIM and CAPV1.TIM

The V0 banner keeps its brick V and its text; its metal 0 becomes an H built of the pipe and bolts of the V1 banner's
"1", its blue letters turn violet, and "ver 0 / RIGINAL" reads "ver H / ORIZON" (our letters, below). The Version cup
banners are not translated: one picture for every language.

No Pillow: the player's build makes it (tools/cup_banners.py).
"""
from tools.localize.build import put_rgb, tim_rgb

W, H = 256, 128
CLEAR = (1, 2, 3)               # a transparent pixel on its way through the quantizer (no 15-bit colour gives it)
OUTLINE = (24, 24, 24)
WHITE = (255, 255, 255)
BIG_H = ('####....####',) * 6 + ('############',) * 4 + ('####....####',) * 7
ORIZON = ('.####..#####..##.#####..####..##..##',
          '##..##..#..#..##....##.##..#..##....',
          '##..##..#..#..##...##..#...##.###...',
          '##..##..###...##...#...#...##.#.##..',
          '##..##..#.##..##..##...#...##.#..##.',
          '##..##..#..#..##.##....##..#..#..##.',
          '.####..##..##.##.#####..####..#...#.')


def pixels(data):
    """-> {(x, y): (r, g, b)} of the opaque pixels"""
    w, h, px, _, _ = tim_rgb(bytes(data))
    if (w, h) != (W, H):
        raise ValueError(f'a cup banner is {W}x{H}, not {w}x{h}')
    return {(i % W, i // W): p[:3] for i, p in enumerate(px) if p[3]}


def bounds(px, x0, y0, x1, y1, pred):
    """the box (x0, y0, x1, y1; the ends excluded) of the pixels pred takes inside a box"""
    pts = [(x, y) for (x, y), p in px.items() if x0 <= x < x1 and y0 <= y < y1 and pred(p)]
    if not pts:
        raise ValueError('a Version cup banner is not the expected picture')
    return (min(x for x, _ in pts), min(y for _, y in pts),
            max(x for x, _ in pts) + 1, max(y for _, y in pts) + 1)


def gray(p):
    return max(p) - min(p) < 25


def white(p):
    return min(p) > 200


def pipe(section, t, length):
    """a length of the 1's shaft (section: 8 rows of it, t wide) with round ends and a dark outline"""
    r = 3 * t / 8

    def inside(x, y):
        cx, cy = x + 0.5, y + 0.5
        dx = max(r - cx, 0, cx - (t - r))
        dy = max(r - cy, 0, cy - (length - r))
        return dx * dx + dy * dy <= r * r

    out = {(x, y): section[x, y % 8] for y in range(length) for x in range(t) if inside(x, y) and (x, y % 8) in section}
    edge = [(x, y) for x, y in out if any(q not in out for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))]
    out.update(dict.fromkeys(edge, OUTLINE))
    return out


def paint(out, piece, left, top):
    for (x, y), p in piece.items():
        out[left + x, top + y] = p


def letter(out, rows, left, top):
    paint(out, {(x, y): WHITE for y, row in enumerate(rows) for x, on in enumerate(row) if on == '#'}, left, top)


def compose(v0, v1):
    old, one = pixels(v0), pixels(v1)
    zx0, top, zx1, bottom = bounds(old, 162, 5, 250, 90, gray)
    out = {(x, y): p for (x, y), p in old.items() if not (x >= 162 and y < 92 and (gray(p) or x >= zx0 + 4))}

    xs = [x for x in range(172, 225) if (x, 46) in one]
    t = max(xs) + 1 - min(xs)
    section = {(x - min(xs), y - 46): one[x, y] for y in range(46, 54) for x in range(min(xs), max(xs) + 1)
               if (x, y) in one}
    height = bottom - top
    left, right = zx0 + 8, zx1 - 4 - t
    bar = pipe(section, t, right - left + 4)             # lying down, between the two shafts
    paint(out, {(right - left + 3 - y, t - 1 - x): p for (x, y), p in bar.items()},   # turned and mirrored
          left + t - 2, top + height // 2 - t // 2)
    for x in (left, right):
        paint(out, pipe(section, t, height), x, top)

    # bolts, cut from the 1's foot
    r = 4
    lit = [(x, y) for (x, y), p in one.items() if 184 <= x < 208 and 74 <= y < 92 and min(p) > 170]
    cx, cy = (sum(x for x, _ in lit) // len(lit), sum(y for _, y in lit) // len(lit)) if lit else (195, 82)
    disc = [(x, y) for y in range(-r, r + 1) for x in range(-r, r + 1) if x * x + y * y <= (r + 0.3) ** 2]
    for bx, by in ((left + t // 2, top + 7), (right + t // 2, bottom - 8), (left + t // 2, top + height // 2)):
        for x, y in disc:
            if (cx + x, cy + y) in one:
                out[bx + x, by + y] = one[cx + x, cy + y]

    # the text: blue to violet, the big 0 to an H, RIGINAL to ORIZON
    for (x, y), (red, green, blue) in list(out.items()):
        if x < 124 and y < 92 and blue > red + 15 and blue > green + 15:
            out[x, y] = (int(blue * 0.85), int(green * 0.55), blue)
    ox0, oy0, ox1, oy1 = bounds(old, 30, 50, 55, 75, white)
    gx0, gy0, gx1, gy1 = bounds(old, 30, 75, 90, 86, white)
    for x0, y0, x1, y1 in ((ox0 - 2, oy0 - 1, ox1, oy1 + 2), (gx0 - 2, gy0 - 1, gx1 + 1, gy1 + 2)):
        for y in range(y0, y1):
            for x in range(x0, x1):
                out.pop((x, y), None)
    letter(out, BIG_H, ox0, oy0)
    letter(out, ORIZON, ox0 - 2, gy0)

    data = bytearray(v0)
    put_rgb(data, [out.get((x, y), CLEAR) for y in range(H) for x in range(W)], lambda r, g, b: (r, g, b) == CLEAR)
    return bytes(data)
