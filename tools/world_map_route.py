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

SIDE_LEFT, SIDE_RIGHT, SIDE_TOP, SIDE_BOTTOM = 0, 1, 2, 3
BEND = 10   # a bend costs this many pixels of detour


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


def route(pitch, org, cell_a, cell_b, anchor_a, anchor_b, fog, bounds=None):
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
                    out.append((('l', i + di, j + dj), px if di else py, xy(i, j), xy(i + di, j + dj)))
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
