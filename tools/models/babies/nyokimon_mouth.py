"""Tsunomon's mouth on Nyokimon, composed at build time from the player's own disc (no pixel of it is committed).

Nyokimon's stored texture has bare fur in Botamon's mouth windows. Here Tsunomon's three mouth frames (24 x 24, ALLTIM
entry 16) are laid over them, halved by a third in height to the 24 x 16 window: line and red keep their colours, and
the face's shading around them darkens the fur by the same ratio (its plain skin colour leaves the fur as it is).
Standard library only: the browser patcher runs it too.
"""
import mmd

DONOR = 16
FUR_ROW, SKIN_ROW = 1, 2                    # Botamon's mouth palette, Tsunomon's face palette
FUR = (6, 7, 8, 9)
SKIN, LINE = 1, 15
SHADES, REDS = (2, 3, 4, 5, 6, 11), (7, 8, 9, 10)
RED_AT, DARK_AT, LINE_AT = (1, 2, 3, 4), (5, 10, 11, 12), 13      # fur palette entries only the old mouths used
DARK = (.82, .7, .58, .46)                  # of the darkest fur tone
CLOSED, HALF, WIDE = 96, 48, 72             # u of Tsunomon's frames, at v 32
# Botamon's frames at u 48 + 24 i, v 16: closed, small, medium, wide open. The medium one is the wide one.
FRAMES = (CLOSED, HALF, WIDE, WIDE)


def rgb(c):
    return (c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8


def c15(colour):
    return mmd.rgba_to_c15(*[max(1, min(255, round(v))) for v in colour])


def light(colour):
    return .3 * colour[0] + .59 * colour[1] + .11 * colour[2]


def compose(texture, tsunomon):
    """Nyokimon's ALLTIM entry with the mouth drawn from Tsunomon's (both as entry bytes)."""
    tim, face = mmd.Tim4(texture), mmd.Tim4(tsunomon)
    skin = face.pal[SKIN_ROW]
    pal = list(tim.pal[FUR_ROW])
    darkest = min((rgb(pal[i]) for i in FUR), key=light)
    for at, k in zip(DARK_AT, DARK):
        pal[at] = c15([v * k for v in darkest])
    for at, i in zip(RED_AT, REDS):
        pal[at] = skin[i]
    pal[LINE_AT] = skin[LINE]
    tones = [(i, light(rgb(pal[i]))) for i in FUR + DARK_AT]
    tim.pal[FUR_ROW] = pal
    idx = bytearray(tim.idx)
    bare = [bytes(idx[v * tim.w + 48:v * tim.w + 72]) for v in range(16, 32)]

    def texel(u, v, frame):
        """Window texel (u, v): Tsunomon's rows 1.5 v .. 1.5 v + 1.5, the line winning from 0.4 of the area."""
        weight = {}
        top, foot = 3 * v, 3 * v + 3          # in half source rows
        for row in range(top // 2, (foot + 1) // 2):
            share = min(foot, 2 * row + 2) - max(top, 2 * row)
            got = face.idx[(32 + row) * face.w + frame + u]
            weight[got] = weight.get(got, 0) + share
        got = LINE if weight.get(LINE, 0) >= 1.2 else max(weight, key=weight.get)
        under = bare[v][u]
        if got == LINE:
            return LINE_AT
        if got in REDS:
            return RED_AT[REDS.index(got)]
        if got in SHADES:
            target = light(rgb(pal[under])) * light(rgb(skin[got])) / light(rgb(skin[SKIN]))
            return min(tones, key=lambda tone: abs(tone[1] - target))[0]
        return under

    for i, frame in enumerate(FRAMES):
        for v in range(16):
            for u in range(24):
                idx[(16 + v) * tim.w + 48 + 24 * i + u] = texel(u, v, frame)
    for v in range(16):                        # the resting window is the closed frame
        at = (16 + v) * tim.w + 48
        idx[(24 + v) * tim.w:(24 + v) * tim.w + 24] = idx[at:at + 24]
    tim.idx[:] = idx
    return tim.to_bytes()
