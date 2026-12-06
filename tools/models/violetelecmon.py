"""Native DW1 Elecmon recoloured: grey body, yellow fur and markings, pink eyes, cream claws.

VioletElecmon wears Elecmon's own mesh (ELEC.MMD; the wild Elecmon's EELE.MMD and ALLTIM entry 140 are the same mesh
and texture byte for byte) and Elecmon's own texture. Only palette colours and the polygon CLUT rows of the two eye
faces change, so every blink and mouth frame (texels copied inside the texture) carries the recolour. Every animation
program is copied without retiming or re-encoding; the eight technique slots point at Elecmon's own clips.
"""
import hashlib
from pathlib import Path

MODEL_SHA256 = '2f05fc39331e777b76cea7c2ba0b8c36c09935bcb69b50457e0aa00a7d743c5d'
TEXTURE_SHA256 = '48da2762d7a8abe2fd62591ce72706726cc161292dae4a5f8d3a5ebe57039662'
TEXTURE_ENTRY = 18
BONES = 25
HEAD_OBJECT = 1             # the piece of bone 3, the head, which carries the eyes
# (red, green, blue) ramps by luminance: (luminance, colour) stops
GREY = ((40, (0x18, 0x18, 0x21)), (90, (0x42, 0x42, 0x4a)), (140, (0x6b, 0x6b, 0x73)), (200, (0x8c, 0x8c, 0x94)),
        (255, (0x9c, 0x9c, 0xa4)))
YELLOW = ((40, (0x6b, 0x60, 0x10)), (100, (0xad, 0x9c, 0x18)), (150, (0xd6, 0xbd, 0x21)), (200, (0xef, 0xd6, 0x21)),
          (255, (0xff, 0xe7, 0x31)))
PINK = ((40, (0x42, 0x18, 0x29)), (100, (0x94, 0x4a, 0x63)), (160, (0xb5, 0x63, 0x7b)), (220, (0xe7, 0x84, 0x8c)),
        (255, (0xe7, 0xd6, 0xde)))
BODY_ROWS = (0, 1, 2, 3, 4, 15)
CLAWS = (1, range(1, 6))        # row 1, colours 1..5 stay Elecmon's cream
KEEP_RED = (3, (6, 7, 8))       # row 3, colours 6..8 (the tongue and mouth) stay red
GREY_FACE_ROW = 14              # the grey copy of row 3, drawn on the head's front face (the muzzle)
EYE_ROW = 13                    # row 0 with the blue eyes pink and everything else grey
# polygons of the head piece (object 1) that take the new rows: the two centre faces of row 3 and the four eye faces of
# row 0 (texture columns 125..145), found from Elecmon's rest pose
GREY_FACE_PRIMS = (14, 38)
EYE_PRIMS = (31, 46, 59, 68)
# the eight techniques read Elecmon's own clips (slot 46 + n); slot 54 (the training clip) repeats slot 46
TECHNIQUE_SLOTS = (49, 50, 51, 52, 46, 48, 48, 53)
EXTRA_SLOTS = {54: 46}
TABLE_SIZE = 61


def _luminance(r, g, b):
    return 0.299 * r + 0.587 * g + 0.114 * b


def _ramp(stops, light):
    for (l0, c0), (l1, c1) in zip(stops, stops[1:]):
        if light <= l1:
            t = max(0, (light - l0) / (l1 - l0))
            return tuple(c0[i] + (c1[i] - c0[i]) * t for i in range(3))
    return stops[-1][1]


def recolour(texture, mmd):
    """The texture with the body rows recoloured and the two new rows (13 and 14) written."""
    def encode(rgb):
        return mmd.rgba_to_c15(*(int(max(0, min(255, v))) for v in rgb))

    first, third = list(texture.pal[0]), list(texture.pal[3])
    for row_id in BODY_ROWS:
        row = texture.pal[row_id]
        for i, colour in enumerate(row):
            if not colour or (row_id == CLAWS[0] and i in CLAWS[1]):
                continue
            r, g, b = mmd.c15_to_rgba(colour)[:3]
            if max(r, g, b) - min(r, g, b) < 14:
                continue
            if b > r + 20:
                row[i] = encode(_ramp(YELLOW, _luminance(r, g, b)))
            elif r > b + 25 and r > g + 25 and not (row_id == KEEP_RED[0] and i in KEEP_RED[1]):
                row[i] = encode(_ramp(GREY, _luminance(r, g, b)))
    texture.pal[GREY_FACE_ROW] = [encode(_ramp(GREY, _luminance(*mmd.c15_to_rgba(c)[:3]))) if c else 0 for c in third]

    def eye(colour):
        if not colour:
            return 0
        r, g, b = mmd.c15_to_rgba(colour)[:3]
        if max(r, g, b) - min(r, g, b) < 14:
            return colour
        return encode(_ramp(PINK if b > r + 20 else GREY, _luminance(r, g, b)))
    texture.pal[EYE_ROW] = [eye(c) for c in first]
    return texture


def build(extracted):
    """Return (MMD, TIM) generated from the player's DW1 extraction."""
    import mmd
    import motionstorage

    extracted = Path(extracted)
    source = (extracted / 'CHDAT/MMD0/ELEC.MMD').read_bytes()
    texture = mmd.load_tim(str(extracted / 'CHDAT/ALLTIM.TIM'), TEXTURE_ENTRY)
    for data, expected in ((source, MODEL_SHA256), (texture.to_bytes(), TEXTURE_SHA256)):
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('VioletElecmon: native source SHA-256 mismatch')
    model = mmd.MMD.parse(source, BONES)
    recolour(texture, mmd)

    head = model.tmd.objects[HEAD_OBJECT]
    for ids, row in ((GREY_FACE_PRIMS, GREY_FACE_ROW), (EYE_PRIMS, EYE_ROW)):
        for primitive_id in ids:
            polygon = head.prims[primitive_id].decode()
            polygon['cba'] = (polygon['cba'] & 63) | ((488 + row) << 6)
            head.prims[primitive_id] = mmd.Prim.encode(polygon)

    # Read from a snapshot: the table is extended and several slots point at the same clip.
    native = list(model.anims.table)
    model.anims.table += [None] * max(0, TABLE_SIZE - len(native))
    for destination, slot in enumerate(TECHNIQUE_SLOTS, 46):
        if native[slot] is None:
            raise ValueError(f'VioletElecmon: native technique slot {slot} is empty')
        model.anims.table[destination] = native[slot]
    for destination, slot in EXTRA_SLOTS.items():
        model.anims.table[destination] = native[slot]
    result = model.build()
    motionstorage.require(result, BONES)
    return result, texture.to_bytes()
