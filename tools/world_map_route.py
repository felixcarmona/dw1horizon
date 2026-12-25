"""World Map links, routed (docs/mods/world-map.md): every link is a polyline of horizontal and vertical segments that
runs only in the gaps between the tiles (the grid's gutters), never over another tile. The routing is baked into
WMAP.DAT by tools/world_map.py so the viewer only draws it.

A tile sits at a cell of a grid (its centre is `org + cell * pitch`) and is smaller than the pitch, so the lines half way
between two cells' centres, the gutters, never touch a tile. A link leaves its tile through one of its four sides, at the
exit's own position along the side, runs straight out to the gutter (the first point, the "port"), goes along gutters
(few bends) and comes in to the other tile the same way. Ports and bends are stored (canvas pixels); the part inside the
gap between a port and its tile is not (the viewer draws it: to the exit on a visited tile, to the edge of a "?" tile).
"""
import heapq
import random

SIDE_LEFT, SIDE_RIGHT, SIDE_TOP, SIDE_BOTTOM = 0, 1, 2, 3
BEND = 24   # a bend costs this many pixels of detour
PEN = 14    # a gutter already used by another link costs this many pixels more


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _ports(centre, pitch, anchor, fog, cell):
    """The four ways out of a tile: [(side, port (x, y), lattice segment end A, lattice segment end B, anchor used)].
    The exit's coordinate along the side is kept inside the "?" tile's span, so the same line meets either picture."""
    cx, cy = centre
    px, py = pitch
    fw, fh = fog
    c, r = cell
    ax = clamp(anchor[0], cx - fw / 2 + 2, cx + fw / 2 - 2)
    ay = clamp(anchor[1], cy - fh / 2 + 2, cy + fh / 2 - 2)
    return [
        (SIDE_LEFT, (cx - px / 2, ay), (c, r), (c, r + 1), (anchor[0], ay)),
        (SIDE_RIGHT, (cx + px / 2, ay), (c + 1, r), (c + 1, r + 1), (anchor[0], ay)),
        (SIDE_TOP, (ax, cy - py / 2), (c, r), (c + 1, r), (ax, anchor[1])),
        (SIDE_BOTTOM, (ax, cy + py / 2), (c, r + 1), (c + 1, r + 1), (ax, anchor[1])),
    ]


