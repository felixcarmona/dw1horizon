#!/usr/bin/env python3
"""The World Map's data file, ETCDAT/WMAP.DAT (docs/mods/world-map.md): a thumbnail of every screen's background, where
each screen sits on the map and how the screens' exits join. Nothing of the game's art is committed: the thumbnails
and the exit positions are made at build time from the player's own .MAP and .TFS files (the story mod's new screens
from its maps folder). What is committed is ours: content/tables/world-map.json, the links between screens (from
tools/world_audit.py), the screens that are one place (File City's 37 layouts), and where each place sits
(`layout`, a layout tool for developers).

  world_map.py pack OUT.DAT [--maps DIR]     the file the build makes (derive step worldmap)
  world_map.py links                          rewrite the "links" of the table from tools/world_audit.py (needs its inputs)
  world_map.py layout [--maps DIR]            rewrite the "cells" of the table (places screens on a grid)
  world_map.py sheet OUT.png [--maps DIR]     a picture of the whole map (needs Pillow; a developer's check)

File layout (little endian; docs/mods/world-map.md has the reasons):
  header, padded to whole sectors:
    0   "WMP1", u16 nodes, u16 links, u16 areas, u16 header sectors
    16  nodes, 12 bytes: u16 screen, i16 x, i16 y (the centre on the canvas), u8 w, u8 h (the thumbnail), u8 area, u8 0,
        u16 sector (of its thumbnail, from the file's start)
    ..  links, 8 bytes: u16 a (bit 15: a hidden link, shown only when both ends were visited), u16 b (node numbers),
        u8 ax, ay, bx, by (where the exit is on each thumbnail, 0..255)
    ..  u16 [512] the node of each screen id (0xFFFF: not on the map)
  u16 [512] the sector of each screen's own thumbnail (0: none): a place that is several screens of one scenery
        (File City's upper and lower layouts...) shows the one the player has
  then one sector per thumbnail: 16 x u16 palette (15-bit colours), then the 4 bits a pixel, rows of w / 2 bytes.
"""
import glob
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import dwmap  # noqa: E402
import world_map_route as R  # noqa: E402

TABLE = os.path.join(ROOT, 'content', 'tables', 'world-map.json')
SECTOR = 2048
MAX_SCREEN = 512
SCALE = 1 / 12
THUMB_W, THUMB_H = 64, 62          # the biggest thumbnail: its 4 bits a pixel and its palette fill one sector
NO_NODE = 0xFFFF
FOG = (60, 48)                     # the viewer's "?" tile (mod_world_map.c FOG_W, FOG_H)
STAMP = (30, 24)                   # the island view's picture of an area
STAMP_BYTES = 32 + STAMP[0] // 2 * STAMP[1]
STAMPS_PER_SECTOR = SECTOR // STAMP_BYTES
ISL_ORG = (20, 44)                 # the centre of the island view's cell (0, 0), and the pitch between cells
ISL_PITCH = (40, 38)
ISL_COLS, ISL_ROWS = 8, 5
MAX_HDR_SECTORS = 8                # the viewer's scratch for the header (mod_world_map.c)
SAMPLES = 4                        # a thumbnail pixel is the average of SAMPLES x SAMPLES points of its box


def load_table(path=TABLE):
    with open(path) as f:
        return json.load(f)


def screen_files(root=ROOT, extra=()):
    """{screen id: map file name} of the original screens (content/screens) and the story mod's new ones."""
    out = {}
    for d in [os.path.join(root, 'content', 'screens')] + list(extra):
        for p in sorted(glob.glob(os.path.join(d, '*.json'))):
            with open(p) as f:
                x = json.load(f)
            if x.get('file'):
                out[x['id']] = x['file']
    return out


def new_screen_dirs(root=ROOT):
    return [os.path.join(root, 'story', 'mods', 'what-the-island-forgot', 'screens')]


