"""World Map developer tools (not part of the build): the table's links from the world audit, the layout of the screens on
the grid, and a picture of the result. See world_map.py."""
import collections
import json
import math
import os
import random
import subprocess
import sys

import world_map as W

# One place that is several screens: the first is the one whose background is the thumbnail.
GROUPS = [
    [204] + list(range(168, 180)),   # File City, the upper part (TWNA): 13 layouts, the story picks one (getFileCityTopMap)
    list(range(180, 204)),           # File City, the lower part (TWNB): 24 layouts the scripts pick
    [310, 311],      # The Vault, melted
    [312, 313],      # the Infinity Engine, dark
    [129, 366],      # Great Canyon and its variant
    [36, 367],
    [42, 368],
]


# Exits of the lower File City (TWNB) that the audit does not list as map edges (docs/reference/world.md, screens 180-203
# row "0->109.2, 1->112.1, 2->9.0"): [screen, its warp slot, the screen it leads to, the entry there]
EXTRA_LINKS = [[180, 0, 109, 2], [180, 1, 112, 1], [180, 2, 9, 0]]


def audit_edges(out='build/world-audit'):
    subprocess.run([sys.executable, os.path.join(W.ROOT, 'tools', 'world_audit.py'), '--out', out], cwd=W.ROOT, check=False,
                   stdout=subprocess.DEVNULL)
    with open(os.path.join(W.ROOT, out, 'HORIZON.json')) as f:
        return json.load(f)


def make_links():
    edges = audit_edges()
    rep = {s: g[0] for g in GROUPS for s in g}
    seen, links = set(), []
    for e in edges:
        a, b = e['source'], e['target']
        if not (isinstance(a, int) and isinstance(b, int)) or rep.get(a, a) == rep.get(b, b):
            continue
        new = a >= 255 or b >= 255
        city = {rep.get(a, a), rep.get(b, b)} == {204, 180}   # the upper File City's script picks a lower layout: one link
        if e['kind'] != 'map' and not (e['kind'] == 'step' and (new or city)):
            continue
        key = (rep.get(a, a), e['slot'], rep.get(b, b), e['entry']) if a < b else (rep.get(b, b), e['entry'], rep.get(a, a), e['slot'])
        if key in seen:
            continue
        seen.add(key)
        links.append([a, e['slot'], b, e['entry']])
    links += [x for x in EXTRA_LINKS if x not in links]
    return sorted(links), GROUPS


def run(cmd, out, maps):
    table = W.load_table() if os.path.exists(W.TABLE) else {'pitch': [78, 70], 'groups': [], 'links': [], 'cells': {}}
    if cmd == 'links':
        links, groups = make_links()
        table['groups'] = groups
        table['links'] = links
        save(table)
        print(f'{len(links)} links')
    elif cmd == 'layout':
        layout(table, maps)
        save(table)
    elif cmd == 'sheet':
        sheet(table, out, maps)


def save(table):
    with open(W.TABLE, 'w') as f:
        f.write('{\n')
        f.write(f'"about": {json.dumps(table.get("about", ""))},\n')
        f.write(f'"pitch": {json.dumps(table["pitch"])},\n')
        f.write(f'"groups": {json.dumps(table["groups"])},\n')
        f.write(f'"hiddenScreens": {json.dumps(table.get("hiddenScreens", []))},\n')
        f.write('"links": [\n' + ',\n'.join(json.dumps(l) for l in table['links']) + '\n],\n')
        f.write('"cells": {\n' + ',\n'.join(f'{json.dumps(str(k))}: {json.dumps(v)}' for k, v in sorted(table['cells'].items(), key=lambda kv: int(kv[0]))) + '\n}')
        for k in table:
            if k not in ('about', 'pitch', 'groups', 'hiddenScreens', 'links', 'cells'):
                f.write(f',\n{json.dumps(k)}: {json.dumps(table[k])}')
        f.write('\n}\n')


