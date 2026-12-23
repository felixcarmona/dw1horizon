"""The Grade E cup's banner, composed from the player's own Grade banners (nothing of them is in the repository).

    compose(banners, source, notice=False) -> a 256x128 8-bit TIM

banners: {letter: TIM bytes} of one language's Grade D, C, B, A, S and R banners as the disc shows them (tools/localize
made them); 'E' is that language's Grade A banner with its captions written for E (tools/localize/labels.py). source:
the English Grade A banner, whose word GRADE gives the big E. The result is the 'E' banner with its last letter swapped
for that E, the board behind it taken from the other banners, the word, the E and the bar in orange and, where the
bottom line ends in a coloured italic letter, an orange italic E there (ours, below). notice: the Chinese banners are a
lettered notice (labels.py writes the E), which only takes the orange title.

No Pillow: the player's build makes it (the localize step, and tools/cup_banners.py for a disc without translations).
"""
from collections import Counter

from tools.localize.build import put_rgb, tim_rgb

W, H = 256, 128
BAND = 66                       # the logo's rows: the word and the coloured bar under it
LETTERS = 51                    # ... and the rows above the bar, where the letters stand apart from it
CLEAR = (1, 2, 3)               # a transparent pixel on its way through the quantizer (no 15-bit colour gives it)
ORANGE = (255, 148, 24)         # the small italic E
ITALIC = ('....###########',
          '....###########',
          '....##.........',
          '...###.........',
          '...###.........',
          '...##..........',
          '...##..........',
          '...##..........',
          '..###########..',
          '..###########..',
          '..##...........',
          '..##...........',
          '.###...........',
          '.###...........',
          '.##............',
          '.##............',
          '.##............',
          '###########....',
          '###########....')


def pixels(data):
    """-> [(r, g, b) or None] row-major, None where transparent"""
    w, h, px, _, _ = tim_rgb(bytes(data))
    if (w, h) != (W, H):
        raise ValueError(f'a Grade banner is {W}x{H}, not {w}x{h}')
    return [p[:3] if p[3] else None for p in px]


def red(p):
    return p is not None and p[0] > 45 and p[0] > p[1] * 1.3 and p[0] > p[2] * 1.2


def dark(p):
    return p is not None and max(p) < 60


def around(q, n=1):
    x, y = q
    for b in range(max(0, y - n), min(H, y + n + 1)):
        for a in range(max(0, x - n), min(W, x + n + 1)):
            yield a, b


def components(px, rows, pred):
    """the 8-connected shapes of the pixels pred takes in the first rows, as sets of (x, y)"""
    todo = {(x, y) for y in range(rows) for x in range(W) if pred(px[y * W + x])}
    out = []
    while todo:
        stack = [todo.pop()]
        shape = set(stack)
        while stack:
            for q in around(stack.pop()):
                if q in todo:
                    todo.remove(q)
                    shape.add(q)
                    stack.append(q)
        out.append(shape)
    return out


def box(shape):
    xs, ys = [x for x, _ in shape], [y for _, y in shape]
    return min(xs), min(ys), max(xs), max(ys)


def letters(px):
    """the red letters of a Grade A banner from left to right (the thin red wires are smaller or flatter)"""
    out = [s for s in components(px, LETTERS, red) if len(s) > 200 and box(s)[3] - box(s)[1] > 20]
    return sorted(out, key=lambda s: box(s)[0])


def tube(px, core):
    """a letter's shape: its red core, the dark outline around it and the highlights they enclose"""
    shape = set(core)
    edge = set(core)
    for _ in range(3):
        edge = {q for p in edge for q in around(p) if q not in shape and (dark(px[q[1] * W + q[0]]) or red(px[q[1] * W + q[0]]))}
        shape |= edge
    x0, y0, x1, y1 = box(shape)
    outside = [(x, y) for x in range(x0 - 1, x1 + 2) for y in (y0 - 1, y1 + 1)]
    outside += [(x, y) for y in range(y0, y1 + 1) for x in (x0 - 1, x1 + 1)]
    seen = set(outside)
    while outside:
        x, y = outside.pop()
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if x0 - 1 <= q[0] <= x1 + 1 and y0 - 1 <= q[1] <= y1 + 1 and q not in seen and q not in shape:
                seen.add(q)
                outside.append(q)
    return shape | {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) not in seen}


def boardish(p):
    """the circuit board: its greens and its pale pads"""
    if p is None:
        return False
    r, g, b = p
    return (g >= r and g >= b and g > 60) or (min(p) > 100 and max(p) - min(p) < 70)


def near(a, b):
    return a is not None and b is not None and sum(abs(x - y) for x, y in zip(a, b)) < 60