def find_map(root, name, maps_dir=None):
    """The (.MAP path, .TFS path) of a screen's file: the story's maps folder first, then the player's disc."""
    cands = []
    if maps_dir:
        cands += [os.path.join(maps_dir, sub, name) for sub in ('retouch', 'screens')]
    cands += [p[:-4] for p in glob.glob(os.path.join(root, 'extracted', 'MAP', '*', name + '.MAP'))]
    for c in cands:
        if os.path.exists(c + '.MAP') and os.path.exists(c + '.TFS'):
            return c + '.MAP', c + '.TFS'
    return None


def open_map(paths):
    m = dwmap.MapFile(open(paths[0], 'rb').read())
    t = dwmap.TfsFile(open(paths[1], 'rb').read())
    return m, t


# ------------------------------------------------------------------------------------------------ thumbnails
def _quantize(rgb, w, h):
    """rgb: w*h tuples (0..255). 16 colours (median cut over the 15-bit colours), dithered; returns (palette of 16 15-bit
    values, indices)."""
    hist = {}
    for c in rgb:
        k = (c[0] & 0xF8, c[1] & 0xF8, c[2] & 0xF8)
        hist[k] = hist.get(k, 0) + 1
    pal = dwmap.median_cut(hist, 16)
    pal = [(p[0] & 0xF8, p[1] & 0xF8, p[2] & 0xF8) for p in pal]
    err = [[0.0, 0.0, 0.0] for _ in range(w * h)]
    idx = bytearray(w * h)
    cache = {}
    for y in range(h):
        for x in range(w):
            o = y * w + x
            c = rgb[o]
            r, g, b = (min(255.0, max(0.0, c[0] + err[o][0])), min(255.0, max(0.0, c[1] + err[o][1])),
                       min(255.0, max(0.0, c[2] + err[o][2])))
            key = (int(r) >> 2, int(g) >> 2, int(b) >> 2)
            j = cache.get(key)
            if j is None:
                j = min(range(16), key=lambda i: (pal[i][0] - r) ** 2 + (pal[i][1] - g) ** 2 + (pal[i][2] - b) ** 2)
                cache[key] = j
            idx[o] = j
            e = (r - pal[j][0], g - pal[j][1], b - pal[j][2])
            for dx, dy, f in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
                if 0 <= x + dx < w and y + dy < h:
                    q = err[(y + dy) * w + x + dx]
                    q[0] += e[0] * f * 0.8
                    q[1] += e[1] * f * 0.8
                    q[2] += e[2] * f * 0.8
    return [dwmap.rgb_to_bgr555(*p) for p in pal], idx


