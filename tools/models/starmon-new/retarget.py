import sys, io, contextlib, os, subprocess, numpy as np
sys.path[:0] = ['tools/models', 'tools', '.']
import preview as P, animsheet, mmd
from tools.image import Image, ImageDraw, ImageFont
S = os.path.dirname(os.path.abspath(__file__))
for k, v in dict(LEAN='22', ZB='10', SQ='1', ARMS='1', IN='12', MORE='50', BACK='-30', OUT='42').items():
    os.environ.setdefault(k, v)
src = open(S + '/stcmp2.py').read()
src = src[:src.index("cols = [col(P.TAMER)")]
ns = {'__file__': S + '/stcmp2.py'}
with contextlib.redirect_stdout(io.StringIO()):
    exec(src, ns)
B, rest, cx, tim = ns['B'], ns['big'], ns['cx'], ns['ns']['tim']
def load(n):
    t = B.find(n); _, m, sk, _t = B.load(t)
    return m, sk, P.engine_scale(t)
mm, sm = load('Mamemon'), load('Starmon')
def pose(model, slot, tick):
    tr = P.posed(model[0], model[1], slot, tick, model[2])[0]
    return {b: np.concatenate([np.array(x[1], float) for x in tr if x[0] == b]) for b in {x[0] for x in tr}}
def length(model, slot):
    return len(mmd.simulate(model[0].anims.anims[model[0].anims.table[slot]], len(model[1]))[0])
def fit(a, b):
    ca, cb = a.mean(0), b.mean(0)
    U, _, Vt = np.linalg.svd((a - ca).T @ (b - cb))
    R = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
    return R, ca, cb
M0, S0 = pose(mm, 0, 1), pose(sm, 0, 1)
ratio = 0.90 / 0.54
MAP = {(1, 0): 10, (5, 1): 7, (6, 1): 8, (7, 1): 9, (5, -1): 3, (6, -1): 4, (7, -1): 5,
       (13, 1): 12, (14, 1): 13, (15, 1): 14, (13, -1): 16, (14, -1): 17, (15, -1): 18}
def key(b, p):
    return (b, 0) if b == 1 else (b, 1 if np.mean(p, 0)[0] > cx else -1)
centre = {}
for k in MAP:
    centre[k] = np.concatenate([np.array(p) for b, p, _, _ in rest if key(b, p) == k]).mean(0)
rib = {b: np.concatenate([np.array(p) for bb, p, _, _ in rest if bb == b]).mean(0) for b in (16, 17, 18, 19)}
def frame(slot, tick):
    M = pose(mm, slot, (tick - 1) % length(mm, slot) + 1)
    O = pose(sm, slot, (tick - 1) % length(sm, slot) + 1)
    T = {}
    R, a, b = fit(M0[10], M[10])
    T[1, 0] = (R, centre[1, 0], centre[1, 0] + (b - a) * ratio)
    for chain in ((5, 6, 7), (13, 14, 15)):
        for side in (1, -1):
            parent = T[1, 0]
            prev = (1, 0)
            for bone in chain:
                k = (bone, side)
                R = fit(M0[MAP[k]], M[MAP[k]])[0]
                if prev == (1, 0):
                    joint = centre[k]            # the first segment rides on the body
                else:
                    joint = (centre[prev] + centre[k]) / 2
                Rp, ap, cp = parent
                at = (joint - ap) @ Rp.T + cp    # where the parent carries the joint
                T[k] = (R, joint, at)
                parent, prev = T[k], k
    bR, ba, bb = fit(S0[1], O[1])
    R1, c1, d1 = T[1, 0]
    out = []
    for b, p, uv, d in rest:
        p = np.array(p, float)
        if b >= 16:
            # the ribbon keeps its own movement relative to Starmon's body, carried by the new body
            R, a, c = fit(S0[b], O[b])
            Rrel = bR.T @ R
            moved = bR.T @ (c - bb) + ba
            p = (p - rib[b]) @ Rrel.T + rib[b] + (moved - a)
            p = (p - c1) @ R1.T + d1
        else:
            R, a, c = T[key(b, p)]
            p = (p - a) @ R.T + c
        out.append((p.tolist(), uv, d))
    low = max(q[1] for p, _, _ in out for q in p)
    if low > 0:
        out = [([[q[0], q[1] - low, q[2]] for q in p], uv, d) for p, uv, d in out]
    high = min(q[1] for p, _, _ in out for q in p)
    if high < -295:                      # keep high jumps inside the picture
        out = [([[q[0], q[1] - 295 - high, q[2]] for q in p], uv, d) for p, uv, d in out]
    return out