def route(pitch, org, cell_a, cell_b, anchor_a, anchor_b, fog, bounds=None, usage=None, pen=0, trace=None):
    """The cheapest gutter route between two tiles: (side a, side b, points [(x, y)...] from a's port to b's port,
    anchor a, anchor b), the anchors moved along their side so they line up with the ports."""
    px, py = pitch
    ox, oy = org
    cells = (cell_a, cell_b)
    centres = [(ox + c * px, oy + r * py) for c, r in cells]
    pa = _ports(centres[0], pitch, anchor_a, fog, cell_a)
    pb = _ports(centres[1], pitch, anchor_b, fog, cell_b)

    def xy(i, j):                       # lattice node (i, j): the crossing of gutters i and j
        return (ox + (i - 0.5) * px, oy + (j - 0.5) * py)

    # Dijkstra over (node, direction): nodes are lattice (i, j) or ports ('a', k), ('b', k)
    ports = {('a', k): p for k, p in enumerate(pa)}
    ports.update({('b', k): p for k, p in enumerate(pb)})
    adj = {}

    def link(u, v, w, pu, pv):
        adj.setdefault(u, []).append((v, w, pu, pv))
        adj.setdefault(v, []).append((u, w, pv, pu))

    def dist(p, q):
        return abs(p[0] - q[0]) + abs(p[1] - q[1])
    for key, (side, port, e0, e1, _) in ports.items():
        link(key, ('l',) + e0, dist(port, xy(*e0)), port, xy(*e0))
        link(key, ('l',) + e1, dist(port, xy(*e1)), port, xy(*e1))
    for ka in [k for k in ports if k[0] == 'a']:
        for kb in [k for k in ports if k[0] == 'b']:
            a, b = ports[ka], ports[kb]
            if {a[2], a[3]} == {b[2], b[3]} and ((a[1][0] == b[1][0] and a[0] < 2 and b[0] < 2) or (a[1][1] == b[1][1] and a[0] >= 2 and b[0] >= 2)):
                link(ka, kb, dist(a[1], b[1]), a[1], b[1])

    def neighbours(node):
        out = list(adj.get(node, ()))
        if node[0] == 'l':
            i, j = node[1], node[2]
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if bounds is None or (bounds[0] <= i + di <= bounds[2] and bounds[1] <= j + dj <= bounds[3]):
                    used = usage.get(frozenset((node, ('l', i + di, j + dj))), 0) * pen if usage else 0
                    out.append((('l', i + di, j + dj), (px if di else py) + used, xy(i, j), xy(i + di, j + dj)))
        return out

    def pos(node):
        return ports[node][1] if node in ports else xy(node[1], node[2])

    heap = []
    best = {}
    for key in [k for k in ports if k[0] == 'a']:
        p = ports[key]
        cost = dist(p[1], p[4])
        heapq.heappush(heap, (cost, key, None, [key]))
    goal = None
    while heap:
        cost, node, d, path = heapq.heappop(heap)
        if best.get((node, d), 1e18) <= cost:
            continue
        best[(node, d)] = cost
        if node[0] == 'b':
            goal = (cost + dist(ports[node][1], ports[node][4]), path)
            # (the goal's own exit length is small and was not in the queue's order: finish all equal-cost entries)
            break
        for nb, w, p0, p1 in neighbours(node):
            nd = (p1[0] - p0[0], p1[1] - p0[1])
            nd = (nd[0] > 0) - (nd[0] < 0), (nd[1] > 0) - (nd[1] < 0)
            c = cost + w + (BEND if d is not None and d != nd else 0)
            if nb[0] == 'b':
                c += dist(ports[nb][1], ports[nb][4])
            heapq.heappush(heap, (c, nb, nd, path + [nb]))
    if goal is None:
        raise SystemExit(f'world map: no route between cells {cell_a} and {cell_b}')
    path = goal[1]
    if trace is not None:
        trace.extend(path)
    pts = [pos(n) for n in path]
    # a port straight above the next lattice node adds nothing: drop collinear interior points
    out = [pts[0]]
    for k in range(1, len(pts) - 1):
        a, b, c = out[-1], pts[k], pts[k + 1]
        if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
            continue
        out.append(b)
    out.append(pts[-1])
    sa, sb = ports[path[0]], ports[path[-1]]
    return sa[0], sb[0], [(int(round(x)), int(round(y))) for x, y in out], sa[4], sb[4]


# ----------------------------------------------------------------------------------------------- the check
def end_segment(side, port, centre, tile, anchor=None):
    """The part of a link between its port and its tile, as the viewer draws it: to the exit on a visited tile
    (`anchor`, canvas pixels) or to the edge of a "?" tile."""
    cx, cy = centre
    w, h = tile
    if anchor is not None:
        x, y = anchor
        return (port, (x, port[1]) if side < 2 else (port[0], y))
    return (port, ((cx - w / 2 if side == SIDE_LEFT else cx + w / 2), port[1]) if side < 2
            else (port[0], (cy - h / 2 if side == SIDE_TOP else cy + h / 2)))


def segments(points):
    return list(zip(points, points[1:]))


def segment_hits_box(seg, box, margin=0):
    """True when an axis-aligned segment (a, b) crosses the open box (l, t, r, b)."""
    (x0, y0), (x1, y1) = seg
    l, t, r, b = box
    l -= margin
    t -= margin
    r += margin
    b += margin
    if x0 == x1:
        return l < x0 < r and min(y0, y1) < b and max(y0, y1) > t
    if y0 == y1:
        return t < y0 < b and min(x0, x1) < r and max(x0, x1) > l
    # a slanted one (only the old straight lines): sample it
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        y = y0 + (y1 - y0) * k / n
        if l < x < r and t < y < b:
            return True
    return False


# ----------------------------------------------------------------------------------------------- the layout
SIDE_VERT = (SIDE_LEFT, SIDE_RIGHT)     # sides whose stub runs along x
TRACK = 4       # pixels between the middles of two parallel runs (3 clear)
END_GAP = 5     # pixels between two ends on one side of a tile
MARGIN = 3      # pixels between a run or an end and the tile's corner / edge


