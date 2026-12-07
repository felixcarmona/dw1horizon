"""Native DW1 Elecmon recoloured: violet body, yellow fur and markings, red eyes, blue claws, cream belly.

VioletElecmon wears Elecmon's own mesh (ELEC.MMD; the wild Elecmon's EELE.MMD and ALLTIM entry 140 are the same mesh
and texture byte for byte) and Elecmon's own texture. Palette colours, the polygon CLUT rows of the muzzle and eye faces
and the texels of two lightnings on the sides of the head change, so every blink and mouth frame (texels copied inside the texture) carries the recolour. Every animation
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
CLAWS = (1, range(1, 6))        # row 1, colours 1..5
CLAW_BLUE = ((40, (33, 100, 117)), (110, (72, 117, 134)), (170, (92, 150, 172)), (220, (121, 164, 179)),
             (255, (131, 176, 192)))
VIOLET = (108, 104, 170)        # what a grey of luminance VIOLET_AT becomes
VIOLET_AT = 104
# the two lightnings on the sides of the head: {palette index: {texture row: columns}}
LIGHTNINGS = {
    13: {3: (30, 31), 4: (29, 30, 31), 8: (37, 38, 39, 40), 9: (19, 20, 39, 44), 10: (21, 44), 11: (23, 35, 36, 37),
         12: (24, 25, 26, 34, 35, 36, 37, 38), 13: (25, 26, 27, 28, 37, 38, 39, 40, 43, 44, 45),
         14: (17, 18, 19, 26, 27, 28, 38, 39, 40, 41, 42, 43), 15: (19, 20, 21, 27, 28, 29, 39, 40, 41),
         16: (20, 21, 27, 28, 29), 17: (24, 28, 29), 18: (22, 23, 24, 29), 19: (25,), 20: (23,),
         21: (24, 25, 26, 27, 28), 22: (26, 27, 28), 24: (32,), 25: (32, 33), 26: (32, 33, 34, 35)},
    4: {4: (17, 18, 19), 5: (19, 20, 21, 22), 6: (22, 23, 24, 25), 7: (23, 24, 25), 8: (22, 23), 9: (23,), 12: (18,),
        13: (19, 20, 21), 14: (21, 22, 23), 15: (23, 24, 25), 16: (24,), 17: (20,), 18: (20, 21), 19: (20, 21)},
}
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
        return encode(_ramp(PINK if b > r + 10 else GREY, _luminance(r, g, b)))
    texture.pal[EYE_ROW] = [eye(c) for c in first]
    _red_eyes(texture, first, mmd, encode)

    claws = texture.pal[CLAWS[0]]
    for i in CLAWS[1]:
        if claws[i]:
            blue = _ramp(CLAW_BLUE, _luminance(*mmd.c15_to_rgba(claws[i])[:3]))
            claws[i] = encode(1.22 * v for v in blue)

    for index, rows in LIGHTNINGS.items():
        for v, columns in rows.items():
            for u in columns:
                texture.idx[v * texture.w + u] = index
    for row in texture.pal:
        for i, colour in enumerate(row):
            if not colour:
                continue
            rgb = mmd.c15_to_rgba(colour)[:3]
            light = _brightness(rgb)
            if max(rgb) - min(rgb) <= 30 and 40 <= light <= 175:
                row[i] = encode(v * light / VIOLET_AT for v in VIOLET)
    return texture


def _brightness(rgb):
    return 0.3 * rgb[0] + 0.59 * rgb[1] + 0.11 * rgb[2]


def _red_eyes(texture, first, mmd, encode):
    """Redraw the eye colours of the eye row: the iris keeps Elecmon's own shading around the mean red."""
    eyes = texture.pal[EYE_ROW]
    ids = []
    for i, colour in enumerate(first):
        if colour:
            r, g, b = mmd.c15_to_rgba(colour)[:3]
            if max(r, g, b) - min(r, g, b) >= 14 and b > r + 10:
                ids.append(i)
    current = [mmd.c15_to_rgba(eyes[i])[:3] for i in ids]
    native = [mmd.c15_to_rgba(first[i])[:3] for i in ids]
    tinted = [c for c in current if min(c) < 180]
    base = [sum(c[k] for c in tinted) / len(tinted) for k in range(3)]
    current_light = sum(map(_brightness, current)) / len(current)
    native_light = sum(map(_brightness, native)) / len(native)
    base_light = _brightness(base)
    for i, colour in zip(ids, native):
        if min(colour) >= 200:
            eyes[i] = encode(colour)
            continue
        light = max(20, min(230, current_light + (_brightness(colour) - native_light) * 0.8))
        if light <= base_light:
            new = [q * light / base_light for q in base]
        else:
            new = [q + (255 - q) * (light - base_light) / (255 - base_light) for q in base]
        if colour[2] > colour[0] + 60 and _brightness(colour) < 80:      # the dark edge of the eye
            new = [q * 0.65 for q in (colour[2], colour[0], colour[1])]
        eyes[i] = encode(new)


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
