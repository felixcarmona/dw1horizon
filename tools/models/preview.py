#!/usr/bin/env python3
"""Still pictures of species models at their in-game size, for size and proportion work.

  preview.py grid   OUT.png --build BUILD SPECIES ...     front and side rows, every species on one ground line at one
                                                          scale, the Tamer first; each height written as a multiple
                                                          of the Tamer's (1.00x) and in game units
  preview.py bones  OUT.png --build BUILD SPECIES         each bone in its own colour with its number on it (front and
                                                          side) and the table id | parent | faces | size
  preview.py angles OUT.png --build BUILD SPECIES         front, three-quarter, side and back, textured

SPECIES is an id or a name. BUILD is a finished build folder (`python3 -m tools.dev build --name NAME` writes
build/NAME, docs/building.md): its species/*.json name the final model and texture of every species, with the size
recipe of content/models/imports/sizes.json already baked. The disc's own species (the Tamer among them) are read
from the extracted disc (--disc, default extracted/). Nothing here reads a file of the repository's history or
writes anywhere but OUT.png.

  --model [ID=]FILE.MMD    draw this model file instead of the build's (a candidate from tools/models/edit.py or a
                           generator), with the species' skeleton and texture
  --try [ID=]JSON          a size row tried on top of the build's model, in the fields of sizes.json (tools/models/
                           species_size.py apply): --try 333='{"bones": {"2": 1.2}, "factor": 1.05}'. The factors are
                           relative to what the build already has (factor defaults to 1). Its paint is not applied.
  --both                   grid: a species with --model or --try is drawn as built and then as tried (marked *)
  --slot N                 the animation slot whose first tick is the pose (default 0, the idle)
  --tick N                 that slot's tick N instead of the first (a mouth or a swing in the middle of a clip)
  --scale S                pixels per game unit (grid and angles default 0.8; bones fits the model to 620 pixels)

The pose is the first tick of the slot with the root's own motion and scale left out, as tools/sizes.py measures
it. A species the engine draws bigger or smaller by number (content/tables/species-rules.json `modelScale`:
Meteormon at 150 %) is drawn and measured at that size, so heights are the ones seen in the game.
Heights are the highest vertex above the ground (y = 0) in that pose. Pictures are made with animsheet's
rasterizer, which skips the faces turned away from the camera as the game does (RotNclip in model.c): a face
that shows only from inside, such as a mouth lining, is not drawn over the outside; standard library only.
"""
import argparse
import colorsys
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (ROOT, os.path.join(ROOT, 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import animsheet  # noqa: E402
import mmd  # noqa: E402
import species  # noqa: E402
from tools import image  # noqa: E402

BG = (40, 44, 52)
INK = (255, 255, 255)
DIM = (150, 160, 180)
RULE = (74, 80, 94)
TAMER = 0
VIEWS = (('front', 0), ('three-quarter', 45), ('side', 90), ('back', 180))


def stop(msg):
    raise SystemExit('preview: ' + msg)


# ---------------------------------------------------------------- inputs
class Build:
    """The species records of a build folder and the disc files its original species point at."""

    def __init__(self, build, disc):
        self.build = os.path.abspath(build)
        self.disc = os.path.abspath(disc or os.path.join(ROOT, 'extracted'))
        folder = os.path.join(self.build, 'species')
        files = glob.glob(os.path.join(folder, '*.json'))
        if not files:
            stop(f'{folder}: no species records. BUILD must be a finished build folder '
                 '(python3 -m tools.dev build --name NAME writes build/NAME; docs/building.md).')
        self.files = {}
        for f in files:
            head = os.path.basename(f).split('-')[0]
            if head.isdigit():
                self.files[int(head)] = f
        self._names = None

    def find(self, key):
        if str(key).isdigit():
            t = int(key)
            if t not in self.files:
                stop(f'species {t}: no record in {self.build}/species')
            return t
        if self._names is None:
            self._names = {}
            for t, f in self.files.items():
                with open(f) as h:
                    self._names.setdefault(json.load(h)['name'].lower(), t)
        t = self._names.get(str(key).lower())
        if t is None:
            stop(f'{key}: no species of that name in {self.build}/species')
        return t

    def _path(self, path):
        """A path of a species record: absolute, or relative to the checkout the build was made in."""
        if os.path.isabs(path):
            return path
        folder = self.build
        while True:
            hit = os.path.join(folder, path)
            if os.path.exists(hit):
                return hit
            up = os.path.dirname(folder)
            if up == folder:
                return os.path.join(ROOT, path)
            folder = up

    def _disc_model(self, name):
        hit = glob.glob(os.path.join(self.disc, 'CHDAT', 'MMD*', name + '.MMD'))
        if not hit:
            stop(f'{name}.MMD: not under {self.disc}/CHDAT. The disc\'s own species are read from the extracted disc '
                 '(tools/extract.sh, docs/building.md); pass its folder with --disc.')
        return hit[0]

    def _alltim(self):
        for p in (os.path.join(self.build, 'ALLTIM.TIM'), os.path.join(self.disc, 'CHDAT', 'ALLTIM.TIM')):
            if os.path.isfile(p):
                return p
        stop(f'ALLTIM.TIM: neither in {self.build} nor in {self.disc}/CHDAT')

    def load(self, t, model_file=None, row=None):
        """(name, model, skeleton, texture) of species t; `model_file` replaces the build's model, the size row `row`
        (sizes.json fields) is baked on top of it."""
        with open(self.files[t]) as h:
            s = json.load(h)
        m = s['model']
        if isinstance(m.get('skeleton'), list):
            skeleton = m['skeleton']
        elif t < species.NUM_ORIGINAL:
            skeleton = species.originals().rec[m.get('from', t)]['bones']
        else:
            stop(f'{self.files[t]}: no model.skeleton')
        path = model_file or m.get('partner_file') or m.get('file')
        if path:
            path = model_file or self._path(path)
        else:
            path = self._disc_model(m.get('name') or species.originals().rec[m.get('from', t)]['modelName'])
        if not os.path.isfile(path):
            stop(f'{path}: no such model file (species {t}; is the build finished?)')
        with open(path, 'rb') as h:
            data = h.read()
        if row is not None:
            from tools.models import species_size
            try:
                data = species_size.apply(data, skeleton, t, dict({'factor': 1.0}, **row))[0]
            except (ValueError, KeyError) as why:
                stop(f'species {t}: the size row cannot be applied: {why}')
        model = mmd.MMD.parse(data, len(skeleton))
        species.ALLTIM = self._alltim()               # where species_texture reads a disc texture from
        if 'file' in (s.get('texture') or {}):
            s['texture'] = dict(s['texture'], file=self._path(s['texture']['file']))
        tim = mmd.Tim4(species.species_texture(dict(s, _path=self.files[t])))
        return s['name'], model, skeleton, tim


# ---------------------------------------------------------------- posing
def engine_scale(t):
    """What the game multiplies species t's model by (modModelScale reads MOD_MODEL_SCALE, built from species-rules.json
    `modelScale`; 4096 = 100 %)."""
    with open(os.path.join(ROOT, 'content/tables/species-rules.json')) as h:
        rows = json.load(h)['modelScale']
    return next((r['percent'] * 4096 // 100 for r in rows if r['species'] == t), 4096) / 4096


def posed(model, skeleton, slot=0, tick=1, scale=1.0):
    """[(bone, [3 world points], uvs or None, decoded primitive)] of tick `tick` (1 = the first) of `slot`: the root's
    own motion and scale left out, Y down, the ground at 0 (tools/sizes.py posed_points, kept per triangle and per
    bone)."""
    nb = len(skeleton)
    table = model.anims.table
    if slot >= len(table) or table[slot] is None:
        stop(f'slot {slot}: the model has no animation there')
    player = mmd.AnimPlayer(model.anims.anims[table[slot]], nb, slot)
    for _ in range(max(1, tick)):
        if not player.tick(stop_at_infinite_loop=True):
            break
    pose = [list(v) for v in player.pose]
    pose[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
    world = [None] * nb

    def get(b):
        if world[b] is None:
            v = pose[b]
            R = mmd.rot_matrix(*v[3:6])
            L = [[R[i][j] * v[j] / 4096 for j in range(3)] + [v[6 + i]] for i in range(3)] + [[0, 0, 0, 1]]
            parent = skeleton[b][1]
            world[b] = mmd.mat_mul(get(parent), L) if parent >= 0 else L
        return world[b]
    tris, faces = [], {}
    for b, (obj, _) in enumerate(skeleton):
        if obj < 0:
            continue
        M = get(b)
        wv = [tuple(scale * (M[r][0] * x + M[r][1] * y + M[r][2] * z + M[r][3]) for r in range(3))
              for x, y, z, _ in model.tmd.obj_verts(obj)]
        faces[b] = len(model.tmd.objects[obj].prims)
        for prim in model.tmd.objects[obj].prims:
            d = prim.decode()
            ids = d['verts']
            for c in [(0, 1, 2)] + ([(1, 3, 2)] if len(ids) == 4 else []):
                tris.append((b, [wv[ids[k]] for k in c], [d['uv'][k] for k in c] if d['uv'] else None, d))
    if not tris:
        stop('the model has no faces')
    return tris, faces


def height_of(tris):
    """The highest vertex above the ground, in game units."""
    return -min(p[1] for _, pts, _, _ in tris for p in pts)


def bone_boxes(tris):
    """{bone: (min xyz, max xyz)} of the posed mesh of each bone, and {bone: the mean of its face corners}."""
    out, sums = {}, {}
    for b, pts, _, _ in tris:
        lo, hi = out.setdefault(b, ([1e9] * 3, [-1e9] * 3))
        acc = sums.setdefault(b, [0.0, 0.0, 0.0, 0])
        for p in pts:
            for k in range(3):
                lo[k] = min(lo[k], p[k])
                hi[k] = max(hi[k], p[k])
                acc[k] += p[k]
            acc[3] += 1
    return out, {b: [c / acc[3] for c in acc[:3]] for b, acc in sums.items()}


# ---------------------------------------------------------------- drawing
class Sprite:
    """One view of a posed model: the picture cropped to the model, the row of the ground in it, and the place of any
    world point in it."""

    def __init__(self, tris, yaw, scale, tim=None, colours=None):
        self.cam = cam = animsheet.Camera(yaw, 0)
        self.scale = scale
        view = [cam.view(p) for _, pts, _, _ in tris for p in pts]
        x0, x1 = min(v[0] for v in view), max(v[0] for v in view)
        y0, y1 = min(v[1] for v in view), max(v[1] for v in view)
        self.w = int((x1 - x0) * scale) + 4
        self.h = int((y1 - y0) * scale) + 4
        self.ox, self.oy = 2 - x0 * scale, 2 - y0 * scale
        self.ground = int(round(self.oy))             # the row of y = 0
        side = max(self.w, self.h)
        buf = bytearray(bytes((*BG, 255)) * (side * side))
        if colours is None:
            draw = [(pts, uv, d) for _, pts, uv, d in tris]
        else:
            draw = [(pts, None, {'cba': 0, 'colors': [colours[b]]}) for b, pts, _, _ in tris]
        animsheet.raster(draw, cam, tim, side, scale, self.ox, self.oy, buf, 0, side, cull=True)
        self.picture = image.frombytes('RGBA', (side, side), bytes(buf)).convert('RGB').crop((0, 0, self.w, self.h))

    def at(self, point):
        x, y, _ = self.cam.view(point)
        return x * self.scale + self.ox, y * self.scale + self.oy


def hline(canvas, x0, x1, y, colour):
    if 0 <= y < canvas.height and x1 > x0:
        canvas.paste(image.new('RGB', (x1 - x0, 1), colour), (x0, y))


def label(draw, xy, text, fill=INK, size=12, outline=False):
    font = image.ImageFont.load_default(size=size)
    if outline:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            draw.text((xy[0] + dx, xy[1] + dy), text, fill=(0, 0, 0), font=font)
    draw.text(xy, text, fill=fill, font=font)


def text_width(text, size=12):
    return image.ImageFont.load_default(size=size).getbbox(text)[2]


def bone_colours(bones):
    out = {}
    for k, b in enumerate(sorted(bones)):
        rgb = colorsys.hsv_to_rgb(k * 0.381966 % 1, 0.85 if k % 2 else 0.6, 0.95 if k % 3 else 0.75)
        out[b] = tuple(int(255 * c) for c in rgb)
    return out


# ---------------------------------------------------------------- commands
def overrides(B, a, default=None):
    """{id: (model file or None, size row or None)} of --model and --try; an item without ID= is for `default`."""
    out = {}
    for items, slot in ((a.model, 0), (a.tries, 1)):
        for item in items or []:
            key, sep, value = item.partition('=')
            if not sep or not (key.isdigit() or key.replace('-', '').isalpha()):
                key, value = default, item
            if key is None:
                stop(f'{item}: write ID=... here')
            if slot:
                try:
                    value = json.loads(value)
                except ValueError as why:
                    stop(f'--try {value}: not JSON ({why})')
                if not isinstance(value, dict):
                    stop(f'--try {value}: a JSON object with the fields of a sizes.json row')
            t = B.find(key)
            pair = list(out.get(t, (None, None)))
            pair[slot] = value
            out[t] = tuple(pair)
    return out


def cmd_grid(a):
    B = Build(a.build, a.disc)
    over = overrides(B, a)
    ids = [TAMER] + [t for t in (B.find(k) for k in a.species) if t != TAMER]
    scale = a.scale or 0.8
    gap, head, pad = 36, 46, 14
    cols = []
    for t in ids:
        for tried in ([False, True] if a.both and t in over else [t in over]):
            name, model, skeleton, tim = B.load(t, *(over[t] if tried else ()))
            tris, _ = posed(model, skeleton, a.slot, a.tick, engine_scale(t))
            cols.append(dict(id=t, name=name + (' *' if tried else ''), height=height_of(tris),
                             views=[Sprite(tris, yaw, scale, tim) for yaw in (0, 90)]))
    tamer = cols[0]['height']
    for c in cols:
        c['text'] = (f'{c["name"]} ({c["id"]})', f'{c["height"] / tamer:.2f}x   {c["height"]:.0f}')
        c['w'] = max([v.w for v in c['views']] + [text_width(s, 12) for s in c['text']])
    W = gap + sum(c['w'] + gap for c in cols)
    rows = []
    for r in range(2):
        up = max(c['views'][r].ground for c in cols)
        down = max(c['views'][r].h - c['views'][r].ground for c in cols)
        rows.append((up, down))
    H = sum(head + up + down + pad for up, down in rows)
    canvas = image.new('RGB', (W, H), BG)
    draw = image.ImageDraw.Draw(canvas)
    y = 0
    for r, (up, down) in enumerate(rows):
        base = y + head + up
        hline(canvas, 0, W, base, RULE)
        hline(canvas, 0, W, base - int(round(tamer * scale)), RULE)
        label(draw, (4, y + head - 16), ('front', 'side')[r], DIM, 11)
        x = gap
        for c in cols:
            v = c['views'][r]
            canvas.paste(v.picture, (x + (c['w'] - v.w) // 2, base - v.ground))
            label(draw, (x, y + 4), c['text'][0])
            label(draw, (x, y + 20), c['text'][1], DIM)
            x += c['w'] + gap
        y = base + down + pad
    canvas.save(a.out)
    for c in cols:
        print(f'{c["id"]:4d} {c["name"]:<22} {c["height"]:7.1f}  {c["height"] / tamer:.2f}x')
    print(f'{a.out}: {W}x{H}')


def one(a):
    B = Build(a.build, a.disc)
    t = B.find(a.species)
    over = overrides(B, a, str(t))
    if set(over) - {t}:
        stop('--model and --try are for the species drawn')
    name, model, skeleton, tim = B.load(t, *over.get(t, ()))
    tris, faces = posed(model, skeleton, a.slot, a.tick, engine_scale(t))
    return t, name + (' *' if over else ''), skeleton, tim, tris, faces


def cmd_bones(a):
    t, name, skeleton, _, tris, faces = one(a)
    height = height_of(tris)
    boxes, middles = bone_boxes(tris)
    colours = bone_colours(boxes)
    span = max(hi[1] for _, hi in boxes.values()) - min(lo[1] for lo, _ in boxes.values())
    scale = a.scale or 620 / max(1.0, span)
    views = [Sprite(tris, yaw, scale, colours=colours) for yaw in (0, 90)]
    lines = [f'{"id":>3} {"parent":>6} {"faces":>5}  size x*y*z']
    for b, (obj, parent) in enumerate(skeleton):
        if b in boxes:
            lo, hi = boxes[b]
            size = '*'.join(f'{hi[k] - lo[k]:.0f}' for k in range(3))
        else:
            size = '-'
        lines.append(f'{b:>3} {parent:>6} {faces.get(b, 0):>5}  {size}')
    gap, head, row = 30, 44, 17
    table_w = max(text_width(s, 12) for s in lines) + 40
    W = gap + sum(v.w + gap for v in views) + table_w
    H = max(head + max(v.h for v in views) + gap, head + row * len(lines) + gap)
    canvas = image.new('RGB', (W, H), BG)
    draw = image.ImageDraw.Draw(canvas)
    label(draw, (gap, 6), f'{name} ({t})   {len(skeleton)} bones   height {height:.0f}', INK, 14)
    x = gap
    for v, title in zip(views, ('front', 'side')):
        canvas.paste(v.picture, (x, head))
        label(draw, (x, head - 16), title, DIM, 11)
        for b, middle in sorted(middles.items()):
            px, py = v.at(middle)
            s = str(b)
            label(draw, (int(x + px - text_width(s, 13) / 2), int(head + py - 7)), s, INK, 13, outline=True)
        x += v.w + gap
    for i, s in enumerate(lines):
        yy = head + i * row
        if i and (i - 1) in colours:
            canvas.paste(image.new('RGB', (12, 12), colours[i - 1]), (x, yy))
        label(draw, (x + 20, yy), s, INK if i else DIM)
    canvas.save(a.out)
    print('\n'.join(lines))
    print(f'{a.out}: {W}x{H}')


def cmd_angles(a):
    t, name, _, tim, tris, _ = one(a)
    scale = a.scale or 0.8
    views = [(title, Sprite(tris, yaw, scale, tim)) for title, yaw in VIEWS]
    gap, head = 30, 44
    up = max(v.ground for _, v in views)
    down = max(v.h - v.ground for _, v in views)
    W = gap + sum(v.w + gap for _, v in views)
    H = head + up + down + gap
    canvas = image.new('RGB', (W, H), BG)
    draw = image.ImageDraw.Draw(canvas)
    hline(canvas, 0, W, head + up, RULE)
    label(draw, (gap, 6), f'{name} ({t})   height {height_of(tris):.0f}', INK, 14)
    x = gap
    for title, v in views:
        canvas.paste(v.picture, (x, head + up - v.ground))
        label(draw, (x, head - 16), title, DIM, 11)
        x += v.w + gap
    canvas.save(a.out)
    print(f'{a.out}: {W}x{H}')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for cmd, fn, many in (('grid', cmd_grid, True), ('bones', cmd_bones, False), ('angles', cmd_angles, False)):
        p = sub.add_parser(cmd)
        p.add_argument('out', metavar='OUT.png')
        p.add_argument('species', metavar='SPECIES', **({'nargs': '+'} if many else {}))
        p.add_argument('--build', required=True, metavar='BUILD', help='a finished build folder (build/NAME)')
        p.add_argument('--disc', metavar='DIR', help='the extracted disc (default extracted/)')
        p.add_argument('--model', action='append', metavar='[ID=]FILE.MMD', help='a model file instead of the build\'s')
        p.add_argument('--try', dest='tries', action='append', metavar='[ID=]JSON', help='a size row tried on top')
        if many:
            p.add_argument('--both', action='store_true', help='as built and as tried')
        p.add_argument('--slot', type=lambda v: int(v, 0), default=0)
        p.add_argument('--tick', type=int, default=1)
        p.add_argument('--scale', type=float)
        p.set_defaults(fn=fn)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == '__main__':
    main()
