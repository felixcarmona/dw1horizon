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

TABLE = os.path.join(ROOT, 'content', 'tables', 'world-map.json')
SECTOR = 2048
MAX_SCREEN = 512
SCALE = 1 / 12
THUMB_W, THUMB_H = 64, 62          # the biggest thumbnail: its 4 bits a pixel and its palette fill one sector
NO_NODE = 0xFFFF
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
    n_hdr = 16 + 12 * len(nodes) + 8 * len(links) + 4 * MAX_SCREEN
    hdr_sectors = (n_hdr + SECTOR - 1) // SECTOR
    if hdr_sectors > 4:
        raise SystemExit(f'world map: the header takes {hdr_sectors} sectors, the viewer reads at most 4 (mod_world_map.c)')
    # thumbnails in reading order (a view's thumbnails are near each other in the file)
    order = sorted(range(len(nodes)), key=lambda i: (nodes[i][1][1] // 4, nodes[i][1][0], nodes[i][1][1]))
    sector = {i: hdr_sectors + k for k, i in enumerate(order)}
    vsector = {sid: hdr_sectors + len(order) + k for k, (sid, _) in enumerate(variants)}
    out = bytearray(b'WMP1' + struct.pack('<HHHH', len(nodes), len(links), 0, hdr_sectors))
    out += bytes(4)
    for i, (sid, cell, th) in enumerate(nodes):
        out += struct.pack('<HhhBBBBH', sid, cell[0] * px, cell[1] * py, th[0], th[1], 0, 0, sector[i])
    for a, b, ea, eb, hid in links:
        out += struct.pack('<HHBBBB', a | (0x8000 if hid else 0), b, *(int(round(v * 255)) for v in (ea[0], ea[1], eb[0], eb[1])))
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
    body = b''.join(thumb_sector(*nodes[i][2]) for i in order) + b''.join(thumb_sector(*th) for _, th in variants)
    return out + body


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('pack', 'links', 'layout', 'sheet'))
    ap.add_argument('out', nargs='?')
    ap.add_argument('--maps')
    a = ap.parse_args(argv)
    if a.cmd == 'pack':
        data = pack(maps_dir=a.maps, log=print)
        open(a.out, 'wb').write(data)
        print(f'{a.out}: {len(data)} bytes, {len(data) // SECTOR} sectors')
    else:
        import world_map_dev
        world_map_dev.run(a.cmd, a.out, a.maps)


if __name__ == '__main__':
    main(sys.argv[1:])