def ribbons(P3, ids, R0, bi, Rb, a0, a1, tick):
    # ribbons: both start at the orange stud above the black disc
    body0 = np.concatenate([R0[i] for i in bi])
    cxb = (body0[:, 0].min() + body0[:, 0].max()) / 2
    near = body0[(abs(body0[:, 0] - cxb) < 40) & (abs(body0[:, 1] + 196) < 30)]
    stud = np.array([cxb, float(os.environ.get('RY', '-196')), near[:, 2].max() + 10])
    stud_now = (stud - a0) @ Rb.T + a1
    # idle ribbon shape (hanging down the back), both roots on the stud, with a slow tired sway
    for k, pair in enumerate(((16, 17), (18, 19))):
        seg = [i for i, x in enumerate(ids) if x in pair]
        pts = np.concatenate([R0[i] for i in seg])
        root = pts[np.argsort(np.linalg.norm(pts - stud, axis=1))[:4]].mean(0)
        length_ = np.linalg.norm(pts - root, axis=1).max()
        for i in seg:
            v = R0[i] - root
            w = np.linalg.norm(v, axis=1) / length_
            ang = 0.14 * np.sin(2 * np.pi * tick / 21 + k * 1.7 - 2.0 * w) * w
            q = v.copy()
            q[:, 0] = v[:, 0] * np.cos(ang) - v[:, 1] * np.sin(ang)
            q[:, 1] = v[:, 0] * np.sin(ang) + v[:, 1] * np.cos(ang)
            dr = np.radians(float(os.environ.get("DROOP", "22")))
            y_, z_ = q[:, 1].copy(), q[:, 2].copy()
            q[:, 1] = y_ * np.cos(dr) + z_ * np.sin(dr)
            q[:, 2] = -y_ * np.sin(dr) + z_ * np.cos(dr)
            P3[i] = q + stud_now
            P3[i][:, 1] = np.minimum(P3[i][:, 1], -3)
def recentred(out, tick):
    # every other clip: the same rooting on the orange stud, following the body of that frame
    ids = [x[0] for x in rest]
    R0 = [np.array(p, float) for _, p, _, _ in rest]
    P3 = [np.array(p, float) for p, _, _ in out]
    bi = [i for i, b in enumerate(ids) if b == 1]
    Rb, a0, a1 = fit(np.concatenate([R0[i] for i in bi]), np.concatenate([P3[i] for i in bi]))
    ribbons(P3, ids, R0, bi, Rb, a0, a1, tick)
    return [(P3[i].tolist(), uv, d) for i, (_, uv, d) in enumerate(out)]
def grounded(out, slot, tick):
    # every limb goes where Mamemon's is (scaled): hands out at the sides, legs short under the body, boots side by side
    M = pose(mm, slot, (tick - 1) % length(mm, slot) + 1)
    ids = [x[0] for x in rest]
    side = [key(b, p)[1] for b, p, _, _ in rest]
    P3 = [np.array(p, float) for p, _, _ in out]
    group = lambda k: [i for i in range(len(ids)) if (ids[i], side[i]) == k or (k == (1, 0) and ids[i] == 1)]
    mid = lambda k: (lambda v: (v.min(0) + v.max(0)) / 2)(np.concatenate([P3[i] for i in group(k)]))
    body = mid((1, 0)); mbody = (M[10].min(0) + M[10].max(0)) / 2
    shift = {}
    for k, mb in MAP.items():
        want = (M[mb].min(0) + M[mb].max(0)) / 2 * ratio
        want[2] += body[2] - mbody[2] * ratio
        want[0] += body[0]
        if k[0] in (13, 14, 15):
            want[0] = body[0] + k[1] * (abs(want[0] - body[0]) + float(os.environ.get('GAP', '6')))
        if k[0] in (5, 6, 7):
            want[0] += k[1] * float(os.environ.get('OUTW', '14'))
        shift[k] = want - mid(k)
    bodyshift = shift[1, 0]
    for i, b in enumerate(ids):
        k = (1, 0) if b == 1 or b >= 16 else (b, side[i])
        P3[i] += shift.get(k, bodyshift)
    for limb in ((13, 14, 15), (5, 6, 7)):
        mine = [i for i, b in enumerate(ids) if b in limb]
        low = max(P3[i][:, 1].max() for i in mine)
        end = [i for i in mine if ids[i] == limb[-1]]
        lift = -max(P3[i][:, 1].max() for i in end)
        for i in end:
            P3[i][:, 1] += lift
    # the shin and boot keep their own shape; only the black ribbed tube stretches, from its idle place on the black
    # disc to its idle joint with the shin
    R0 = [np.array(p, float) for _, p, _, _ in rest]
    bi = [i for i, b in enumerate(ids) if b == 1]
    Rb, a0, a1 = fit(np.concatenate([R0[i] for i in bi]), np.concatenate([P3[i] for i in bi]))
    # nothing is resized: each ribbed tube keeps its length. The body comes down or up until the leg tubes reach the
    # shins; shins, boots, cuffs and hands move as solid pieces onto the tube ends
    sel = lambda b, s_: [i for i, x in enumerate(ids) if x == b and side[i] == s_]
    cat = lambda arr, b, s_: np.concatenate([arr[i] for i in sel(b, s_)])
    def ends(first, mid_, s_):
        f0, m0 = cat(R0, first, s_), cat(R0, mid_, s_)
        axis0 = m0.mean(0) - f0.mean(0); axis0 /= np.linalg.norm(axis0)
        t = (f0 - f0.mean(0)) @ axis0; span = t.max() - t.min()
        top0 = f0[t <= t.min() + 0.25 * span].mean(0); bot0 = f0[t >= t.max() - 0.25 * span].mean(0)
        Rm, c0, c1_ = fit(m0, cat(P3, mid_, s_))
        return top0, bot0, (top0 - a0) @ Rb.T + a1, (bot0 - c0) @ Rm.T + c1_
    drops = []
    for s_ in (1, -1):
        top0, bot0, top, bot = ends(13, 14, s_)
        L = np.linalg.norm(bot0 - top0); h = np.hypot(*(bot - top)[[0, 2]])
        drops.append(bot[1] - np.sqrt(max(L * L - h * h, 0)) - top[1])
    drop = np.array((0, np.mean(drops), 0.))
    for i, b in enumerate(ids):
        if b == 1:
            P3[i] += drop
    a1 = a1 + drop
    for chain in ((13, 14, 15), (5, 6, 7)):
        for s_ in (1, -1):
            top0, bot0, top, bot = ends(chain[0], chain[1], s_)
            L = np.linalg.norm(bot0 - top0)
            v = bot - top
            h = np.hypot(v[0], v[2])
            if abs(v[1]) < L and h > 1:
                want = top + np.array((v[0], 0, v[2])) / h * np.sqrt(L * L - v[1] ** 2) + (0, v[1], 0)
            else:
                want = top + v / np.linalg.norm(v) * L
            for bone in chain[1:]:
                for i in sel(bone, s_):
                    P3[i] += want - bot
            old = (bot0 - top0) / L; nw = (want - top) / L
            v = np.cross(old, nw); c = old @ nw
            K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
            Q = np.eye(3) + K + K @ K / (1 + c)
            for i in sel(chain[0], s_):
                P3[i] = top + (R0[i] - top0) @ Q.T
            if tick == 1:
                print('limb', chain[0], s_, 'moved', np.round(want - bot), 'drop', np.round(drop[1]), file=sys.stderr)
    ribbons(P3, ids, R0, bi, Rb, a0, a1, tick)
    return [(P3[i].tolist(), uv, d) for i, (_, uv, d) in enumerate(out)]