def _spread(items, lo, hi, fixed, gap, relax=True, floor=3):
    """Integer positions for items [(desired, key)] in the given order, each at least `gap` from the previous one and from
    every fixed position, inside lo..hi, as near as possible to what they ask. Returns {key: position}."""
    lo, hi = int(lo), int(hi)
    pos = [p for p in range(lo, hi + 1) if all(abs(p - f) >= gap for f in fixed)]
    n = len(items)
    if n == 0:
        return {}
    best = [{p: (abs(p - items[0][0]), None) for p in pos}]
    for i in range(1, n):
        cur = {}
        for p in pos:
            cand = [(c + abs(p - items[i][0]), q) for q, (c, _) in best[-1].items() if p - q >= gap]
            if cand:
                cur[p] = min(cand)
        best.append(cur)
        if not cur:
            break
    if len(best) < n or not best[-1]:
        if gap > floor:
            return _spread(items, lo, hi, fixed, gap - 1, relax, floor)
        if not relax:
            return None
        return {k: int(round(min(max(d, lo), hi))) for d, k in items}
    p = min(best[-1], key=lambda q: best[-1][q][0])
    out = {}
    for i in range(n - 1, -1, -1):
        out[items[i][1]] = p
        p = best[i][p][1]
    return out


def layout(pitch, org, cells, boxes, spans, links, bounds=None, merge=True, pen=PEN, margin=MARGIN, rounds=60):
    """`_layout`, tried again with the gutters whose runs had to be squeezed made dearer, keeping the best try."""
    history = {}
    best = None
    for _ in range(rounds):
        res, stats, bad = _layout(pitch, org, cells, boxes, spans, links, bounds, merge, pen, margin, history, _)
        if best is None or stats['squeezed'] < best[1]['squeezed']:
            best = (res, stats)
        if not stats['squeezed']:
            break
        for k in bad:
            for u, v in zip(res[k]['trace'], res[k]['trace'][1:]):
                if u[0] == 'l' and v[0] == 'l':
                    history[frozenset((u, v))] = history.get(frozenset((u, v)), 0) + 1
    return best


