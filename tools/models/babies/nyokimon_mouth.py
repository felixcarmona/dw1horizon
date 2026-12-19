"""Tsunomon's mouth on Nyokimon, composed at build time from the player's own disc (no pixel of it is committed).

Nyokimon's stored texture has bare fur in Botamon's mouth windows. Here Tsunomon's three mouth frames (24 x 24, ALLTIM
entry 16) are copied onto it texel for texel, in Tsunomon's own colours: lines, red, shading and the skin the lips
enclose. Only the plain skin outside the mouth is left out, so the fur shows there. The window grows from 16 to 24 rows
(nyokimon_leaves widens the programs' texture copies to match). Standard library only: the browser patcher runs it too.
"""
import mmd

DONOR = 16
FUR_ROW, SKIN_ROW = 1, 2                    # Botamon's mouth palette, Tsunomon's face palette
SKIN = 1
# Tsunomon's colours in the mouth frames -> fur palette entries that only Botamon's old open mouths used
SLOTS = {1: 14, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 11: 10, 7: 11, 8: 12, 9: 13, 10: 0, 15: 15}
CLOSED, HALF, WIDE = 96, 48, 72             # u of Tsunomon's frames, at v 32
# Botamon's frames at u 48 + 24 i, v 16: closed, small, medium, wide open. The medium one is the wide one.
FRAMES = (CLOSED, HALF, WIDE, WIDE)
W, H = 24, 24


def mouth_patch(face, frame):
    """{(u, v): Tsunomon's index} of one frame without the plain skin around the mouth."""
    at = {(u, v): face.idx[(32 + v) * face.w + frame + u] for v in range(H) for u in range(W)}
    # the skin reached from the top, right and bottom edges (u 0 is the middle of the face, not an edge)
    outside, todo = set(), [p for p in at if p[0] == W - 1 or p[1] in (0, H - 1)]
    while todo:
        u, v = p = todo.pop()
        if p in outside or at.get(p) != SKIN:
            continue
        outside.add(p)
        todo += [(u + 1, v), (u - 1, v), (u, v + 1), (u, v - 1)]
    return {p: i for p, i in at.items() if p not in outside}


def compose(texture, tsunomon):
    """Nyokimon's ALLTIM entry with the mouth copied from Tsunomon's (both as entry bytes)."""
    tim, face = mmd.Tim4(texture), mmd.Tim4(tsunomon)
    pal = list(tim.pal[FUR_ROW])
    for theirs, ours in SLOTS.items():
        pal[ours] = face.pal[SKIN_ROW][theirs]
    tim.pal[FUR_ROW] = pal
    idx = bytearray(tim.idx)
    # bare fur: the window's own (the closed frame) and, under it, the body's
    bare = [bytes(idx[v * tim.w + 48:v * tim.w + 72]) for v in range(16, 32)]
    bare += [bytes(idx[v * tim.w:v * tim.w + W]) for v in range(40, 48)]
    for i, frame in enumerate(FRAMES):
        patch = mouth_patch(face, frame)
        for v in range(H):
            for u in range(W):
                at = (16 + v) * tim.w + 48 + 24 * i + u
                idx[at] = SLOTS[patch[u, v]] if (u, v) in patch else bare[v][u]
    for v in range(H):                         # the resting window is the closed frame
        at = (16 + v) * tim.w + 48
        idx[(24 + v) * tim.w:(24 + v) * tim.w + W] = idx[at:at + W]
    tim.idx[:] = idx
    return tim.to_bytes()