# ------------------------------------------------------------------------------------------------ layout
def graph(table, maps):
    """nodes (place reps with a map), links [(a, b, dir a->b preferred)] with the directions the exits point to."""
    root = W.ROOT
    files = W.screen_files(root, W.new_screen_dirs(root))
    rep = W.groups_of(table)
    mp = {}

    def mp_of(sid):
        if sid not in mp:
            name = files.get(sid)
            paths = W.find_map(root, name, maps) if name else None
            mp[sid] = W.open_map(paths)[0] if paths else None
        return mp[sid]
    nodes = set()
    for a, sa, b, sb in table['links']:
        for s in (a, b):
            if mp_of(s):
                nodes.add(rep.get(s, s))
    links, seen = [], set()
    for a, sa, b, sb in table['links']:
        ra, rb = rep.get(a, a), rep.get(b, b)
        if ra not in nodes or rb not in nodes or ra == rb or (min(ra, rb), max(ra, rb)) in seen:
            continue
        seen.add((min(ra, rb), max(ra, rb)))
        va = vb = None
        an = W.exit_anchor(mp_of(a), sa)
        if an:
            va = (an[0] - 0.5, an[1] - 0.5)
        bn = W.exit_anchor(mp_of(b), sb)
        if bn:
            vb = (bn[0] - 0.5, bn[1] - 0.5)
        links.append((ra, rb, va, vb))
    return sorted(nodes), links


def pref(va, vb):
    """The preferred direction of b from a (unit vector or None) and how sure the exits are of it (0..1)."""
    acc = [0.0, 0.0]
    for v, sgn in ((va, 1), (vb, -1)):
        if v:
            n = math.hypot(*v)
            if n > 0.12:
                acc[0] += sgn * v[0] / n * min(1, n / 0.35)
                acc[1] += sgn * v[1] / n * min(1, n / 0.35)
    n = math.hypot(*acc)
    return ((acc[0] / n, acc[1] / n), min(1.0, n)) if n > 0.05 else (None, 0)


def seg_cross(p1, p2, p3, p4):
    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = o(p3, p4, p1), o(p3, p4, p2), o(p1, p2, p3), o(p1, p2, p4)
    return d1 * d2 < -1e-9 and d3 * d4 < -1e-9


def layout(table, maps, iters=250000, seed=7):
    nodes, links = graph(table, maps)
    rnd = random.Random(seed)
    adj = collections.defaultdict(list)
    P = {}
    for i, (a, b, va, vb) in enumerate(links):
        d, conf = pref(va, vb)
        adj[a].append((b, i, d, conf, 1))
        adj[b].append((a, i, d, conf, -1))
    root = 180 if 180 in nodes else nodes[0]
    # start: breadth first, each neighbour in the direction its exit points to
    used = {}
    P[root] = (0, 0)
    used[(0, 0)] = root
    q = collections.deque([root])
    comps = [root]
    rest = set(nodes) - {root}
    while True:
        while q:
            a = q.popleft()
            for b, i, d, conf, sgn in adj[a]:
                if b in P:
                    continue
                dd = (d[0] * sgn, d[1] * sgn) if d else (0, 0)
                best = None
                for r in (1, 2, 3, 4, 5):
                    for gx in range(-r, r + 1):
                        for gy in range(-r, r + 1):
                            c = (P[a][0] + gx, P[a][1] + gy)
                            if c in used or max(abs(gx), abs(gy)) != r:
                                continue
                            n = math.hypot(gx, gy)
                            cost = 0.9 * (n - 1) ** 2
                            if d:
                                cost += 2.0 * conf * (1 - (gx * dd[0] + gy * dd[1]) / n)
                            if best is None or cost < best[0]:
                                best = (cost, c)
                    if best and r >= 2:
                        break
                P[b] = best[1]
                used[best[1]] = b
                rest.discard(b)
                q.append(b)
        if not rest:
            break
        s = min(rest)                       # another piece of the world: to the right of what is placed
        x0 = max(c[0] for c in used) + 2
        P[s] = (x0, 0)
        used[(x0, 0)] = s
        rest.discard(s)
        q.append(s)

    def link_cost(i, a, b, d, conf):
        dx, dy = P[b][0] - P[a][0], P[b][1] - P[a][1]
        n = math.hypot(dx, dy)
        c = 1.0 * max(0.0, n - 1.2) ** 2
        if d and n:
            c += 2.5 * conf * (1 - (dx * d[0] + dy * d[1]) / n)
        return c

    def node_cost(a):
        c = 0.0
        for b, i, d, conf, sgn in adj[a]:
            aa, bb = (a, b) if sgn == 1 else (b, a)
            c += link_cost(i, aa, bb, d, conf)
            # a link passing through other places' cells, or crossing another link
            p1, p2 = P[a], P[b]
            steps = max(abs(p2[0] - p1[0]), abs(p2[1] - p1[1]))
            for k in range(1, steps):
                cc = (round(p1[0] + (p2[0] - p1[0]) * k / steps), round(p1[1] + (p2[1] - p1[1]) * k / steps))
                if cc in used and used[cc] not in (a, b):
                    c += 3.0
            for j, (x, y, _, _) in enumerate(links):
                if j != i and x != a and y != a and x != b and y != b and seg_cross(p1, p2, P[x], P[y]):
                    c += 1.5
        return c

    best_total = None
    temp0 = 1.5
    for it in range(iters):
        temp = temp0 * (1 - it / iters) + 0.02
        a = rnd.choice(nodes)
        if a == root:
            continue
        old = P[a]
        nb = adj[a]
        if nb and rnd.random() < 0.8:
            ref = P[rnd.choice(nb)[0]]
            cand = (ref[0] + rnd.randint(-2, 2), ref[1] + rnd.randint(-2, 2))
        else:
            cand = (old[0] + rnd.randint(-2, 2), old[1] + rnd.randint(-2, 2))
        if cand == old:
            continue
        other = used.get(cand)
        before = node_cost(a) + (node_cost(other) if other is not None else 0)
        # move or swap
        del used[old]
        if other is not None:
            del used[cand]
            P[other] = old
            used[old] = other
        P[a] = cand
        used[cand] = a
        after = node_cost(a) + (node_cost(other) if other is not None else 0)
        delta = after - before
        if delta > 0 and rnd.random() >= math.exp(-delta / temp):
            del used[cand]
            P[a] = old
            used[old] = a
            if other is not None:
                P[other] = cand
                used[cand] = other
            else:
                pass
            if other is not None:
                used[old] = a
                used[cand] = other
    mx = min(c[0] for c in P.values())
    my = min(c[1] for c in P.values())
    table['cells'] = {str(s): [c[0] - mx, c[1] - my] for s, c in sorted(P.items())}
    tot = sum(link_cost(i, a, b, *pref(va, vb)) for i, (a, b, va, vb) in enumerate(links))
    print(f'{len(nodes)} places, {len(links)} links, cost {tot:.1f}')