import json
W = 300
VIEWS = ((0, 0), (40, 0), (90, 0), (225, 35), (180, 0))
font = ImageFont.load_default(size=22)
_, mmodel, _s, mtim = B.load(B.find('Mamemon'))
sname = json.load(open('content/species/243-starmon.json'))['techniques']
mname = json.load(open('content/species/13-mamemon.json'))['techniques']
def row(tr, texture, label):
    im = Image.new('RGB', (W * len(VIEWS), W), P.BG[:3])
    if tr is not None:
        for i, (yaw, pitch) in enumerate(VIEWS):
            buf = bytearray(W * W * 4)
            animsheet.raster(tr, animsheet.Camera(yaw, pitch), texture, W, 0.60, W / 2, W - 62, buf, 0, W, cull=True)
            c = Image.frombytes('RGBA', (W, W), bytes(buf))
            im.paste(c, (i * W, 0), c)
    ImageDraw.Draw(im).text((10, 8), label, font=font, fill=(255, 255, 255))
    return im
_, _m, _s2, otim = B.load(B.find('Starmon'))
def old(slot, tick):
    tr = P.posed(sm[0], sm[1], slot, (tick - 1) % length(sm, slot) + 1, sm[2])[0]
    high = min(q[1] for _, p, _, _ in tr for q in p)
    down = max(0, -335 - high)
    return [([[q[0], q[1] + down, q[2]] for q in p], uv, d) for _, p, uv, d in tr]

sname = json.load(open('content/species/243-starmon.json'))['techniques']
CLIPS=[(s_,l) for s_,l in ((0,'Idle'),(2,'Walk'),(4,'Run'),(5,'Happy'),(8,'Eat'),(9,'Sleep'),(10,'Toilet'),(13,'Refuse'),(14,'Sick'),(15,'Hungry'),(33,'Battle idle (happy clip)'),(35,'Battle move'),(40,'Hit'),(42,'Victory'),(43,'Faint'))]
for i,x in enumerate(sname): CLIPS.append((46+i,'Technique: '+x))
ff = subprocess.Popen([os.path.expanduser('~/.local/bin/ffmpeg'), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W*len(VIEWS)}x{W}',
    '-r', '20', '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '30', sys.argv[1]], stdin=subprocess.PIPE)
for slot, sl in CLIPS:
    src = {33: 5, 47: 49, 52: 50, 50: 52}.get(slot, slot)
    if src >= len(sm[0].anims.table) or sm[0].anims.table[src] is None or mm[0].anims.table[src] is None: continue
    n = length(sm, src); total = min(60, max(30, n))
    print(slot, sl, n, flush=True)
    for t in range(1, total + 1):
        fr = frame(src, t)
        out = grounded(fr, src, t) if src in (14, 35) else recentred(fr, t)
        im = row(out, tim, 'Starmon new version: ' + sl)
        ff.stdin.write(im.tobytes())
ff.stdin.close(); ff.wait()
