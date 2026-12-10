import sys
sys.path[:0] = ['tools/models', 'tools', '.']
import preview as P, animsheet, numpy as np
from tools.image import Image, ImageDraw, ImageFont
B = P.Build('build/council', None)
t = B.find('Starmon'); _, model, sk, tim = B.load(t)
tris = P.posed(model, sk, 0, 0, P.engine_scale(t))[0]
top = lambda b: min(np.array(x[1])[:, 1].min() for x in tris if x[0] == b)
dy = ((top(9) - top(8)) + (top(13) - top(12))) / 2          # y grows downwards
print('thigh drop', dy)
MORE_ = float(__import__('os').environ.get('MORE', '26')); BACK_ = float(__import__('os').environ.get('BACK', '0'))
cut = []
for b, p, uv, d in tris:
    if b in (8, 12):
        continue
    p = np.array(p, float)
    if b not in range(8, 16):
        p = p + [0, dy + float(__import__('os').environ.get('MORE', '26')), float(__import__('os').environ.get('BACK', '0'))]
    cut.append((b, p.tolist(), uv, d))
body = np.concatenate([np.array(x[1], float) for x in cut if x[0] == 1])
cx = (body[:, 0].min() + body[:, 0].max()) / 2
assert all(len(x[1]) == 3 for x in cut)
right = [(b, [[q[0] + float(__import__('os').environ.get('IN', '0')), q[1], q[2]] for q in p], uv, d_) for b, p, uv, d_ in cut if b in (13, 14, 15)]
print('right leg x', np.mean([np.array(x[1])[:, 0].mean() for x in right]), 'centre', cx)
cut = [x for x in cut if x[0] not in (9, 10, 11, 13, 14, 15)] + right
for b, p, uv, d_ in right:
    p = [[2 * cx - q[0], q[1], q[2]] for q in p]
    cut.append((b, [p[0], p[2], p[1]], [uv[0], uv[2], uv[1]], d_))
for b in (1, 9, 13):
    a_ = [np.concatenate([np.array(x[1]) for x in cut if x[0] == b and (np.mean(x[1], 0)[0] - cx) * k > 0] or [np.zeros((1, 3))]) for k in ((1, -1) if b != 1 else (1,))]
    for v in a_: print('bone', b, v.min(0).round(), v.max(0).round())
UP = float(__import__('os').environ.get('UP', '0'))
if UP:
    # the shins reach up into the body: the higher a point, the further it moves up and towards the centre
    sh = np.concatenate([np.array(x[1]) for x in cut if x[0] == 13])
    y_lo, y_hi = sh[:, 1].max(), sh[:, 1].min()
    IW = float(__import__('os').environ.get('IW', '0'))
    def reach(q):
        w = np.clip((y_lo - q[1]) / (y_lo - y_hi), 0, 1)
        return [q[0] - np.sign(q[0] - cx) * IW * w, q[1] - UP * w, q[2] + float(__import__("os").environ.get("BK", "0")) * w]
    cut = [(b, [reach(q) for q in p], uv, d_) if b == 13 else (b, p, uv, d_) for b, p, uv, d_ in cut]
LEAN = float(__import__('os').environ.get('LEAN', '0'))
if LEAN:
    # rigid turn of each shin about its lower end: same size and shape
    sh = np.concatenate([np.array(x[1]) for x in cut if x[0] == 13])
    y_lo = sh[:, 1].max()
    piv = {k: np.mean(sh[((sh[:, 0] - cx) * k > 0) & (sh[:, 1] > y_lo - 8), 0]) for k in (1, -1)}
    def turn(p):
        k = 1 if np.mean(p, 0)[0] > cx else -1
        a = np.radians(LEAN) * k
        return [[piv[k] + np.cos(a) * (q[0] - piv[k]) + np.sin(a) * (q[1] - y_lo), y_lo - np.sin(a) * (q[0] - piv[k]) + np.cos(a) * (q[1] - y_lo), q[2]] for q in p]
    cut = [(b, turn(p), uv, d_) if b == 13 else (b, p, uv, d_) for b, p, uv, d_ in cut]
# the arms: each segment turned to point as Mamemon's does in its idle pose
import mmd
def joints(model, skeleton, scale):
    pl = mmd.AnimPlayer(model.anims.anims[model.anims.table[0]], len(skeleton), 0); pl.tick(stop_at_infinite_loop=True)
    pose = [list(v) for v in pl.pose]; pose[0] = [4096, 4096, 4096, 0, 0, 0, 0, 0, 0]
    w = {}
    def get(b):
        if b not in w:
            v = pose[b]; R = mmd.rot_matrix(*v[3:6])
            L = [[R[i][j] * v[j] / 4096 for j in range(3)] + [v[6 + i]] for i in range(3)] + [[0, 0, 0, 1]]
            par = skeleton[b][1]
            w[b] = mmd.mat_mul(get(par), L) if par >= 0 else L
        return w[b]
    return [scale * np.array([get(b)[r][3] for r in range(3)]) for b in range(len(skeleton))]
