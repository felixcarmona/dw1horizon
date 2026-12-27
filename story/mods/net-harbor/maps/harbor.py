#!/usr/bin/env python3
"""Net Harbor's nine port screens (ids 300-308), GREY-BOX: the structure of each one is an original screen's (its donor:
tile layout, TIMs, lights, read from the player's own disc at build time), the picture is a flat grey one drawn here at
build time (floor, water, buildings, labels), and the collision and exits come from the same shapes. No art is committed.
Real art replaces `draw()` later; the layout data (SCREENS) and the exits stay.

    python3 harbor.py OUT_DIR [FILE...]     writes OUT_DIR/<FILE>.MAP and <FILE>.TFS for each screen (or only those named)

SCREENS: everything is in picture pixels (the picture is `blocks` x 128 px).
  floor    polygons that are walkable (union); blocked  polygons cut out of them; water  polygons drawn as water (never walkable)
  exits    {"warp": k, "box": [x0, y0, x1, y1], "spawn": [u, v], "face": [u, v], "target": [screen id, its warp]}
           the floor tiles inside the box leave by themselves (tile 110 + k); stepping out of screen `target[0]` by its warp
           `target[1]` puts the tamer at that warp's `spawn`, looking at its `face`. Every arrival has y = 0.
  triggers {"kind": "step"|"use", "k": n, "box": [x0, y0, x1, y1]}: the plain floor tiles inside the box run the script's
           `@screen.on_step(k)` (collision value 51 + k) or, on ✕, `@screen.on_use(k)` (80 + k)
Camera: the same on every screen (distance 7200, pitch 65, projection 900: the tamer is the same size everywhere).
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', '..', '..')))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'what-the-island-forgot', 'maps'))
from mapbase import base_map, import_png, check_arrivals, trim_exit, Cam  # noqa: E402
from maps import reach  # noqa: E402

CAMERA = (7200, 65)
PROJECTION = 900
SCREEN_DIR = os.path.join(HERE, '..', 'screens')

# colours of the grey box
GROUND = (150, 150, 146)
WATER = (84, 92, 104)
WALL = (46, 46, 48)
DOOR = (210, 200, 120)
EXIT_ARROW = (240, 240, 240)

# Liked regions (docs/reference/liked-regions.md): 4 = water species, 9 = Gomamon's line; the cave is neutral as Secret Beach Cave.
WATERSIDE = [4, 9, -1, -1]
NEUTRAL = [-1, -1, -1, -1]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def lane(y0, y1, x1=895):
    return rect(0, y0, x1, y1)


SCREENS = [
    {   # 300 Dock: water above row 326 (the fishing patch's water test), a quay below, the way out on the east edge
        'id': 300, 'name': 'dock', 'file': 'DOCK01', 'donor': 'MAYO04B', 'blocks': (6, 5), 'regions': WATERSIDE,
        'water': [rect(0, 0, 768, 340)],
        'floor': [rect(60, 345, 708, 610), rect(700, 400, 767, 560)],
        'labels': [('DOCK (fish: face the water)', 190, 230), ('→ PLAZA', 650, 470)],
        'exits': [{'warp': 0, 'box': [735, 400, 767, 560], 'spawn': [520, 480], 'face': [400, 480], 'target': [301, 0]}],
        # script triggers (picture pixels): the step band the tamer crosses going to the big net (section 51 + k), and the net itself, which ✕ uses (80 + k)
        'triggers': [{'kind': 'step', 'k': 0, 'box': [250, 400, 520, 424]}, {'kind': 'use', 'k': 1, 'box': [300, 346, 380, 372]}],
    },
    {   # 301 Plaza: two buildings (Taberna door right, Shipyard gate left), a street north, the Dock south
        'id': 301, 'name': 'plaza', 'file': 'PLAZ01', 'donor': 'MAYO01', 'blocks': (6, 5), 'regions': WATERSIDE,
        'floor': [rect(60, 205, 708, 610), rect(340, 0, 430, 210), rect(340, 600, 430, 639),
                  rect(560, 170, 620, 210), rect(180, 170, 240, 210)],
        'blocked': [[(345, 400), (385, 380), (425, 400), (385, 420)]],
        'wall': [rect(60, 90, 330, 205), rect(440, 90, 708, 205)],
        'doors': [rect(560, 170, 620, 205), rect(180, 170, 240, 205)],
        'labels': [('PLAZA', 330, 520), ('TAVERN', 520, 130), ('SHIPYARD', 100, 130), ('→ BREAKWATER', 440, 40), ('→ DOCK', 440, 620)],
        'exits': [{'warp': 0, 'box': [340, 612, 430, 639], 'spawn': [385, 540], 'face': [385, 300], 'target': [300, 0]},
                  {'warp': 1, 'box': [560, 172, 620, 200], 'spawn': [590, 290], 'face': [590, 520], 'target': [302, 0]},
                  {'warp': 2, 'box': [180, 172, 240, 200], 'spawn': [210, 290], 'face': [210, 520], 'target': [303, 0]},
                  {'warp': 3, 'box': [340, 0, 430, 30], 'spawn': [385, 110], 'face': [385, 400], 'target': [307, 0]}],
    },
    {   # 302 Tavern (The Torn Net): one room, the door at the bottom
        'id': 302, 'name': 'tavern', 'file': 'TAVN01', 'donor': 'ROOM05A', 'blocks': (4, 3), 'regions': NEUTRAL,
        'floor': [rect(30, 130, 482, 350), rect(215, 340, 295, 383)],
        'blocked': [rect(60, 150, 300, 185), rect(350, 230, 420, 270), rect(100, 260, 170, 300)],
        'labels': [('THE TORN NET', 40, 90), ('→ PLAZA', 300, 360)],
        'exits': [{'warp': 0, 'box': [215, 355, 295, 383], 'spawn': [255, 290], 'face': [255, 150], 'target': [301, 1]}],
    },
    {   # 303 Shipyard: a workshop floor with a hull on the stocks
        'id': 303, 'name': 'shipyard', 'file': 'YARD01', 'donor': 'OMOC02', 'blocks': (5, 4), 'regions': NEUTRAL,
        'floor': [rect(40, 110, 600, 470), rect(270, 460, 370, 511)],
        'blocked': [rect(200, 190, 440, 290)],
        'labels': [('SHIPYARD', 40, 70), ('HULL', 290, 230), ('→ PLAZA', 380, 480)],
        'exits': [{'warp': 0, 'box': [270, 480, 370, 511], 'spawn': [320, 410], 'face': [320, 200], 'target': [301, 2]}],
    },
    {   # 304 Reef: a plateau with a neck south (Breakwater) and one east (the cave, past the tide gate: step 0 on the neck)
        'id': 304, 'name': 'reef', 'file': 'REEF01', 'donor': 'MAYO00', 'blocks': (5, 6), 'regions': WATERSIDE,
        'water': [rect(0, 0, 640, 768)],
        'floor': [rect(110, 180, 540, 620), rect(260, 610, 380, 767), rect(530, 300, 639, 430)],
        'blocked': [rect(200, 300, 260, 360), rect(330, 450, 400, 510)],
        'labels': [('REEF', 120, 140), ('→ BREAKWATER', 250, 700), ('→ CAVE (low tide)', 380, 250)],
        'exits': [{'warp': 0, 'box': [250, 735, 390, 767], 'spawn': [320, 660], 'face': [320, 400], 'target': [307, 1]},
                  {'warp': 1, 'box': [600, 300, 639, 430], 'spawn': [480, 365], 'face': [200, 365], 'target': [305, 0]}],
        # step 0: the tide gate across the east neck; use 1: the giant hook by the arch; use 2: the pools (the plate)
        'triggers': [{'kind': 'step', 'k': 0, 'box': [548, 300, 585, 430]}, {'kind': 'use', 'k': 1, 'box': [495, 270, 530, 300]},
                     {'kind': 'use', 'k': 2, 'box': [270, 370, 320, 410]}],
    },
    {   # 305 Cave mouth: a wide passage west-east
        'id': 305, 'name': 'cave-mouth', 'file': 'COVE01', 'donor': 'TUNN07', 'blocks': (7, 4), 'regions': NEUTRAL,
        'floor': [lane(180, 430)],
        'blocked': [rect(200, 230, 260, 280), rect(450, 330, 520, 390), rect(650, 220, 720, 270)],
        'labels': [('SEA CAVE MOUTH', 330, 140), ('← REEF', 40, 440), ('GALLERY →', 780, 440)],
        'exits': [{'warp': 0, 'box': [0, 240, 30, 360], 'spawn': [120, 300], 'face': [500, 300], 'target': [304, 1]},
                  {'warp': 1, 'box': [866, 240, 896, 360], 'spawn': [776, 300], 'face': [400, 300], 'target': [308, 0]}],
    },
    {   # 306 Deep Grotto: a chamber at the end of the cave
        'id': 306, 'name': 'grotto', 'file': 'GROT01', 'donor': 'LEOM01', 'blocks': (5, 4), 'regions': NEUTRAL,
        'floor': [[(100, 150), (540, 150), (600, 260), (540, 440), (100, 440), (40, 300)], rect(0, 260, 130, 340)],
        'blocked': [rect(300, 270, 340, 310)],
        'labels': [('DEEP GROTTO', 220, 100), ('← GALLERY', 40, 450)],
        'exits': [{'warp': 0, 'box': [0, 260, 30, 340], 'spawn': [140, 300], 'face': [450, 300], 'target': [308, 1]}],
        'triggers': [{'kind': 'use', 'k': 1, 'box': [190, 240, 290, 275]}],     # use 1: the shore of the pool
    },
    {   # 307 Breakwater: a causeway with a platform, from the Plaza north to the Reef
        'id': 307, 'name': 'breakwater', 'file': 'BRKW01', 'donor': 'MAYO02_2', 'blocks': (5, 6), 'regions': WATERSIDE,
        'water': [rect(0, 0, 640, 768)],
        'floor': [rect(200, 600, 440, 767), rect(280, 200, 360, 610), rect(180, 300, 460, 520), rect(270, 0, 370, 210)],
        'labels': [('BREAKWATER', 200, 250), ('→ REEF', 380, 40), ('→ PLAZA', 460, 700)],
        'exits': [{'warp': 0, 'box': [240, 735, 400, 767], 'spawn': [320, 650], 'face': [320, 400], 'target': [301, 3]},
                  {'warp': 1, 'box': [260, 0, 380, 30], 'spawn': [320, 110], 'face': [320, 400], 'target': [304, 0]}],
    },
    {   # 308 Gallery: a long passage between the cave mouth and the Grotto
        'id': 308, 'name': 'gallery', 'file': 'GALR01', 'donor': 'TUNN08', 'blocks': (7, 4), 'regions': NEUTRAL,
        'floor': [lane(170, 440)],
        'blocked': [rect(160, 330, 230, 390), rect(380, 210, 460, 260), rect(600, 320, 680, 380)],
        'labels': [('SEA CAVE GALLERY', 330, 130), ('← COVE', 40, 450), ('GROTTO →', 780, 450)],
        'exits': [{'warp': 0, 'box': [0, 240, 30, 360], 'spawn': [120, 300], 'face': [500, 300], 'target': [305, 1]},
                  {'warp': 1, 'box': [866, 240, 896, 360], 'spawn': [776, 300], 'face': [400, 300], 'target': [306, 0]}],
        'triggers': [{'kind': 'step', 'k': 0, 'box': [800, 170, 860, 440]}],    # step 0: the tremor, before the way to the Grotto
    },
]


def draw(s, W, H, exterior):
    """The grey picture of a screen: ground colour everywhere, water, the floor, walls and doors, labels, exit arrows."""
    from tools.image import Image, ImageDraw
    img = Image.new('RGB', (W, H), WALL)
    d = ImageDraw.Draw(img)
    if exterior:
        d.rectangle([0, 0, W, H], fill=(112, 112, 108))
    for poly in s.get('water', []):
        d.polygon(poly, fill=WATER)
    for poly in s['floor']:
        d.polygon(poly, fill=GROUND)
    for poly in s.get('wall', []) + s.get('blocked', []):
        d.polygon(poly, fill=WALL)
    for poly in s.get('doors', []):
        d.polygon(poly, fill=DOOR)
    for v in range(0, H, 128):                       # the 128 px blocks of the picture, faint, so a walk shows the movement
        d.line([(0, v), (W, v)], fill=(120, 120, 116))
    for u in range(0, W, 128):
        d.line([(u, 0), (u, H)], fill=(120, 120, 116))
    for text, u, v in s.get('labels', []):
        d.text((u, v), text, fill=EXIT_ARROW)
    return img


def floor_mask(s, W, H):
    from tools.image import Image, ImageDraw
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)
    for poly in s['floor']:
        d.polygon(poly, fill=255)
    for poly in s.get('blocked', []):
        d.polygon(poly, fill=0)
    return img


def build_screen(s, out):
    decl = json.load(open(os.path.join(SCREEN_DIR, f'{s["id"]}-{s["name"]}.json')))
    assert decl['file'] == s['file'] and decl['id'] == s['id'], s['file']
    m = base_map(s['donor'], *CAMERA); m.projection = PROJECTION
    W, H = m.width * 128, m.height * 128
    assert (m.width, m.height) == tuple(s['blocks']), f'{s["file"]}: donor {s["donor"]} is {m.width}x{m.height} blocks'
    cam = Cam(m)
    mask = floor_mask(s, W, H)
    col = [0x80] * 10000
    for tx, tz, u, v in cam.tiles():
        if u is None or not (0 <= u < W and 0 <= v < H) or not mask.getpixel((u, v)):
            continue
        col[tz * 100 + tx] = 0
        for e in s['exits']:
            x0, y0, x1, y1 = e['box']
            if x0 <= u <= x1 and y0 <= v <= y1:
                col[tz * 100 + tx] = 110 + e['warp']
    for t in s.get('triggers', []):                  # step 51 + k, use 80 + k: only on floor tiles that are still plain floor
        x0, y0, x1, y1 = t['box']
        for tx, tz, u, v in cam.tiles():
            if u is not None and x0 <= u <= x1 and y0 <= v <= y1 and col[tz * 100 + tx] == 0:
                col[tz * 100 + tx] = (51 if t['kind'] == 'step' else 80) + t['k']
    m.collision = col
    for e in s['exits']:
        a = cam.world(*e['spawn']); f = cam.world(*e['face'])
        m.warps[e['warp']].update({'x': a[0], 'y': 0, 'z': a[1], 'rotation': cam.arrival_rotation(a, f),
                                   'targetMap': e['target'][0], 'targetExit': e['target'][1]})
        e['spawn_world'], e['face_world'] = a, f
    for e in s['exits']:
        trim_exit(m, e['warp'], e['spawn_world'], e['face_world'])
    for _ in range(8):                               # a floor edge the camera slants leaves one-tile notches the tamer could be stuck in: close them
        notches = reach.trap_tiles(m)
        if not notches:
            break
        for tx, tz in notches:
            m.collision[tz * 100 + tx] = 0x80
    m.regionA, m.regionB = list(s['regions']), [-1, -1, -1, -1]
    out_png = os.path.join(out, s['file'] + '.png')
    draw(s, W, H, decl.get('day_night', False)).save(out_png)
    import_png(s['donor'], out_png, os.path.join(out, s['file'] + '.TFS'))
    os.remove(out_png)
    check_arrivals(m, s['file'])
    open(os.path.join(out, s['file'] + '.MAP'), 'wb').write(m.build())
    print(f'{s["file"]}: donor {s["donor"]}, free tiles {col.count(0)}, exit tiles {sum(1 for v in col if 110 <= v < 120)}')


def main(out, *only):
    os.makedirs(out, exist_ok=True)
    for s in SCREENS:
        if not only or s['file'] in only:
            build_screen(s, out)


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(*sys.argv[1:])