def clear_letter(out, others, area):
    """the board where the letter was: the board's colour most of the other banners agree on there (their letters have
    each its own colour, so two that agree show the board), else its neighbour's"""
    holes = set()
    for x, y in area:
        seen = [p[y * W + x] for p in others]
        good = [(sum(near(v, u) for u in seen) - 1, v) for v in seen if boardish(v)]
        support, value = max(good, key=lambda t: t[0], default=(0, None))
        if support:
            out[y * W + x] = value
        else:
            holes.add((x, y))
    while holes:
        done = {}
        for x, y in holes:
            for q in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= q[0] < W and 0 <= q[1] < H and q not in holes:
                    done[x, y] = out[q[1] * W + q[0]]
                    break
        if not done:
            break
        for (x, y), v in done.items():
            out[y * W + x] = v
        holes -= set(done)
    specks = {}                                  # a filled pixel unlike its neighbours takes their middle one
    for x, y in area:
        v = out[y * W + x]
        seen = [out[b * W + a] for a, b in around((x, y)) if (a, b) != (x, y)]
        seen = [u for u in seen if u is not None]
        if seen and sum(near(v, u) for u in seen) < 3:
            specks[x, y] = min(seen, key=lambda u: sum(abs(i - j) for t in seen for i, j in zip(u, t)))
    for (x, y), v in specks.items():
        out[y * W + x] = v


def bar(out, banners):
    """the bar's whole shape (every banner's own bar shows part of it), its left edge one slant; -> its pixels"""
    def lit(p):
        return p is not None and max(p) > 190 and max(p) - sorted(p)[1] > 90

    shape, left = set(), W
    for y in range(LETTERS, BAND):
        xs = [x for x in range(196, W) if sum(lit(p[y * W + x]) for p in banners) >= 2]
        if len(xs) > 10:
            left = min(left, min(xs))
            for x in range(left, max(xs) + 1):
                out[y * W + x] = out[y * W + 250]
                shape.add((x, y))
    return shape


def orange(p):
    r, g, b = p
    return min(255, int(r * 1.08)), min(255, int(g + (r - g) * 0.50)), int(b * 0.6)


def big_e(source, height, width):
    """the E of GRADE (the English banner's next to last letter) at height x width: [(dx, dy, colour)]"""
    src = pixels(source)
    found = letters(src)
    if len(found) < 2:
        raise ValueError('no E in the English Grade A banner')
    shape = tube(src, found[-2])
    x0, y0, x1, y1 = box(shape)
    sw, sh = x1 - x0 + 1, y1 - y0 + 1
    w = min(width, round(sw * height / sh))
    out = []
    for dy in range(height):
        for dx in range(w):
            taken = []
            for j in range(4):
                for i in range(4):
                    q = (x0 + (dx * 4 + i) * sw // (w * 4), y0 + (dy * 4 + j) * sh // (height * 4))
                    if q in shape and src[q[1] * W + q[0]] is not None:
                        taken.append(src[q[1] * W + q[0]])
            if len(taken) >= 8:
                out.append((dx, dy, tuple(sum(c[k] for c in taken) // len(taken) for k in range(3))))
    return out, w


def italic_e(out):
    """the coloured italic letter that ends the bottom line, where the banner has one, swapped for an orange E"""
    old = [(x, y) for y in range(93, H) for x in range(60, 200) if red(out[y * W + x])]
    if len(old) < 20:
        return
    x0, y0, x1, y1 = box(old)
    for y in range(y0 - 2, min(H, y1 + 3)):      # the letter, its shadow and its soft edges; the white dot stays
        for x in range(x0 - 3, x1 + 3):
            p = out[y * W + x]
            if p is not None and (max(p) < 110 or max(p) - min(p) > 40):
                out[y * W + x] = None
    left = (x0 + x1) // 2 - len(ITALIC[0]) // 2 + 1
    for dy, row in enumerate(ITALIC):
        for dx, on in enumerate(row):
            if on == '#':
                out[(y0 + dy) * W + left + dx] = ORANGE


def compose(banners, source, notice=False):
    out = pixels(banners['E'])
    if notice:
        for y in range(20, 60):
            for x in range(12, W - 12):
                p = out[y * W + x]
                if p is not None and max(p) > 100:
                    out[y * W + x] = ORANGE
    else:
        art = {g: pixels(banners[g]) for g in 'DCBASR'}
        found = letters(art['A'])
        if not found:
            raise ValueError('no letter A in the Grade A banner')
        last = tube(art['A'], found[-1])
        x0, y0, x1, y1 = box(last)
        area = {q for p in last for q in around(p, 2) if q[1] < BAND}
        clear_letter(out, [art[g] for g in 'DCBSR'], area)
        stripe = bar(out, list(art.values()))
        e, w = big_e(source, y1 - y0 + 1, x1 - x0 + 1)
        left = (x0 + x1 + 1 - w) // 2
        for dx, dy, colour in e:
            out[(y0 + dy) * W + left + dx] = colour
        word = {q for s in components(out, BAND, red) if len(s) > 40 for q in s} | stripe
        for x, y in word:
            if out[y * W + x] is not None:
                out[y * W + x] = orange(out[y * W + x])
        italic_e(out)
    data = bytearray(banners['E'])
    put_rgb(data, [p or CLEAR for p in out], lambda r, g, b: (r, g, b) == CLEAR)
    return bytes(data)
