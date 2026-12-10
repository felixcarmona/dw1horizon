"""run from the checkout: .venv/bin/python cannon.py OUT.png SPECIES... : Council size grid (front, side)"""
import sys
sys.path[:0] = ['tools/models', 'tools', '.']
import preview as P, animsheet
from tools.image import Image, ImageDraw, ImageFont
B = P.Build('build/council', None)
import os, io, contextlib
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pose.py')).read()
ns = {}
with contextlib.redirect_stdout(io.StringIO()):
    exec(src[:src.index('\nW = 900')], ns)
def col(t):
    name, model, sk, tim = B.load(t)
    tris, _ = P.posed(model, sk, 0, 0, P.engine_scale(t))
    return dict(name='Tamer' if t == P.TAMER else name, h=P.height_of(tris), tris=tris, tim=tim)
star = col(B.find('Starmon'))
import numpy as np
cut = ns['cut']
cx = ns['cx']
pts = lambda f: np.concatenate([np.array(x[1], float) for x in cut if f(x[0])])
body = pts(lambda b: b == 1)
piv = np.array([cx, pts(lambda b: b == 13)[:, 1].min(), (body[:, 2].min() + body[:, 2].max()) / 2])
print('bones', sorted({x[0] for x in cut}))
shift = {}
for chain in ((2, 3, 4), (5, 6, 7)):
    pass
def side_of(p): return 1 if np.mean(p, 0)[0] > cx else -1
others = [b for b in {x[0] for x in cut} if b != 1 and not 8 <= b <= 15]
for b in others:
    for k in (1, -1):
        root = [np.array(x[1], float) for x in cut if x[0] == (2 if b in (2, 3, 4) else 5 if b in (5, 6, 7) else b) and side_of(x[1]) == k]
        if root:
            shift[b, k] = 0.1 * (np.concatenate(root).mean(0) - piv)
for k in (1, -1):
    rib = sorted(b for (b, s_) in shift if b >= 16 and s_ == k)
    for b in rib:
        shift[b, k] = shift[rib[0], k]
big = []
for b, p, uv, d_ in cut:
    p = np.array(p, float)
    if b == 1:
        p = piv + (p - piv) * 1.1
    elif b in others:
        k = side_of(p)
        p = p + shift.get((b, k), shift.get((b, -k)))
    big.append((b, p.tolist(), uv, d_))
ground = max(np.array(x[1])[:, 1].max() for x in big)
f_ = 0.90 * P.height_of(col(P.TAMER)['tris']) / P.height_of(big)
big = [(b, [[(q[0] - cx) * f_ + cx, ground + (q[1] - ground) * f_, q[2] * f_] for q in p], uv, d_) for b, p, uv, d_ in big]
print('overall factor', f_)
new = dict(name='Starmon new version', h=P.height_of(big), tris=big, tim=ns['tim'])
cols = [col(P.TAMER), star, new, col(B.find('Mamemon'))]
W = H = 900
tamer = cols[0]['h']
sc = 430 / max(c['h'] for c in cols)
for c in cols:
    c['views'] = []
    for yaw in (0, 90, 180):
        buf = bytearray(W * H * 4)
        animsheet.raster([(p, uv, d) for _, p, uv, d in c['tris']], animsheet.Camera(yaw, 0), c['tim'], W, sc, W / 2, H - 200, buf, 0, W, cull=True)
        im = Image.frombytes('RGBA', (W, H), bytes(buf))
        c['views'].append(im.crop((im.getbbox()[0], 0, im.getbbox()[2], H)))
f = ImageFont.load_default(size=22)
for c in cols:
    c['text'] = c['name'] if c['name'] == 'Tamer' else f"{c['name']} {c['h'] / tamer:.2f}"
    c['w'] = max([v.width for v in c['views']] + [int(f.getlength(c['text']))])
gap = 50
total = gap + sum(c['w'] + gap for c in cols)
rows = []
for r in range(3):
    top = min(c['views'][r].getbbox()[1] for c in cols)
    bot = max(c['views'][r].getbbox()[3] for c in cols)
    rows.append((top, bot))
heights = [bot - top + 70 for top, bot in rows]
canvas = Image.new('RGBA', (total, sum(heights)), (*P.BG, 255))
d = ImageDraw.Draw(canvas)
y = 0
for r, (top, bot) in enumerate(rows):
    off = y + 50 - top
    for line in (H - 200, H - 200 - tamer * sc):
        d.line((0, off + line, total, off + line), fill=(110, 118, 135, 255), width=2)
    x = gap
    for c in cols:
        v = c['views'][r]
        canvas.alpha_composite(v, (x + (c['w'] - v.width) // 2, off)) if off >= 0 else canvas.alpha_composite(v.crop((0, -off, v.width, H)), (x + (c['w'] - v.width) // 2, 0))
        d.text((x + (c['w'] - f.getlength(c['text'])) / 2, off + v.getbbox()[1] - 32), c['text'], font=f, fill=(*P.INK[:3], 255))
        x += c['w'] + gap
    y += heights[r]
canvas.convert('RGB').save(sys.argv[1])
for c in cols:
    print(c['name'], round(c['h'] / tamer, 2))