def sheet(table, out, maps):
    from PIL import Image, ImageDraw
    data = W.pack(maps_dir=maps, table=table)
    nn, nl, _, hs = __import__('struct').unpack_from('<HHHH', data, 4)
    import struct
    nodes = [struct.unpack_from('<HhhBBBBH', data, 16 + 12 * i) for i in range(nn)]
    lk = [struct.unpack_from('<HHBBBB', data, 16 + 12 * nn + 8 * i) for i in range(nl)]
    xs = [n[1] for n in nodes]
    ys = [n[2] for n in nodes]
    ox, oy = -min(xs) + 40, -min(ys) + 40
    img = Image.new('RGB', (max(xs) - min(xs) + 80, max(ys) - min(ys) + 80), (16, 22, 56))
    d = ImageDraw.Draw(img)
    pos = {}
    for i, (sid, x, y, w, h, area, _, sec) in enumerate(nodes):
        pos[i] = (x + ox, y + oy, w, h)
    for a, b, ax, ay, bx, by in lk:
        hid = a >> 15
        a &= 0x7FFF
        pa, pb = pos[a], pos[b]
        d.line((pa[0] - pa[2] / 2 + pa[2] * ax / 255, pa[1] - pa[3] / 2 + pa[3] * ay / 255,
                pb[0] - pb[2] / 2 + pb[2] * bx / 255, pb[1] - pb[3] / 2 + pb[3] * by / 255), fill=(255, 120, 120) if hid else (255, 236, 120))
    for i, (sid, x, y, w, h, area, _, sec) in enumerate(nodes):
        s = data[sec * 2048:(sec + 1) * 2048]
        pal = [((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in struct.unpack_from('<16H', s)]
        t = Image.new('RGB', (w, h))
        px = t.load()
        for yy in range(h):
            for xx in range(w):
                b = s[32 + (yy * w + xx) // 2]
                px[xx, yy] = pal[(b >> 4) if xx & 1 else (b & 15)]
        img.paste(t, (int(x + ox - w / 2), int(y + oy - h / 2)))
        d.text((x + ox - w / 2 + 2, y + oy - h / 2 + 2), str(sid), fill=(255, 255, 255))
    img.save(out)
    print(out, img.size)
