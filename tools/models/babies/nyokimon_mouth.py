"""Tsunomon's mouth on Nyokimon, composed at build time from the player's own disc (no pixel of it is committed).

Nyokimon's stored texture has bare fur in Botamon's mouth windows. Here Tsunomon's three mouth frames (24 x 24, ALLTIM
entry 16) are applied to it texel for texel: the lines keep their colour and the red turns mauve pink, step for step;
where Tsunomon's skin is shaded, the fur texel under it goes down one or two tones of the fur's own ramp (darker where
his shade is darker), so the grain runs on through the shading; his plain skin leaves the fur as it is. The wide open
frame is two rows longer below the upper lip, its red three rows taller and rounder. The window grows from 16 to 26
rows (nyokimon_leaves widens the programs' texture copies to match). Standard library only: the browser patcher runs
it too.
"""
import mmd

DONOR = 16
FUR_ROW, SKIN_ROW = 1, 2                    # Botamon's mouth palette, Tsunomon's face palette
# Tsunomon's line and red -> fur palette entries that only Botamon's old open mouths used
COLOURS = {7: 11, 8: 12, 9: 13, 10: 0, 15: 15}
# the mauve pinks drawn in place of Tsunomon's red: highlight, main, shade, edge
PINK = {7: (205, 143, 171), 8: (184, 96, 136), 9: (150, 78, 111), 10: (101, 52, 74)}
# Tsunomon's skin shades -> how many tones the fur goes down; 1 and 2 are the plain skin and its faintest tint
SHADE = {3: 1, 4: 1, 5: 2, 6: 2, 11: 3}
FUR = (6, 7, 8, 9)                          # Botamon's fur, light to dark, 8 apart
DARKER = (1, 2, 3, 4)                       # the ramp goes on in these entries
CLOSED, HALF, WIDE = 96, 48, 72             # u of Tsunomon's frames, at v 32
# Botamon's frames at u 48 + 24 i, v 16: closed, small, medium, wide open. The medium one is the wide one.
FRAMES = (CLOSED, HALF, WIDE, WIDE)
W, H = 24, 24
TALL = (0, 0, 0, 2)                         # rows each frame is stretched downward: only the wide open one
RED = (0, 0, 0, 3)                          # rows the red grows downward, into the skin over the lower line
ROUND = (7, 7, 7, 7, 6, 6, 6, 4, 3)         # the wide open red's half width from ROUND_AT down: rounder than Tsunomon's
ROUND_AT = 12
STEM = (2, 5)                               # columns, rows: the upright stroke over the lip, on the closed frame only
LIP = 11                                    # rows above (the W of the upper lip) are never stretched
ROWS = H + max(TALL)                        # of a window; the programs copy this many


def mouth_patch(face, frame, tall=0, red=0):
    """{(u, v): Tsunomon's index} of one frame: its lines, red and shaded skin, the part under the
    upper lip `tall` rows longer and the red `red` rows taller."""
    patch = {}
    for v in range(H + tall):
        src = v if v < LIP else LIP + int((v - LIP + .5) * (H - LIP) / (H - LIP + tall))
        for u in range(W):
            got = face.idx[(32 + src) * face.w + frame + u]
            if got in COLOURS or got in SHADE:
                patch[u, v] = got
    if red:                                  # the rows with the red grow, the skin under them gives way
        def take(a, b, n):
            return [a + int((i + .5) * (b - a) / n) for i in range(n)]

        rows = [*range(12), *take(12, 19, 7 + red), *take(19, 23, 4 - red), *range(23, H + tall)]
        patch = {(u, v): patch[u, r] for v, r in enumerate(rows) for u in range(W) if (u, r) in patch}
    return patch


def round_red(idx, stride, at):
    """Widens the red of the window that starts at `at` to ROUND, the lower lip's inner line following it."""
    high, body, shade, rim, line = (COLOURS[i] for i in (7, 8, 9, 10, 15))
    for v, half in enumerate(ROUND, ROUND_AT):
        row = at + v * stride
        for u in range(half):
            if u >= half - 2:
                idx[row + u] = rim if u == half - 1 else shade
            elif idx[row + u] != high:
                idx[row + u] = body
        idx[row + half:row + half + 2] = bytes([line, line])
    row = at + (ROUND_AT + len(ROUND)) * stride                     # and under it
    idx[row:row + ROUND[-1] + 1] = bytes([line]) * (ROUND[-1] + 1)


def compose(texture, tsunomon):
    """Nyokimon's ALLTIM entry with the mouth copied from Tsunomon's (both as entry bytes)."""
    tim, face = mmd.Tim4(texture), mmd.Tim4(tsunomon)
    pal = list(tim.pal[FUR_ROW])
    for theirs, ours in COLOURS.items():
        colour = face.pal[SKIN_ROW][theirs]
        if theirs in PINK:                                        # its semi-transparency bit stays
            r, g, b = PINK[theirs]
            colour = colour & 0x8000 | r >> 3 | (g >> 3) << 5 | (b >> 3) << 10
        pal[ours] = colour
    r, g, b = [(pal[FUR[-1]] >> s) & 31 for s in (0, 5, 10)]      # one tone down = 1 less in each 5-bit channel
    for n, at in enumerate(DARKER, 1):
        pal[at] = (pal[FUR[-1]] & 0x8000) | (r - n) | (g - n) << 5 | (b - n) << 10
    ramp = FUR + DARKER

    def texel(got, under):
        if got in SHADE and under in FUR:
            return ramp[FUR.index(under) + SHADE[got]]
        return COLOURS.get(got, under)
    tim.pal[FUR_ROW] = pal
    idx = bytearray(tim.idx)
    # bare fur: the window's own (the closed frame) and, under it, the body's
    bare = [bytes(idx[v * tim.w + 48:v * tim.w + 72]) for v in range(16, 32)]
    bare += [bytes(idx[v * tim.w:v * tim.w + W]) for v in range(40, 24 + ROWS)]
    for i, frame in enumerate(FRAMES):
        patch = mouth_patch(face, frame, TALL[i], RED[i])
        if i:                                  # open: no upright stroke, the upper lip is a clean W
            patch = {(u, v): got for (u, v), got in patch.items() if u >= STEM[0] or v >= STEM[1]}
        for v in range(ROWS):
            for u in range(W):
                at = (16 + v) * tim.w + 48 + 24 * i + u
                idx[at] = texel(patch[u, v], bare[v][u]) if (u, v) in patch else bare[v][u]
    round_red(idx, tim.w, 16 * tim.w + 48 + 24 * 3)
    for v in range(ROWS):                      # the resting window is the closed frame
        at = (16 + v) * tim.w + 48
        idx[(24 + v) * tim.w:(24 + v) * tim.w + W] = idx[at:at + W]
    tim.idx[:] = idx
    return tim.to_bytes()