def thumbnail(m, t, clut=0):
    """(w, h, palette, indices) of a screen's daytime background, at most 1/12 and inside THUMB_W x THUMB_H."""
    pos, cols, rows = t.layout(m)
    tiles = {p: px for p, (_, px) in zip(pos, t.tiles)}
    W, H = cols * 128, rows * 128
    s = min(SCALE, THUMB_W / W, THUMB_H / H)
    w = max(2, int(W * s + 0.5)) & ~1
    h = max(2, int(H * s + 0.5))
    pal = [dwmap.bgr555_to_rgb(c) for c in t.cluts[clut]]
    black = bytes(128 * 128)
    rgb = []
    bw, bh = W / w, H / h
    for oy in range(h):
        ys = [min(H - 1, int((oy + (k + 0.5) / SAMPLES) * bh)) for k in range(SAMPLES)]
        for ox in range(w):
            xs = [min(W - 1, int((ox + (k + 0.5) / SAMPLES) * bw)) for k in range(SAMPLES)]
            r = g = b = 0
            for y in ys:
                for x in xs:
                    p = pal[tiles.get((x >> 7, y >> 7), black)[(y & 127) * 128 + (x & 127)]]
                    r += p[0]
                    g += p[1]
                    b += p[2]
            n = SAMPLES * SAMPLES
            rgb.append((r // n, g // n, b // n))
    colours, idx = _quantize(rgb, w, h)
    return w, h, colours, idx


def thumb_sector(w, h, colours, idx):
    out = bytearray(struct.pack('<16H', *colours))
    for y in range(h):
        for x in range(0, w, 2):
            out.append(idx[y * w + x] | idx[y * w + x + 1] << 4)
    assert len(out) <= SECTOR, (w, h)
    return bytes(out).ljust(SECTOR, b'\0')


# ------------------------------------------------------------------------------------------------ exits
def exit_anchor(m, slot):
    if m is None:
        return None
    """Where a warp slot is on the screen's background, as (fx, fy) in 0..1, or None when the slot is unused."""
    if not 0 <= slot < len(m.warps) or not dwmap.warp_used(m.warps[slot]):
        return None
    w = m.warps[slot]
    p = dwmap.project(m, dwmap.camera_basis(m), (w['x'], 0, w['z']))
    if not p:
        return None
    return (min(max(p[0] / (m.width * 128), 0.04), 0.96), min(max(p[1] / (m.height * 128), 0.06), 0.94))


def edge_anchor(towards, w, h):
    """Where a line to a point at (dx, dy) leaves a w x h rectangle's centre, as (fx, fy) in 0..1."""
    dx, dy = towards
    if dx == 0 and dy == 0:
        return (0.5, 0.5)
    k = min((w / 2) / abs(dx) if dx else 1e9, (h / 2) / abs(dy) if dy else 1e9)
    return (0.5 + dx * k / w, 0.5 + dy * k / h)


# ------------------------------------------------------------------------------------------------ the file
def groups_of(table):
    """{screen id: the id of the place it is part of} (a place is its first screen's thumbnail)."""
    rep = {}
    for g in table['groups']:
        for s in g:
            rep[s] = g[0]
    return rep


def pack(root=ROOT, maps_dir=None, table=None, log=None):
    table = table or load_table()
    files = screen_files(root, new_screen_dirs(root))
    rep = groups_of(table)
    cells = {int(k): v for k, v in table['cells'].items()}
    px, py = table['pitch']
    nodes = []          # (screen, cell, (w, h, colours, idx), the map)
    maps = {}
    variants = []       # (screen, thumbnail): a place's other sceneries, shown when the player has them
    for sid in sorted(cells):
        name = files.get(sid)
        paths = find_map(root, name, maps_dir) if name else None
        if not paths:
            if log:
                log(f'world map: screen {sid} has no map here, left out')
            continue
        m, t = open_map(paths)
        maps[sid] = m
        nodes.append((sid, cells[sid], thumbnail(m, t)))
    index = {n[0]: i for i, n in enumerate(nodes)}
    for sid in sorted(rep):
        if sid in index or rep[sid] not in index:
            continue
        name = files.get(sid)
        paths = find_map(root, name, maps_dir) if name else None
        if not paths:
            continue
        m, t = open_map(paths)
        maps[sid] = m
        th = thumbnail(m, t)
        base = nodes[index[rep[sid]]][2]
        if (th[0], th[1]) != (base[0], base[1]):
            raise SystemExit(f'world map: screen {sid} ({name}) is {th[0]}x{th[1]}, its place {rep[sid]} is {base[0]}x{base[1]}')
        variants.append((sid, th))
    if len(nodes) > 400:
        raise SystemExit('world map: too many nodes for the viewer')
    # a screen's maps: the members of a place keep their own for the exits
    def map_of(sid):
        if sid in maps:
            return maps[sid]
        name = files.get(sid)
        paths = find_map(root, name, maps_dir) if name else None
        if paths:
            maps[sid] = dwmap.MapFile(open(paths[0], 'rb').read())
            return maps[sid]
        return None
    links = []
    seen = set()
    hidden_from = set(table.get('hiddenScreens', ()))
    for a, sa, b, sb in table['links']:
        ra, rb = rep.get(a, a), rep.get(b, b)
        if ra not in index or rb not in index or ra == rb:
            continue
        key = (min(ra, rb), max(ra, rb))
        if key in seen:
            continue
        seen.add(key)
        # the exits: of the screen the link names, on the thumbnail of its place
        ends = []
        for sid, slot, node, other in ((a, sa, ra, rb), (b, sb, rb, ra)):
            m = map_of(sid)
            an = exit_anchor(m, slot) if m else None
            if an is None:
                ca, cb = nodes[index[node]][1], nodes[index[other]][1]
                th = nodes[index[node]][2]
                an = edge_anchor(((cb[0] - ca[0]) * px, (cb[1] - ca[1]) * py), th[0], th[1])
            ends.append(an)
        hidden = (ra >= 255) != (rb >= 255) or ra in hidden_from or rb in hidden_from
        links.append((index[ra], index[rb], ends[0], ends[1], hidden))
    # each link's route through the gutters, and the exits moved along their side to meet it
    points = []
    routed = []     # (a, b, ax, ay, bx, by, first, count, sides, hidden)
    for a, b, ea, eb, hid in links:
        res = []
        for n, e in ((a, ea), (b, eb)):
            sid, cell, th = nodes[n]
            res.append(((cell[0] * px + (e[0] - 0.5) * th[0], cell[1] * py + (e[1] - 0.5) * th[1])))
        sa, sb, pts, anc_a, anc_b = R.route((px, py), (0, 0), nodes[a][1], nodes[b][1], res[0], res[1], FOG)
        fr = []
        for n, an in ((a, anc_a), (b, anc_b)):
            sid, cell, th = nodes[n]
            fr += [clamp01((an[0] - cell[0] * px) / th[0] + 0.5), clamp01((an[1] - cell[1] * py) / th[1] + 0.5)]
        routed.append((a, b, fr, len(points), len(pts), sa | sb << 4, hid))
        points += pts
    # the areas (the island view): which node is in which, their routes between each other, their stamps
    areas = []
    for ar in table.get('areas', []):       # an area none of whose places has a map here (a build without the story's) is left out
        have = [rep.get(x, x) for x in ar['screens'] if rep.get(x, x) in index]
        if have:
            areas.append(dict(ar, rep=ar['rep'] if rep.get(ar['rep'], ar['rep']) in index else have[0]))
    area_of = {}
    for k, ar in enumerate(areas):
        for sid in ar['screens']:
            area_of.setdefault(rep.get(sid, sid), k)
    node_area = [area_of.get(n[0], 0) for n in nodes]
    arep = []
    for ar in areas:
        arep.append(index[rep.get(ar['rep'], ar['rep'])])
    pairs = {}
    for a, b, _, _, hid in links:
        ka, kb = node_area[a], node_area[b]
        if ka != kb:
            key = (min(ka, kb), max(ka, kb))
            pairs[key] = pairs.get(key, True) and hid
    alinks = []
    spread = {}
    for rounds in range(2):
        alinks = []
        apoints = []
        sides = {}
        for (ka, kb), hid in sorted(pairs.items()):
            ca, cb = areas[ka]['slot'], areas[kb]['slot']
            anc = []
            for k, other in ((ka, kb), (kb, ka)):
                cx, cy = ISL_ORG[0] + areas[k]['slot'][0] * ISL_PITCH[0], ISL_ORG[1] + areas[k]['slot'][1] * ISL_PITCH[1]
                off = spread.get((k, other), (0, 0))
                anc.append((cx + off[0], cy + off[1]))
            sa, sb, pts, _, _ = R.route(ISL_PITCH, ISL_ORG, ca, cb, anc[0], anc[1], STAMP, bounds=(0, 0, ISL_COLS, ISL_ROWS))
            alinks.append((ka, kb, len(apoints), len(pts), sa | sb << 4, hid))
            apoints += pts
            sides.setdefault((ka, sa), []).append((kb, apoints[-len(pts):][0]))
            sides.setdefault((kb, sb), []).append((ka, pts[-1]))
        # spread the exits of one side of a stamp along it, in the order of where their first bend goes
        spread = {}
        for (k, side), lst in sides.items():
            lst.sort(key=lambda t: (t[1][1], t[1][0]) if side < 2 else (t[1][0], t[1][1]))
            span = (STAMP[1] if side < 2 else STAMP[0]) - 8
            for i, (other, _) in enumerate(lst):
                o = 0 if len(lst) == 1 else -span / 2 + span * i / (len(lst) - 1)
                spread[(k, other)] = (0, o) if side < 2 else (o, 0)
    stamps = [stamp_of(nodes[arep[k]][2]) for k in range(len(areas))]
    n_stamp_sectors = (len(stamps) + STAMPS_PER_SECTOR - 1) // STAMPS_PER_SECTOR
    pool = points + [(x, y) for x, y in apoints]
    n_hdr = 16 + 12 * len(nodes) + 12 * len(routed) + 12 * len(alinks) + 8 * len(areas) + 4 * len(pool) + 4 * MAX_SCREEN
    hdr_sectors = (n_hdr + SECTOR - 1) // SECTOR
    if hdr_sectors > MAX_HDR_SECTORS:
        raise SystemExit(f'world map: the header takes {hdr_sectors} sectors, the viewer reads at most {MAX_HDR_SECTORS} (mod_world_map.c)')
    # thumbnails in reading order (a view's thumbnails are near each other in the file)
    order = sorted(range(len(nodes)), key=lambda i: (nodes[i][1][1] // 4, nodes[i][1][0], nodes[i][1][1]))
    first_thumb = hdr_sectors + n_stamp_sectors
    sector = {i: first_thumb + k for k, i in enumerate(order)}
    vsector = {sid: first_thumb + len(order) + k for k, (sid, _) in enumerate(variants)}
    out = bytearray(b'WMP2' + struct.pack('<HHHHHH', len(nodes), len(routed), len(areas), hdr_sectors, len(alinks), len(pool)))
    for i, (sid, cell, th) in enumerate(nodes):
        out += struct.pack('<HhhBBBBH', sid, cell[0] * px, cell[1] * py, th[0], th[1], node_area[i], 0, sector[i])
    for a, b, fr, first, count, sides_, hid in routed:
        out += struct.pack('<HHBBBBHBB', a | (0x8000 if hid else 0), b, *(int(round(v * 255)) for v in fr), first, count, sides_)
    for ka, kb, first, count, sides_, hid in alinks:
        out += struct.pack('<HHBBBBHBB', ka | (0x8000 if hid else 0), kb, 0, 0, 0, 0, len(points) + first, count, sides_)
    for k, ar in enumerate(areas):
        out += struct.pack('<HBBHBB', arep[k], ar['slot'][0], ar['slot'][1], hdr_sectors + k // STAMPS_PER_SECTOR, k % STAMPS_PER_SECTOR, 0)
    for x, y in pool:
        out += struct.pack('<hh', x, y)
    s2n = [NO_NODE] * MAX_SCREEN
    for s, r in rep.items():
        if r in index and s < MAX_SCREEN:
            s2n[s] = index[r]
    for sid in index:
        if sid < MAX_SCREEN:
            s2n[sid] = index[sid]
    out += struct.pack(f'<{MAX_SCREEN}H', *s2n)
    s2t = [0] * MAX_SCREEN                       # a screen's own picture (a place with sceneries; the first member too)
    for sid, sec in vsector.items():
        s2t[sid] = sec
    for i, (sid, _, _) in enumerate(nodes):
        if sid in rep:
            s2t[sid] = sector[i]
    out += struct.pack(f'<{MAX_SCREEN}H', *s2t)
    out = bytes(out).ljust(hdr_sectors * SECTOR, b'\0')
    stamp_block = b''
    for k in range(0, len(stamps), STAMPS_PER_SECTOR):
        stamp_block += b''.join(stamps[k:k + STAMPS_PER_SECTOR]).ljust(SECTOR, b'\0')
    body = b''.join(thumb_sector(*nodes[i][2]) for i in order) + b''.join(thumb_sector(*th) for _, th in variants)
    return out + stamp_block + body


def clamp01(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def stamp_of(th):
    """The island view's picture of a place: its thumbnail's middle, at STAMP_W x STAMP_H, 16 colours (palette, then 4 bits a pixel)."""
    w, h, colours, idx = th
    pal = [dwmap.bgr555_to_rgb(c) for c in colours]
    tw = min(w, h * STAMP[0] / STAMP[1])
    thh = tw * STAMP[1] / STAMP[0]
    x0, y0 = (w - tw) / 2, (h - thh) / 2
    rgb = []
    for oy in range(STAMP[1]):
        for ox in range(STAMP[0]):
            r = g = b = n = 0
            for sy in range(3):
                for sx in range(3):
                    x = min(w - 1, int(x0 + (ox + (sx + 0.5) / 3) * tw / STAMP[0]))
                    y = min(h - 1, int(y0 + (oy + (sy + 0.5) / 3) * thh / STAMP[1]))
                    c = pal[idx[y * w + x]]
                    r += c[0]
                    g += c[1]
                    b += c[2]
                    n += 1
            rgb.append((r // n, g // n, b // n))
    cols, ix = _quantize(rgb, STAMP[0], STAMP[1])
    out = bytearray(struct.pack('<16H', *cols))
    for y in range(STAMP[1]):
        for x in range(0, STAMP[0], 2):
            out.append(ix[y * STAMP[0] + x] | ix[y * STAMP[0] + x + 1] << 4)
    assert len(out) == STAMP_BYTES
    return bytes(out)


# ------------------------------------------------------------------------------------------------ reading and checking
def parse(data):
    """A WMAP.DAT's header as dicts (a developer's and the tests' reader)."""
    magic, nn, nl, na, hs, nal, npt = struct.unpack_from('<4sHHHHHH', data)
    assert magic == b'WMP2', magic
    o = 16
    nodes, links, alinks, areas, pts = [], [], [], [], []
    for i in range(nn):
        sid, x, y, w, h, area, _, sec = struct.unpack_from('<HhhBBBBH', data, o)
        nodes.append(dict(screen=sid, x=x, y=y, w=w, h=h, area=area, sector=sec))
        o += 12
    for lst, n in ((links, nl), (alinks, nal)):
        for i in range(n):
            a, b, ax, ay, bx, by, first, count, sides = struct.unpack_from('<HHBBBBHBB', data, o)
            lst.append(dict(a=a & 0x7FFF, hidden=bool(a & 0x8000), b=b, anchors=(ax, ay, bx, by), first=first, count=count,
                            sa=sides & 15, sb=sides >> 4))
            o += 12
    for i in range(na):
        rep, c, r, sec, slot, _ = struct.unpack_from('<HBBHBB', data, o)
        areas.append(dict(rep=rep, col=c, row=r, sector=sec, slot=slot))
        o += 8
    for i in range(npt):
        pts.append(struct.unpack_from('<hh', data, o))
        o += 4
    s2n = struct.unpack_from(f'<{MAX_SCREEN}H', data, o)
    s2t = struct.unpack_from(f'<{MAX_SCREEN}H', data, o + 2 * MAX_SCREEN)
    return dict(nodes=nodes, links=links, alinks=alinks, areas=areas, points=pts, hdr_sectors=hs, s2n=s2n, s2t=s2t,
                size=o + 4 * MAX_SCREEN)


def link_polyline(d, link, pitch, a_vis=True, b_vis=True):
    """A link as the viewer draws it: the exit or the edge of a "?" tile, the route, the other end (canvas pixels)."""
    nd = d['nodes']
    pts = d['points'][link['first']:link['first'] + link['count']]
    out = []
    for n, side, port, vis, an in ((link['a'], link['sa'], pts[0], a_vis, link['anchors'][:2]),
                                   (link['b'], link['sb'], pts[-1], b_vis, link['anchors'][2:])):
        t = nd[n]
        centre = (t['x'], t['y'])
        anchor = (centre[0] - t['w'] / 2 + an[0] * t['w'] / 255, centre[1] - t['h'] / 2 + an[1] * t['h'] / 255) if vis else None
        out.append(R.end_segment(side, port, centre, (t['w'], t['h']) if vis else FOG, anchor))
    return [out[0][1]] + pts + [out[1][1]]


def tile_boxes(d, skip=()):
    """Every tile's box as the viewer may draw it: the bigger of its picture and a "?" tile."""
    boxes = {}
    for i, t in enumerate(d['nodes']):
        w, h = max(t['w'], FOG[0]), max(t['h'], FOG[1])
        boxes[i] = (t['x'] - w / 2, t['y'] - h / 2, t['x'] + w / 2, t['y'] + h / 2)
    return boxes


def crossings(d, routed=True):
    """The links that run over a tile other than their two ends: [(link index, tile node)]. `routed` False measures the
    old straight line between the two exits."""
    boxes = tile_boxes(d)
    bad = []
    for k, lk in enumerate(d['links']):
        if routed:
            poly = link_polyline(d, lk, None)
        else:
            nd = d['nodes']
            ends = []
            for n, an in ((lk['a'], lk['anchors'][:2]), (lk['b'], lk['anchors'][2:])):
                t = nd[n]
                ends.append((t['x'] - t['w'] / 2 + an[0] * t['w'] / 255, t['y'] - t['h'] / 2 + an[1] * t['h'] / 255))
            poly = ends
        for seg in R.segments(poly):
            for n, box in boxes.items():
                if n in (lk['a'], lk['b']):
                    continue
                if R.segment_hits_box(seg, box):
                    bad.append((k, n))
    return sorted(set(bad))


def island_crossings(d):
    """The same for the island view's links over its stamps."""
    bad = []
    boxes = {}
    for k, ar in enumerate(d['areas']):
        cx, cy = ISL_ORG[0] + ar['col'] * ISL_PITCH[0], ISL_ORG[1] + ar['row'] * ISL_PITCH[1]
        boxes[k] = (cx - STAMP[0] / 2, cy - STAMP[1] / 2, cx + STAMP[0] / 2, cy + STAMP[1] / 2)
    for k, lk in enumerate(d['alinks']):
        pts = d['points'][lk['first']:lk['first'] + lk['count']]
        poly = []
        for n, side, port in ((lk['a'], lk['sa'], pts[0]), (lk['b'], lk['sb'], pts[-1])):
            ar = d['areas'][n]
            centre = (ISL_ORG[0] + ar['col'] * ISL_PITCH[0], ISL_ORG[1] + ar['row'] * ISL_PITCH[1])
            poly.append(R.end_segment(side, port, centre, STAMP)[1])
        poly = [poly[0]] + pts + [poly[1]]
        for seg in R.segments(poly):
            for n, box in boxes.items():
                if n not in (lk['a'], lk['b']) and R.segment_hits_box(seg, box):
                    bad.append((k, n))
    return sorted(set(bad))


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('pack', 'check', 'links', 'layout', 'sheet'))
    ap.add_argument('out', nargs='?')
    ap.add_argument('--maps')
    a = ap.parse_args(argv)
    if a.cmd == 'pack':
        data = pack(maps_dir=a.maps, log=print)
        open(a.out, 'wb').write(data)
        print(f'{a.out}: {len(data)} bytes, {len(data) // SECTOR} sectors')
    elif a.cmd == 'check':
        d = parse(open(a.out, 'rb').read())
        print(f'links over a tile that is not an end of theirs: {len(crossings(d))} (the old straight lines: {len(crossings(d, False))}); '
              f'island links: {len(island_crossings(d))}; header {d["hdr_sectors"]} sectors, {len(d["points"])} points')
        sys.exit(1 if crossings(d) or island_crossings(d) else 0)
    else:
        import world_map_dev
        world_map_dev.run(a.cmd, a.out, a.maps)


if __name__ == '__main__':
    main(sys.argv[1:])