mt = B.find('Mamemon'); _, mm, msk, _t = B.load(mt)
MJ = joints(mm, msk, P.engine_scale(mt)); SJ = joints(model, sk, P.engine_scale(t))
Mtr = P.posed(mm, msk, 0, 0, P.engine_scale(mt))[0]
cen = lambda ts, b: np.concatenate([np.array(x[1], float) for x in ts if x[0] == b]).mean(0)
def turn(a, c):
    a, c = a / np.linalg.norm(a), c / np.linalg.norm(c)
    v, k = np.cross(a, c), float(a @ c)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + k)
side = lambda ts, b: np.sign(cen(ts, b)[0])
for s_arm in ((2, 3, 4), (5, 6, 7)):
    m_arm = [a_ for a_ in ((3, 4, 5), (7, 8, 9)) if side(Mtr, a_[2]) == side(tris, s_arm[2])][0]
    sdir = [SJ[s_arm[1]] - SJ[s_arm[0]], SJ[s_arm[2]] - SJ[s_arm[1]], cen(tris, s_arm[2]) - SJ[s_arm[2]]]
    mdir = [MJ[m_arm[1]] - MJ[m_arm[0]], MJ[m_arm[2]] - MJ[m_arm[1]], cen(Mtr, m_arm[2]) - MJ[m_arm[2]]]
    at = SJ[s_arm[0]]
    down = np.array([0, 0, 0.])
    new = []
    for i, b in enumerate(s_arm):
        R = turn(sdir[i], mdir[i])
        shift = np.array([side(tris, s_arm[2]) * [0.3, 0.7, 1.0][i] * float(__import__('os').environ.get('OUT', '0')), dy + MORE_, BACK_])
        new += [(b, ((np.array(p, float) - SJ[b]) @ R.T + at + shift).tolist(), uv, d_) for bb, p, uv, d_ in tris if bb == b]
        if i < 2:
            at = at + R @ (SJ[s_arm[i + 1]] - SJ[b])
    cut = [x for x in cut if x[0] not in s_arm] + new
if __import__('os').environ.get('SQ'):
    # the idle turns the star: face it straight ahead so both sides sit the same way over the legs
    V_ = np.concatenate([np.array(x[1], float) for x in cut if x[0] == 1])
    lo, hi = V_[V_[:, 0].argmin()], V_[V_[:, 0].argmax()]
    a_ = np.arctan2(hi[2] - lo[2], hi[0] - lo[0]); c_, s_ = np.cos(a_), np.sin(a_)
    zc = (hi[2] + lo[2]) / 2
    sq = lambda q: [cx + c_ * (q[0] - cx) + s_ * (q[2] - zc), q[1], zc - s_ * (q[0] - cx) + c_ * (q[2] - zc) + float(__import__('os').environ.get('ZB', '0'))]
    cut = [(b, [sq(q) for q in p], uv, d_) if b not in range(8, 20) else (b, p, uv, d_) for b, p, uv, d_ in cut]
if __import__('os').environ.get('ARMS'):
    mean_x = lambda arm: np.mean([np.array(x[1])[:, 0].mean() for x in cut if x[0] in arm])
    keep, gone = sorted(((2, 3, 4), (5, 6, 7)), key=mean_x)
    cut = [x for x in cut if x[0] not in gone]
    cut += [(b, [[2 * cx - q[0], q[1], q[2]] for q in (p[0], p[2], p[1])], [uv[0], uv[2], uv[1]], d_) for b, p, uv, d_ in cut if b in keep]
V_ = np.concatenate([np.array(x[1], float) for x in cut if x[0] == 1])
lo, hi = V_[V_[:, 0].argmin()], V_[V_[:, 0].argmax()]
low = V_[V_[:, 1] > V_[:, 1].max() - 25]
print('arm tips', lo.round(), hi.round(), 'low tips', low[low[:, 0].argmin()].round(), low[low[:, 0].argmax()].round())
W = 900
rows = []
for name, ts in (('Starmon', tris), ('Starmon, Mamemon idle pose', cut)):
    row = []
    for yaw in (0, 90, 180):
        buf = bytearray(W * W * 4)
        animsheet.raster([(p, uv, d) for _, p, uv, d in ts], animsheet.Camera(yaw, 0), tim, W, 1.7, W / 2, W - 120, buf, 0, W, cull=True)
        row.append(Image.frombytes('RGBA', (W, W), bytes(buf)))
    rows.append((name, row))
boxes = [v.getbbox() for _, r in rows for v in r]
y0, y1 = min(b[1] for b in boxes), max(b[3] for b in boxes)
half = max(max(450 - b[0], b[2] - 450) for b in boxes) + 20
H = y1 - y0 + 70
im = Image.new('RGBA', (half * 6, H * 2), (*P.BG, 255)); d = ImageDraw.Draw(im); f = ImageFont.load_default(size=24)
for r, (name, row) in enumerate(rows):
    for c, v in enumerate(row):
        im.alpha_composite(v.crop((450 - half, y0, 450 + half, y1)), (c * half * 2, r * H + 55))
    d.text((14, r * H + 12), name, font=f, fill=(*P.INK[:3], 255))
for r in range(2):
    d.line((0, r * H + 55 + (y1 - y0) - 1, half * 6, r * H + 55 + (y1 - y0) - 1), fill=(110, 118, 135, 255), width=2)
im.convert('RGB').save(sys.argv[1])
