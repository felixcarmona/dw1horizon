#!/usr/bin/env python3
"""Net Harbor's nine port screens (ids 300-308). The structure of each one is an original screen's (its donor: tile
layout, TIMs, lights, read from the player's own disc at build time). Each has its own picture (art/, see its README); a
screen without `art` would get a GREY-BOX picture drawn here at build time from its shapes. The collision and exits come
from the shapes, traced over the pictures.

    python3 harbor.py OUT_DIR [FILE...]     writes OUT_DIR/<FILE>.MAP and <FILE>.TFS for each screen (or only those named)

SCREENS: everything is in picture pixels (the picture is `blocks` x 128 px).
  art      the picture in art/ (none: the grey box); `on_black`: an interior whose near-black surround is keyed to the
           pure black of colour 0, so the room sits on black at every time of day
  floor    polygons that are walkable (union); blocked  polygons cut out of them; open  polygons made walkable again after
           that (a door through a wall); water  polygons drawn as water in the grey box (never walkable)
  exits    {"warp": k, "box": [x0, y0, x1, y1], "spawn": [u, v], "face": [u, v], "target": [screen id, its warp]}
           the floor tiles inside the box leave by themselves (tile 110 + k); stepping out of screen `target[0]` by its warp
           `target[1]` puts the tamer at that warp's `spawn`, looking at its `face`. Every arrival has y = 0.
           The box must cover two tile rows (or columns) in the walking direction: the tamer's centre stops 100 units
           short of a wall, so an exit one tile deep against the picture's edge or a wall is only entered by wiggling.
  triggers {"kind": "step"|"use", "k": n, "box": [x0, y0, x1, y1]}: the plain floor tiles inside the box run the script's
           `@screen.on_step(k)` (collision value 51 + k) or, on ✕, `@screen.on_use(k)` (80 + k)
  toilet   [x0, y0, x1, y1]: its floor tiles are the toilet (120); the partner's walk points are in the screen's json
  low_tide {"png", "at", "pieces"}: the Reef's low-tide picture (an RGBA crop of the wet half, at `at`), cut into
           foreground pieces at background depth from one palette shared with the high-tide picture, hidden in the map;
           the script shows the first `pieces` map objects when the tide is low
  peace_piece {"png", "at", "pieces"}: the same for a piece shown over the finished picture once the arc's peace is made
           (the Tavern's anchor): an opaque RGBA crop at `at`, hidden in the map, the script shows the first `pieces` objects
Foreground cut-outs (things the tamer walks behind): maps/foreground/<FILE>.json, pieces in art/foreground/
(tools/maps/foreground_depth_a.py).
Camera: the same on every screen (distance 7200, pitch 65, projection 900: the tamer is the same size everywhere).
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', '..', '..')))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'what-the-island-forgot', 'maps'))
from mapbase import base_map, import_png, check_arrivals, trim_exit, Cam  # noqa: E402
from maps import reach  # noqa: E402
from maps.foreground_depth_a import apply as apply_foreground  # noqa: E402

CAMERA = (7200, 65)
PROJECTION = 900
SCREEN_DIR = os.path.join(HERE, '..', 'screens')
ART_DIR = os.path.join(HERE, '..', 'art')
FOREGROUND_DIR = os.path.join(HERE, 'foreground')
# the Reef's low-tide picture is this many map objects (instances 0..n-1); src/reef.py shows the same number
REEF_LOW_TIDE_PIECES = 30
# the Tavern's anchor (art/tavern-anchor.png, 68x88 px at (104, 58)) is cut into this many map objects, instances 0..n-1;
# src/tavern.py shows them once the party has put the anchor back on the wall
TAVERN_ANCHOR_PIECES = 3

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
    {   # 300 Dock: the sea above row 340 (the fishing water), the quay below, the way out on the east edge
        'id': 300, 'name': 'dock', 'file': 'DOCK01', 'donor': 'MAYO04B', 'blocks': (6, 5), 'regions': WATERSIDE, 'art': 'dock.png',
        'water': [rect(0, 0, 768, 340)],
        'floor': [rect(78, 362, 708, 610), rect(700, 395, 767, 515)],
        'blocked': [rect(0, 362, 78, 640), rect(0, 545, 160, 640), rect(60, 566, 495, 640), rect(612, 518, 768, 640),   # pipe racks, ropes and floats, crates, tins
                    rect(708, 345, 768, 392)],                                                                             # the lamp's base
        'labels': [('DOCK (fish: face the water)', 190, 230), ('→ PLAZA', 650, 470)],
        'exits': [{'warp': 0, 'box': [722, 395, 767, 515], 'spawn': [520, 480], 'face': [400, 480], 'target': [301, 0]}],
        # script triggers (picture pixels): the step band the tamer crosses going to the big net (section 51 + k), and the net itself, which ✕ uses (80 + k)
        'triggers': [{'kind': 'step', 'k': 0, 'box': [250, 400, 520, 424]}, {'kind': 'use', 'k': 1, 'box': [300, 363, 380, 388]}],
    },
    {   # 301 Plaza: the Tavern's door on the right, the Shipyard's gate on the left, a street north, the Dock south
        'id': 301, 'name': 'plaza', 'file': 'PLAZ01', 'donor': 'MAYO01', 'blocks': (6, 5), 'regions': WATERSIDE, 'art': 'plaza.png',
        'floor': [rect(40, 300, 740, 548), rect(300, 195, 455, 300), rect(345, 0, 430, 200), rect(290, 548, 484, 639)],
        'blocked': [rect(60, 90, 300, 300), rect(130, 300, 215, 322),                       # the Shipyard and its pipes
                    rect(20, 250, 135, 350), rect(296, 195, 340, 250),                       # the rowing boat, the crane's hook
                    [(455, 195), (745, 195), (745, 325), (640, 320), (470, 285)],            # the Tavern and the toilet
                    rect(316, 385, 458, 440), rect(112, 448, 186, 490), rect(592, 462, 696, 494),   # the market stand, the scale's foot, the bell's feet
                    rect(0, 548, 290, 640), rect(484, 548, 768, 640)],                       # the crate rows
        'open': [rect(524, 270, 574, 310), rect(215, 270, 262, 310)],                        # the Tavern's door and the Shipyard's gate, through the walls
        'labels': [('PLAZA', 330, 520), ('TAVERN', 520, 130), ('SHIPYARD', 100, 130), ('→ BREAKWATER', 440, 40), ('→ DOCK', 440, 620)],
        'exits': [{'warp': 0, 'box': [340, 612, 430, 639], 'spawn': [385, 540], 'face': [385, 300], 'target': [300, 0]},
                  {'warp': 1, 'box': [524, 272, 574, 288], 'spawn': [548, 330], 'face': [548, 520], 'target': [302, 0]},
                  {'warp': 2, 'box': [215, 272, 262, 288], 'spawn': [238, 335], 'face': [238, 520], 'target': [303, 0]},
                  {'warp': 3, 'box': [345, 0, 430, 30], 'spawn': [385, 110], 'face': [385, 400], 'target': [307, 0]}],
        'toilet': [690, 322, 720, 338],                                                      # the booth beside the Tavern (collision 120; its walk points: screens/301-plaza.json)
    },
    {   # 302 Tavern (The Torn Net): one room on black, two tables and the stove, the door at the bottom
        'id': 302, 'name': 'tavern', 'file': 'TAVN01', 'donor': 'ROOM05A', 'blocks': (4, 3), 'regions': NEUTRAL, 'art': 'tavern.png', 'on_black': True,
        'peace_piece': {'png': 'tavern-anchor.png', 'at': [104, 58], 'pieces': TAVERN_ANCHOR_PIECES},
        'floor': [[(75, 225), (250, 155), (270, 200), (350, 205), (445, 245), (300, 355), (200, 322)], rect(200, 320, 290, 372)],
        'blocked': [rect(250, 120, 350, 200), rect(115, 210, 215, 275), rect(325, 200, 420, 255),   # the stove, the left table, the right table
                    rect(140, 168, 236, 218)],                                                       # the strip along the bar behind Octomon (he stands in its mouth)
        'labels': [('THE TORN NET', 40, 90), ('→ PLAZA', 300, 360)],
        'exits': [{'warp': 0, 'box': [200, 345, 290, 375], 'spawn': [255, 290], 'face': [255, 150], 'target': [301, 1]}],
    },
    {   # 303 Shipyard: a workshop floor on black, a hull on the stocks
        'id': 303, 'name': 'shipyard', 'file': 'YARD01', 'donor': 'OMOC02', 'blocks': (5, 4), 'regions': NEUTRAL, 'art': 'shipyard.png', 'on_black': True,
        'floor': [[(130, 195), (515, 195), (588, 408), (57, 408)], rect(250, 400, 395, 492)],
        'blocked': [rect(228, 195, 422, 315), rect(125, 195, 228, 218), rect(65, 335, 150, 402), rect(455, 305, 578, 402)],   # hull, crates, ropes, anvil/tin/wheel
        'labels': [('SHIPYARD', 40, 70), ('HULL', 290, 230), ('→ PLAZA', 380, 480)],
        'exits': [{'warp': 0, 'box': [250, 458, 395, 490], 'spawn': [320, 385], 'face': [320, 200], 'target': [301, 2]}],
    },
    {   # 304 Reef: a sand plateau with a neck south (Breakwater) and one east (the cave, past the tide gate: step 0 on the neck);
        # at low tide the wet east half (art/reef-low-tide.png) is shown over the high-tide picture (src/reef.py)
        'id': 304, 'name': 'reef', 'file': 'REEF01', 'donor': 'MAYO00', 'blocks': (5, 6), 'regions': WATERSIDE, 'art': 'reef.png',
        'low_tide': {'png': 'reef-low-tide.png', 'at': [308, 152], 'pieces': REEF_LOW_TIDE_PIECES},
        'water': [rect(0, 0, 640, 768)],
        'floor': [[(145, 215), (330, 200), (440, 205), (505, 255), (520, 300), (515, 420), (535, 520), (505, 560), (430, 605), (430, 767),
                   (258, 767), (258, 612), (210, 575), (100, 540), (55, 460), (60, 330), (85, 250)],
                  rect(515, 310, 639, 425)],                                                 # the neck east (walkable at low tide: the step 0 gate)
        'blocked': [rect(135, 285, 285, 390), rect(283, 428, 400, 548), rect(392, 380, 522, 482), rect(415, 488, 492, 550),   # rock, boats, tin
                    rect(475, 240, 548, 290)],                                               # the hook's rock
        'labels': [('REEF', 120, 140), ('→ BREAKWATER', 250, 700), ('→ CAVE (low tide)', 380, 250)],
        'exits': [{'warp': 0, 'box': [258, 735, 430, 767], 'spawn': [345, 665], 'face': [345, 400], 'target': [307, 1]},
                  {'warp': 1, 'box': [600, 310, 639, 425], 'spawn': [480, 365], 'face': [200, 365], 'target': [305, 0]}],
        # step 0: the tide gate across the east neck; use 1: the giant hook; use 2: the pools (the plate)
        'triggers': [{'kind': 'step', 'k': 0, 'box': [520, 300, 560, 430]}, {'kind': 'use', 'k': 1, 'box': [470, 290, 520, 315]},
                     {'kind': 'use', 'k': 2, 'box': [270, 370, 320, 410]}],
    },
    {   # 305 Cave mouth: a shelf of cave floor along the sea, widening into a beach lobe, leaving higher on the east
        'id': 305, 'name': 'cave-mouth', 'file': 'COVE01', 'donor': 'TUNN07', 'blocks': (7, 4), 'regions': NEUTRAL, 'art': 'cave-mouth.png',
        'floor': [[(0, 222), (170, 220), (290, 212), (385, 203), (460, 205), (600, 212), (640, 200), (720, 168), (895, 165),
                   (895, 265), (760, 280), (700, 330), (660, 425), (600, 440), (560, 447), (430, 437), (380, 400), (360, 340),
                   (300, 330), (200, 318), (165, 300), (0, 300)]],
        'blocked': [rect(100, 290, 165, 335), rect(625, 170, 742, 222), rect(600, 325, 700, 430)],   # the rusty tin, the coral, the boat
        'labels': [('SEA CAVE MOUTH', 330, 140), ('← REEF', 40, 300), ('GALLERY →', 760, 150)],
        'exits': [{'warp': 0, 'box': [0, 225, 30, 295], 'spawn': [75, 258], 'face': [400, 258], 'target': [304, 1]},
                  {'warp': 1, 'box': [866, 170, 895, 260], 'spawn': [790, 215], 'face': [500, 250], 'target': [308, 0]}],
    },
    {   # 306 Deep Grotto: a chamber at the end of the cave, MetalSeadramon's pool at the back
        'id': 306, 'name': 'grotto', 'file': 'GROT01', 'donor': 'LEOM01', 'blocks': (5, 4), 'regions': NEUTRAL, 'art': 'grotto.png',
        'floor': [[(0, 258), (70, 250), (110, 205), (175, 205), (250, 232), (330, 238), (430, 225), (500, 200), (560, 215), (600, 260),
                   (610, 300), (585, 340), (560, 420), (470, 470), (330, 490), (220, 470), (110, 430), (40, 340), (0, 318)]],
        'blocked': [rect(262, 262, 392, 318), rect(455, 345, 565, 440), rect(105, 370, 180, 425)],   # the boat, crates and barrel, floats
        'npc_tiles': [(58, 45)],                # MetalSeadramon's tile in the pool, apart from the floor: an NPC must stand on floor
        'labels': [('DEEP GROTTO', 220, 100), ('← GALLERY', 40, 450)],
        'exits': [{'warp': 0, 'box': [0, 258, 48, 318], 'spawn': [140, 300], 'face': [450, 300], 'target': [308, 1]}],
        'triggers': [{'kind': 'use', 'k': 1, 'box': [200, 235, 300, 262]}],     # use 1: the shore of the pool
    },
    {   # 307 Breakwater: a narrow jetty that zigzags from the Plaza north to the Reef, a platform and a lookout spur (the chest)
        'id': 307, 'name': 'breakwater', 'file': 'BRKW01', 'donor': 'MAYO02_2', 'blocks': (5, 6), 'regions': WATERSIDE, 'art': 'breakwater.png',
        'water': [rect(0, 0, 640, 768)],
        'floor': [rect(260, 600, 380, 767),                                                                       # stem from the Plaza
                  [(170, 450), (200, 430), (440, 430), (470, 450), (470, 590), (440, 610), (200, 610), (170, 590)],   # platform
                  [(460, 455), (560, 455), (585, 475), (585, 510), (560, 530), (460, 530)],                       # lookout spur
                  rect(190, 240, 270, 440),                                                                       # narrow run north
                  [(190, 190), (210, 175), (420, 175), (420, 255), (190, 255)],                                   # the turn east
                  rect(340, 0, 420, 190)],                                                                        # stem to the Reef
        'blocked': [rect(178, 432, 196, 448), rect(444, 432, 462, 448), rect(178, 568, 196, 586), rect(444, 568, 462, 586)],   # the platform's four bollards
        'labels': [('BREAKWATER', 250, 500), ('→ REEF', 430, 40), ('→ PLAZA', 400, 700)],
        'exits': [{'warp': 0, 'box': [270, 737, 370, 767], 'spawn': [320, 690], 'face': [320, 500], 'target': [301, 3]},
                  {'warp': 1, 'box': [345, 0, 415, 30], 'spawn': [380, 95], 'face': [380, 220], 'target': [304, 0]}],
    },
    {   # 308 Gallery: in high on the west, down through a bend, along the bottom, up to the east; a dead-end pocket with the chest
        'id': 308, 'name': 'gallery', 'file': 'GALR01', 'donor': 'TUNN08', 'blocks': (7, 4), 'regions': NEUTRAL, 'art': 'gallery.png',
        'floor': [[(0, 115), (260, 110), (330, 150), (330, 215), (250, 215), (230, 182), (0, 182)],             # upper run
                  [(250, 150), (350, 150), (420, 250), (430, 400), (330, 420), (300, 300), (240, 220)],            # the bend down
                  [(320, 330), (600, 345), (680, 300), (720, 400), (620, 440), (330, 430)],                        # lower run
                  [(600, 300), (700, 235), (895, 230), (895, 330), (760, 335), (700, 400), (620, 400)],            # rise to the Grotto
                  [(110, 345), (310, 335), (340, 425), (130, 440), (90, 395)]],                                    # chest pocket
        'blocked': [rect(450, 328, 612, 348), rect(355, 405, 422, 462)],                                             # the foot of the coral, the crate
        'labels': [('SEA CAVE GALLERY', 430, 80), ('← COVE', 40, 90), ('GROTTO →', 760, 210)],
        'exits': [{'warp': 0, 'box': [0, 120, 40, 180], 'spawn': [110, 160], 'face': [300, 180], 'target': [305, 1]},
                  {'warp': 1, 'box': [866, 235, 895, 325], 'spawn': [790, 280], 'face': [500, 330], 'target': [306, 0]}],
        'triggers': [{'kind': 'step', 'k': 0, 'box': [730, 230, 770, 335]}],    # step 0: the tremor, across the rise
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
    for poly in s.get('open', []):
        d.polygon(poly, fill=255)
    return img


def picture(s, out_png):
    """The screen's picture from art/, as it is; an interior's near-black surround (every pixel of at most 12 in each
    channel joined to the border) made pure black, which the import gives colour 0."""
    from tools.image import Image
    im = Image.open(os.path.join(ART_DIR, s['art'])).convert('RGB')
    if s.get('on_black'):
        W, H = im.size
        px = bytearray(im.tobytes())
        dark = lambda i: max(px[3 * i:3 * i + 3]) <= 12
        seen = bytearray(W * H)
        todo = [y * W + x for y in range(H) for x in (0, W - 1)] + [y * W + x for x in range(W) for y in (0, H - 1)]
        while todo:
            i = todo.pop()
            if seen[i] or not dark(i):
                continue
            seen[i] = 1; px[3 * i:3 * i + 3] = b'\0\0\0'
            x, y = i % W, i // W
            if x: todo.append(i - 1)
            if x < W - 1: todo.append(i + 1)
            if y: todo.append(i - W)
            if y < H - 1: todo.append(i + W)
        im = Image.frombytes('RGB', (W, H), bytes(px))
    im.save(out_png)


def low_tide(s, m, out, tfs, key='low_tide'):
    """The Reef: the high-tide TFS and a low-tide one (the wet half over the high tide) from one palette, the wet half
    cut from the low-tide one into map objects at background depth, hidden until the script shows them. The Tavern's
    anchor (`peace_piece`) is the same: the picture without it is the screen's, the piece is cut from the picture with it."""
    from tools.image import Image
    lt = s[key]
    high = os.path.join(out, s['file'] + '.png'); low = os.path.join(out, s['file'] + '-low.png')
    band = os.path.join(ART_DIR, lt['png'])
    im = Image.open(high).convert('RGB'); piece = Image.open(band).convert('RGBA')
    im.paste(piece.convert('RGB'), tuple(lt['at']), piece.getchannel('A')); im.save(low)
    import_png(s['donor'], high, tfs, palette_from=[high, band])
    low_tfs = os.path.join(out, s['file'] + '-low.TFS')
    import_png(s['donor'], low, low_tfs, palette_from=[high, band])
    manifest = os.path.join(out, s['file'] + '-' + key.replace('_', '-') + '.json')
    json.dump({'collision': [], 'pieces': [{'name': key.replace('_', ' '), 'png': lt['png'], 'at': lt['at'], 'depth': [lt['at'][0], 0]}]},
              open(manifest, 'w'))
    before = len(m.sprites)
    apply_foreground(m, s['file'] + '-' + key.replace('_', '-'), low_tfs, out, ART_DIR)
    shown = [i for i, inst in enumerate(m.instances) if inst['flag'] != 1]
    assert shown == list(range(lt['pieces'])), f'{s["file"]}: the {key} is instances {shown}, the script shows 0..{lt["pieces"] - 1}'
    for i in shown:
        m.instances[i]['flag'] = 1                   # hidden (flag 1) until the script shows it (SET_OBJ_VISIBILITY n, 0)
        m.sprites[m.instances[i]['frames'][0]]['y'] = 10000   # at the very back: behind every character and object
    for f in (low, low_tfs, manifest):
        os.remove(f)
    print(f'{s["file"]}: {key} in {len(shown)} hidden map objects (definitions {before} -> {len(m.sprites)})')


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
    if 'toilet' in s:
        x0, y0, x1, y1 = s['toilet']
        for tx, tz, u, v in cam.tiles():
            if u is not None and x0 <= u <= x1 and y0 <= v <= y1 and col[tz * 100 + tx] == 0:
                col[tz * 100 + tx] = 120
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
    for tx, tz in s.get('npc_tiles', []):           # a lone tile for an NPC out of the tamer's reach (no floor next to it): not a
        assert all(m.collision[(tz + dz) * 100 + tx + dx] & 0x80 for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))), (tx, tz)
        m.collision[tz * 100 + tx] = 80 + 9          # wall, so the NPC may stand there; use trigger 9, which no script handles
    m.regionA, m.regionB = list(s['regions']), [-1, -1, -1, -1]
    out_png = os.path.join(out, s['file'] + '.png'); tfs = os.path.join(out, s['file'] + '.TFS')
    if 'art' in s:
        picture(s, out_png)
    else:
        draw(s, W, H, decl.get('day_night', False)).save(out_png)
    if 'low_tide' in s or 'peace_piece' in s:
        low_tide(s, m, out, tfs, 'low_tide' if 'low_tide' in s else 'peace_piece')
    else:
        import_png(s['donor'], out_png, tfs)
    os.remove(out_png)
    apply_foreground(m, s['file'], tfs, FOREGROUND_DIR, os.path.join(ART_DIR, 'foreground'))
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