def _layout(pitch, org, cells, boxes, spans, links, bounds, merge, pen, margin, history, seed):
    """Every link as axis-parallel runs in the gutters, kept apart (docs/mods/world-map.md "Links").
      cells[i] the cell of tile i; boxes[i] (w, h) the biggest picture it may show, spans[i] (w, h) the smallest;
      links [(a, b, anchor a, anchor b)], the anchors canvas points near where the exits are.
    Returns ([{sa, sb, ta, tb, pts}], stats): per link the sides it leaves by, where along those sides (canvas), and the
    corners between the two ends (the first and the last are where the stubs meet the runs); stats counts what had to give."""
    px, py = pitch
    ox, oy = org
    n = len(links)
    cen = [(ox + c * px, oy + r * py) for c, r in cells]
    res = [None] * n
    stats = dict(straight=0, squeezed=0, crowded=0)
    maxw = max(b[0] for b in boxes)
    maxh = max(b[1] for b in boxes)
    limx = int((px - maxw) / 2 - margin)       # how far a run may stand from the middle of its gutter
    limy = int((py - maxh) / 2 - margin)

    def span_range(i, side):                    # where along a side an end may be: inside the smallest picture
        cx, cy = cen[i]
        w, h = spans[i]
        if side in SIDE_VERT:
            return cy - h // 2 + MARGIN, cy + (h - 1) // 2 - MARGIN
        return cx - w // 2 + MARGIN, cx + (w - 1) // 2 - MARGIN

    # tiles that face each other: one straight line between them
    for k, (a, b, aa, ab) in enumerate(links):
        dc, dr = cells[b][0] - cells[a][0], cells[b][1] - cells[a][1]
        if abs(dc) + abs(dr) != 1:
            continue
        sa, sb = ((SIDE_RIGHT, SIDE_LEFT) if dc > 0 else (SIDE_LEFT, SIDE_RIGHT)) if dc else ((SIDE_BOTTOM, SIDE_TOP) if dr > 0 else (SIDE_TOP, SIDE_BOTTOM))
        la, ha = span_range(a, sa)
        lb, hb = span_range(b, sb)
        lo, hi = max(la, lb), min(ha, hb)
        ax = 1 if dc else 0
        want = (aa[ax] + ab[ax]) / 2
        t = int(round(min(max(want, lo), hi)))
        res[k] = dict(sa=sa, sb=sb, ta=t, tb=t, pts=[], straight=True)
        stats['straight'] += 1
    # the others: cheapest gutter routes, later ones avoiding the gutters already used
    usage = dict(history)
    todo = sorted((k for k in range(n) if res[k] is None),
                  key=lambda k: abs(cells[links[k][0]][0] - cells[links[k][1]][0]) + abs(cells[links[k][0]][1] - cells[links[k][1]][1]))
    for k in todo:
        a, b, aa, ab = links[k]
        trace = []
        sa, sb, pts, _, _ = route(pitch, org, cells[a], cells[b], aa, ab, (maxw, maxh), bounds=bounds, usage=usage, pen=pen, trace=trace)
        for u, v in zip(trace, trace[1:]):
            if u[0] == 'l' and v[0] == 'l':
                usage[frozenset((u, v))] = usage.get(frozenset((u, v)), 0) + 1
        res[k] = dict(sa=sa, sb=sb, raw=pts, straight=False, trace=trace)
    # where the ends sit along their sides
    ends = {}           # the ends that meet one gutter in one row (or column): the two facing sides of neighbours share it
    for k, r in enumerate(res):
        a, b, aa, ab = links[k]
        for e, (tile, side, anc) in enumerate(((a, r['sa'], aa), (b, r['sb'], ab))):
            c, rr = cells[tile]
            key = {SIDE_RIGHT: ('V', c + 1, rr), SIDE_LEFT: ('V', c, rr), SIDE_BOTTOM: ('H', rr + 1, c), SIDE_TOP: ('H', rr, c)}[side]
            ax = 1 if side in SIDE_VERT else 0
            ends.setdefault(key, []).append((k, e, anc[ax], tile, side))
    def place(lst, lo, hi, relax, floor):
        fixed = [res[k]['ta' if e == 0 else 'tb'] for k, e, *_ in lst if res[k]['straight']]
        free = []
        for k, e, want, tile, side in lst:
            r = res[k]
            if r['straight']:
                continue
            raw = r['raw']
            # a link whose first run goes towards smaller coordinates sorts before one that goes towards larger ones
            p0, p1 = (raw[0], raw[1]) if e == 0 else (raw[-1], raw[-2])
            ax = 1 if side in SIDE_VERT else 0
            d = p1[ax] - p0[ax]
            free.append((0 if d < 0 else 2 if d > 0 else 1, want, (k, e)))
        free.sort(key=lambda t: (t[0], t[1]))
        got = _spread([(w, kk) for _, w, kk in free], lo, hi, fixed, END_GAP, relax, floor)
        if got is None:
            return False
        for (k, e), t in got.items():
            res[k]['ta' if e == 0 else 'tb'] = t
        if len(free) + len(fixed) > (hi - lo) // END_GAP + 1:
            stats['crowded'] += 1
        return True

    for key, lst in ends.items():
        rng = [span_range(tile, side) for _, _, _, tile, side in lst]
        lo, hi = max(r[0] for r in rng), min(r[1] for r in rng)
        tiles = {(t, sd) for _, _, _, t, sd in lst}
        if len(tiles) > 1 and lo <= hi and place(lst, lo, hi, False, END_GAP - 1):
            continue
        for t, sd in sorted(tiles):             # (too many for the two sides together: each side on its own)
            own = [x for x in lst if (x[3], x[4]) == (t, sd)]
            lo, hi = span_range(t, sd)
            place(own, lo, hi, True, 3)
    # the runs of the routed links, and a track in their gutter for each
    runs = []           # dicts: link, index, axis, line, lo, hi
    for k, r in enumerate(res):
        if r['straight']:
            continue
        raw = list(r['raw'])
        axa = 1 if r['sa'] in SIDE_VERT else 0
        axb = 1 if r['sb'] in SIDE_VERT else 0
        raw[0] = (raw[0][0], r['ta']) if axa else (r['ta'], raw[0][1])
        raw[-1] = (raw[-1][0], r['tb']) if axb else (r['tb'], raw[-1][1])
        r['runs'] = []
        for p, q in zip(raw, raw[1:]):
            if p == q:
                continue
            if p[0] == q[0]:
                run = dict(axis='V', line=int(round((p[0] - ox) / px + 0.5)), lo=min(p[1], q[1]), hi=max(p[1], q[1]), mid=p[0])
            else:
                assert p[1] == q[1], (p, q)
                run = dict(axis='H', line=int(round((p[1] - oy) / py + 0.5)), lo=min(p[0], q[0]), hi=max(p[0], q[0]), mid=p[1])
            run['link'] = k
            r['runs'].append(run)
            runs.append(run)
    for k, r in enumerate(res):
        if r['straight'] or not r['runs']:
            continue
        rs = r['runs']
        for idx, side, t in ((0, r['sa'], r['ta']), (len(rs) - 1, r['sb'], r['tb'])):
            ax = 'V' if side in SIDE_VERT else 'H'
            if rs[idx]['axis'] != ax:       # (a stub meets a run across it)
                continue
            rs[idx].setdefault('stubs', []).append((t, side in (SIDE_RIGHT, SIDE_BOTTOM)))
    tiles_of = [{a, b} for a, b, *_ in links]
    bad = set()
    rnd = random.Random(seed)
    by_line = {}

    def clash(run, off, other):
        if not (run['lo'] <= other['hi'] + 2 and other['lo'] <= run['hi'] + 2):
            return False
        if abs(off - other['off']) < TRACK and not (merge and off == other['off'] and tiles_of[run['link']] & tiles_of[other['link']]):
            return True
        for t1, f1 in run.get('stubs', ()):     # two stubs from facing tiles that overlap would be one line: keep their tracks in order
            for t2, f2 in other.get('stubs', ()):
                if f1 != f2 and abs(t1 - t2) < TRACK:
                    lo_off, hi_off = (off, other['off']) if f1 else (other['off'], off)
                    if hi_off - lo_off < TRACK:
                        return True
        return False

    for run in sorted(runs, key=lambda u: (-(u['hi'] - u['lo']), u['link'])):
        lim = limx if run['axis'] == 'V' else limy
        bias = rnd.randint(-lim, lim) if seed else 0
        cands = sorted(range(-lim, lim + 1), key=lambda o: (abs(o - bias), o))
        taken = by_line.setdefault((run['axis'], run['line']), [])
        if merge:       # a road already used by a link of the same tile: run with it
            first = []
            for t in taken:
                if t['off'] not in first and run['lo'] <= t['hi'] + 2 and t['lo'] <= run['hi'] + 2 and tiles_of[run['link']] & tiles_of[t['link']]:
                    first.append(t['off'])
            cands = first + [o for o in cands if o not in first]
        for off in cands:
            if not any(clash(run, off, t) for t in taken):
                break
        else:
            off = max(cands, key=lambda o: min([abs(o - t['off']) for t in taken if run['lo'] <= t['hi'] + 2 and t['lo'] <= run['hi'] + 2] or [99]))
            stats['squeezed'] += 1
            bad.add(run['link'])
        run['off'] = off
        taken.append(run)
    # the corners
    for k, r in enumerate(res):
        if r['straight']:
            continue
        rs = r['runs']
        coord = [run['mid'] + run['off'] for run in rs]
        pts = []
        first = rs[0]
        pts.append((coord[0], r['ta']) if first['axis'] == 'V' else (r['ta'], coord[0]))
        for i in range(len(rs) - 1):
            u, v = rs[i], rs[i + 1]
            pts.append((coord[i], coord[i + 1]) if u['axis'] == 'V' else (coord[i + 1], coord[i]))
        last = rs[-1]
        pts.append((coord[-1], r['tb']) if last['axis'] == 'V' else (r['tb'], coord[-1]))
        out = []
        for p in pts:
            p = (int(round(p[0])), int(round(p[1])))
            if out and out[-1] == p:
                continue
            if len(out) >= 2 and ((out[-2][0] == out[-1][0] == p[0]) or (out[-2][1] == out[-1][1] == p[1])):
                out[-1] = p
                continue
            out.append(p)
        r['pts'] = out
    return res, stats, bad


def border(centre, size, side, along):
    """Where a link meets a tile of `size` drawn at `centre`: the border pixel on `side`, at `along` (canvas). The tile covers
    left..left+w-1, as the viewer draws it (left = centre - w / 2, rounding down). As an offset from the centre."""
    w, h = size
    if side == SIDE_LEFT:
        return (-(w // 2), along - centre[1])
    if side == SIDE_RIGHT:
        return (w - 1 - w // 2, along - centre[1])
    if side == SIDE_TOP:
        return (along - centre[0], -(h // 2))
    return (along - centre[0], h - 1 - h // 2)
