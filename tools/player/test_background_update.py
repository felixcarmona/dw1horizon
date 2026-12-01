#!/usr/bin/env python3
"""Tests of the player's background pre-download (AUTO UPDATE; tools/player/update_desktop.c, docs/player.md).

    xvfb-run -a python3 tools/player/test_background_update.py BUNDLE_DIR DISC.bin [--keep WORKDIR] [--shots DIR]

BUNDLE_DIR holds horizon-play, the core (swanstation_libretro.so) and system/openbios.bin (the folder build.py makes).
DISC.bin is any real disc (it is copied; it has to run in the core, so that the frame loop is the real one); the
"releases" are made from it: the same disc with sectors changed, patches made by `zstd --patch-from`, and a program
archive of random bytes. A small HTTP server (loopback, with Range, logging every request) stands in for GitHub, and
the program is started with `--update-test DIR --update-test-url URL`. Needs `zstd`, `xdotool` and `scrot` (for the
keys and the screenshots).

It shows: (1) with AUTO UPDATE on the files appear in the staging folder while the game runs, and the frame loop keeps
its pace (windows of 120 frames, with and without the download); (2) accepting UPDATE READY applies with zero requests
to the server; (3) a corrupt file and a half file are downloaded again; (4) a newer release found mid-download starts
the plan again and removes the old plan's files; (5) AUTO UPDATE NO downloads nothing until UPDATE is accepted;
(6) the setting persists in settings.txt.
"""
import hashlib
import http.server
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

SECTOR = 2352


def sha(path, algo):
    h = hashlib.new(algo)
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, root):
        self.root, self.log, self.throttle, self.lock = root, [], 0.0, threading.Lock()
        super().__init__(('127.0.0.1', 0), Handler)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        name = os.path.basename(self.path.split('?')[0])
        path = os.path.join(self.server.root, name)
        with self.server.lock:
            self.server.log.append((time.time(), name, self.headers.get('Range')))
        if not os.path.isfile(path):
            self.send_error(404)
            return
        size = os.path.getsize(path)
        start, code = 0, 200
        m = re.match(r'bytes=(\d+)-', self.headers.get('Range') or '')
        if m:
            start, code = int(m.group(1)), 206
            if start >= size:
                self.send_error(416)
                return
        self.send_response(code)
        self.send_header('Content-Length', str(size - start))
        if code == 206:
            self.send_header('Content-Range', f'bytes {start}-{size - 1}/{size}')
        self.end_headers()
        try:
            with open(path, 'rb') as f:
                f.seek(start)
                while True:
                    b = f.read(256 << 10)
                    if not b:
                        break
                    self.wfile.write(b)
                    if self.server.throttle:
                        time.sleep(self.server.throttle)
        except (BrokenPipeError, ConnectionResetError):
            pass


def zstd_patch(old, new, out):
    subprocess.run(['zstd', '-q', '-3', '--long=31', '-f', f'--patch-from={old}', new, '-o', out], check=True)


def change(src, dst, seed, first, count):
    """dst: src with `count` sectors from sector `first` replaced by (reproducible) other bytes."""
    shutil.copy(src, dst)
    with open(dst, 'r+b') as f:
        f.seek(first * SECTOR)
        for i in range(count):
            f.write((hashlib.sha256(b'%d:%d' % (seed, i)).digest() * 74)[:SECTOR])


def make_archive(path, label, size):
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'Horizon Play'))
    with open(os.path.join(d, 'Horizon Play', 'horizon-play'), 'wb') as f:
        f.write(b'program ' + label.encode())
    with open(os.path.join(d, 'Horizon Play', 'blob.bin'), 'wb') as f:
        f.write(os.urandom(size))
    with tarfile.open(path, 'w:gz', compresslevel=1) as t:
        t.add(os.path.join(d, 'Horizon Play'), arcname='Horizon Play')
    shutil.rmtree(d)


def manifest(path, latest, edges, player):
    lines = ['horizon-update 1', f'latest {latest}']
    lines += ['edge ' + ' '.join(map(str, e)) for e in edges]
    lines.append('player linux ' + ' '.join(map(str, player)))
    with open(path, 'w', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


class Run:
    """The program under xvfb (the caller is already inside xvfb-run), its log collected on a thread."""

    def __init__(self, exe, args, env):
        self.p = subprocess.Popen([exe] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        self.lines, self.t0 = [], time.time()
        self.th = threading.Thread(target=self.read, daemon=True)
        self.th.start()

    def read(self):
        for l in self.p.stdout:
            self.lines.append((time.time(), l.rstrip()))

    def wait_for(self, pat, timeout=120, after=0):
        end = time.time() + timeout
        while time.time() < end:
            for i, (t, l) in enumerate(self.lines):
                if i >= after and re.search(pat, l):
                    return i
            if self.p.poll() is not None and not any(re.search(pat, l) for _, l in self.lines[after:]):
                time.sleep(0.2)
                if self.p.poll() is not None:
                    return None
            time.sleep(0.1)
        return None

    def text(self):
        return '\n'.join(l for _, l in self.lines)

    def stop(self):
        if self.p.poll() is None:
            self.p.send_signal(signal.SIGTERM)
            try:
                self.p.wait(10)
            except subprocess.TimeoutExpired:
                self.p.kill()
        self.th.join(5)


def paces(run):
    out = []
    for _, l in run.lines:
        m = re.search(r'pace: frame (\d+), 120 frames in (\d+) ms, slowest (\d+) ms', l)
        if m:
            out.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    keep = sys.argv[sys.argv.index('--keep') + 1] if '--keep' in sys.argv else None
    shots = sys.argv[sys.argv.index('--shots') + 1] if '--shots' in sys.argv else None
    if keep:
        args.remove(keep)
    if shots:
        args.remove(shots)
    if len(args) != 2 or not all(shutil.which(x) for x in ('zstd', 'xdotool', 'scrot')):
        sys.exit(__doc__)
    bundle, disc0 = os.path.abspath(args[0]), os.path.abspath(args[1])
    exe = os.path.join(bundle, 'horizon-play')
    W = os.path.abspath(keep) if keep else tempfile.mkdtemp(prefix='bgupd-')
    os.makedirs(W, exist_ok=True)
    failures = []

    def check(name, cond, detail=''):
        print(('ok   ' if cond else 'FAIL ') + name + (('  ' + str(detail).strip().replace('\n', ' | ')[:400]) if detail and not cond else ''), flush=True)
        if not cond:
            failures.append(name)

    rel = os.path.join(W, 'rel')
    os.makedirs(rel, exist_ok=True)
    # the releases: disc 0 (the real one) -> 1 (0.0.2) -> 2 (0.0.3)
    d1, d2 = os.path.join(W, 'd1.bin'), os.path.join(W, 'd2.bin')
    if not os.path.exists(os.path.join(rel, 'p01.zst')):
        change(disc0, d1, 1, 1000, 300)
        change(d1, d2, 2, 5000, 300)
        zstd_patch(disc0, d1, os.path.join(rel, 'p01.zst'))
        zstd_patch(d1, d2, os.path.join(rel, 'p12.zst'))
        make_archive(os.path.join(rel, 'program-a.tar.gz'), 'A', 16 << 20)
        make_archive(os.path.join(rel, 'program-b.tar.gz'), 'B', 16 << 20)
    s0, s1, s2 = (sha(p, 'sha1') for p in (disc0, d1, d2))
    sz = lambda n: os.path.getsize(os.path.join(rel, n))
    h = lambda n: sha(os.path.join(rel, n), 'sha256')
    e01 = (s0, s1, '0.0.2', 'p01.zst', sz('p01.zst'), h('p01.zst'), 'v0.0.2')
    e12 = (s1, s2, '0.0.3', 'p12.zst', sz('p12.zst'), h('p12.zst'), 'v0.0.3')
    man_a = lambda: manifest(os.path.join(rel, 'horizon-update.txt'), '0.0.2', [e01],
                             ('program-a.tar.gz', sz('program-a.tar.gz'), h('program-a.tar.gz')))
    man_b = lambda: manifest(os.path.join(rel, 'horizon-update.txt'), '0.0.3', [e01, e12],
                             ('program-b.tar.gz', sz('program-b.tar.gz'), h('program-b.tar.gz')))

    srv = Server(rel)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{srv.server_address[1]}'
    env = dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='x11')

    def fresh(name, auto):
        """a new install folder with the real disc, and its saves with AUTO UPDATE as given"""
        d = os.path.join(W, name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(os.path.join(d, 'saves'))
        os.makedirs(os.path.join(d, 'system'))
        shutil.copy(os.path.join(bundle, 'system', 'openbios.bin'), os.path.join(d, 'system'))
        shutil.copy(disc0, os.path.join(d, 'Disc.bin'))
        with open(os.path.join(d, 'Disc.cue'), 'w') as f:
            f.write('FILE "Disc.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')
        with open(os.path.join(d, 'saves', 'settings.txt'), 'w') as f:
            f.write(f'auto_update {auto}\n')
            f.write('auto_pause 0\n')   # a bare X server has no window manager: the focus moves about, and a paused game takes no keys
        return d

    def start(d, extra=(), frames=None):
        a = ['--window', '320x240', '--core', os.path.join(bundle, 'swanstation_libretro.so'), '--system', os.path.join(d, 'system'),
             '--saves', os.path.join(d, 'saves'), '--update-test', rel, '--update-test-url', url, '--check-every', '1']
        if frames:
            a += ['--frames', str(frames)]
        return Run(exe, a + list(extra) + [os.path.join(d, 'Disc.cue')], env)

    def work(d):
        return os.path.join(d, '.horizon-update')

    def key(*k):
        subprocess.run(['xdotool', 'key', '--clearmodifiers'] + list(k), check=False)
        time.sleep(0.3)

    def shot(name):
        if shots:
            os.makedirs(shots, exist_ok=True)
            subprocess.run(['scrot', '-o', os.path.join(shots, name)], check=False)

    def focus():
        for _ in range(50):
            r = subprocess.run(['xdotool', 'search', '--onlyvisible', '--name', ''], capture_output=True, text=True, timeout=10)
            ids = r.stdout.split()
            if ids:
                subprocess.run(['xdotool', 'windowfocus', ids[0]], check=False, timeout=10, capture_output=True)
                return
            time.sleep(0.2)

    # ---- (5) AUTO UPDATE NO: nothing downloads until UPDATE is accepted
    man_a()
    srv.log.clear()
    d = fresh('no', 0)
    r = start(d)
    time.sleep(8)
    focus()
    check('(5) AUTO UPDATE NO: the notice shows and nothing is downloaded', r.wait_for('a newer release: v0.0.2', 5) is not None
          and not srv.log and not os.path.exists(work(d)), (srv.log, os.listdir(d)))
    shot('1-notice-auto-update-no.png')
    n = len(r.lines)
    key('Return')   # UPDATE (the first card)
    ok = r.wait_for(r'update: fetch horizon-update.txt', 20, n) is not None
    time.sleep(8)
    check('(5) accepting then downloads (manifest, patch, program) and applies', ok and {x[1] for x in srv.log} >= {'horizon-update.txt', 'p01.zst', 'program-a.tar.gz'}
          and sha(os.path.join(d, 'Disc.bin'), 'sha1') == s1, ([x[1] for x in srv.log], r.text()[-500:]))
    r.stop()

    # ---- (1) pace with and without the background download, and the files appearing while the game runs
    man_a()
    paces_by = {}
    for label, auto in (('without', 0), ('with', 1)):
        srv.log.clear()
        srv.throttle = 0.05 if auto else 0   # 16 MB in 256 KB blocks: seconds of download
        d = fresh('pace-' + label, auto)
        r = start(d, frames=14000)
        focus()
        r.wait_for('a newer release', 60)
        time.sleep(0.5)
        key('Escape')   # the notice closes and the game runs (the pace is logged by the game's own loop)
        seen = set()
        while r.p.poll() is None:
            if os.path.isdir(work(d)):
                seen |= {f for f in os.listdir(work(d))}
            time.sleep(0.05)
        r.th.join(5)
        paces_by[label] = paces(r)
        if auto:
            names = ' '.join(sorted(seen))
            check('(1) files appear in staging while the game runs', 'p01.zst' in names and 'program-a.tar.gz' in names
                  and any('pace:' in l for _, l in r.lines), names)
            t_ready = next((t for t, l in r.lines if 'background download ready' in l), None)
            t_pace = [t for t, l in r.lines if 'pace:' in l]
            check('(1) the download finished before the run ended (log: ready)', t_ready is not None, r.text()[-300:])
            during = [p for (t, l), p in zip([(t, l) for t, l in r.lines if 'pace:' in l], paces_by[label]) if t_ready and t < t_ready]
            paces_by['during'] = during
    def stat(ps):
        if not ps:
            return 0, 0, 0
        return sum(p[1] for p in ps) / len(ps), max(p[1] for p in ps), max(p[2] for p in ps)
    nd = len(paces_by.get('during', []))
    wo, wi, du = stat(paces_by['without'][1:]), stat(paces_by['with'][1:]), stat(paces_by.get('during', [])[1:])
    eq = stat(paces_by['without'][1:nd])   # the same stretch of the run (the same frames) without the download
    fps = lambda ms: 120000.0 / ms if ms else 0
    print('     pace (ms per 120 frames: mean, worst window; worst single frame ms)\n'
          f'       without download: {wo[0]:.0f}, {wo[1]}, {wo[2]}  (the same first {max(nd - 1, 0)} windows: {eq[0]:.0f}, {eq[1]}, {eq[2]})\n'
          f'       with download (whole run): {wi[0]:.0f}, {wi[1]}, {wi[2]}\n'
          f'       while downloading: {du[0]:.0f}, {du[1]}, {du[2]} over {nd} windows  = {fps(du[0]):.0f} fps against {fps(eq[0]):.0f} fps', flush=True)
    check('(1) the frame loop keeps its pace while downloading (mean within 15 percent of the same frames without, no frame over 100 ms more)',
          nd > 2 and du[0] <= eq[0] * 1.15 + 5 and du[2] <= max(wo[2], eq[2]) + 100, (wo, wi, du, eq))

    # ---- (2) UPDATE READY applies with no request, (6) the setting persisted
    man_a()
    srv.log.clear()
    srv.throttle = 0
    d = fresh('ready', 1)
    r = start(d)
    focus()
    ok = r.wait_for('background download ready', 240)
    check('(2) the download becomes ready by itself', ok is not None, r.text()[-500:])
    time.sleep(1.5)
    shot('2-notice-update-ready.png')
    before = len(srv.log)
    n = len(r.lines)
    key('Return')
    time.sleep(10)
    check('(2) accepting UPDATE READY makes no request', len(srv.log) == before and before >= 3, (before, len(srv.log), [x[1] for x in srv.log]))
    check('(2) and the disc is the new one', sha(os.path.join(d, 'Disc.bin'), 'sha1') == s1, r.text()[-400:])
    check('(2) the program archive was unpacked from the staged file', not any('fetch' in l for _, l in r.lines[n:]), [l for _, l in r.lines[n:] if 'fetch' in l])
    r.stop()
    check('(6) settings.txt keeps AUTO UPDATE', 'auto_update 1' in open(os.path.join(d, 'saves', 'settings.txt')).read())

    # ---- (3) a corrupt patch and a half program archive are downloaded again; a restart reuses what is verified
    man_a()
    srv.log.clear()
    d = fresh('corrupt', 1)
    os.makedirs(work(d))
    bad = bytearray(open(os.path.join(rel, 'p01.zst'), 'rb').read())
    bad[len(bad) // 2] ^= 0x55
    open(os.path.join(work(d), 'p01.zst'), 'wb').write(bad)
    half = open(os.path.join(rel, 'program-a.tar.gz'), 'rb').read()
    open(os.path.join(work(d), 'program-a.tar.gz.part'), 'wb').write(half[:len(half) // 2])
    r = start(d)
    ok = r.wait_for('background download ready', 240)
    r.stop()
    check('(3) corrupt and half files are replaced and the download is ready', ok is not None
          and sha(os.path.join(work(d), 'p01.zst'), 'sha256') == e01[5]
          and sha(os.path.join(work(d), 'program-a.tar.gz'), 'sha256') == h('program-a.tar.gz'), r.text()[-500:])
    check('(3) the half file continued with a Range request', any(x[1] == 'program-a.tar.gz' and x[2] for x in srv.log), srv.log)
    srv.log.clear()
    r = start(d)
    ok = r.wait_for('background download ready', 240)
    time.sleep(1)
    r.stop()
    check('(3) after a restart the verified files are reused: only the manifest is asked for again', ok is not None
          and [x[1] for x in srv.log] == ['horizon-update.txt'], [x[1] for x in srv.log])

    # ---- (4) a newer release found mid-download: the plan starts again, the old plan's files go
    man_a()
    srv.log.clear()
    srv.throttle = 0.05
    d = fresh('newer', 1)
    r = start(d)
    focus()
    ok = r.wait_for('background download of v0.0.2 starts', 30)
    t_end = time.time() + 60
    while time.time() < t_end and not any(x[1] == 'program-a.tar.gz' for x in srv.log):
        time.sleep(0.1)
    time.sleep(1.5)
    shot('3-notice-downloading.png')   # the notice's status line while the program archive comes
    key('Escape')
    time.sleep(0.5)
    shot('3b-game-while-downloading.png')
    man_b()   # 0.0.3 appears (a chain of two patches and another program archive)
    srv.throttle = 0
    ok2 = r.wait_for('background download of v0.0.3 starts', 30)
    ok3 = r.wait_for('background download ready', 240, (ok2 or 0))
    time.sleep(1)
    names = sorted(os.listdir(work(d))) if os.path.isdir(work(d)) else []
    check('(4) the newer release restarts the plan', ok is not None and ok2 is not None and ok3 is not None, r.text()[-600:])
    check('(4) the old plan\'s program archive is gone, the new plan\'s files are all there',
          'program-a.tar.gz' not in names and 'program-a.tar.gz.part' not in names
          and {'p01.zst', 'p12.zst', 'program-b.tar.gz', 'horizon-update.txt'} <= set(names), names)
    r.stop()

    # ---- (6) the setting through the menu: SETTINGS -> AUTO UPDATE -> NO is kept
    man_a()
    d = fresh('menu', 1)
    r = start(d)
    focus()
    r.wait_for('a newer release', 30)
    time.sleep(2)
    key('Escape')   # the notice closes
    time.sleep(0.5)
    key('Escape')   # the menu
    time.sleep(0.5)
    key('Down', 'Down', 'Down', 'Down'); key('Return')   # SETTINGS (5th card: after RESUME, CONTROLS, MEMORY CARD, QUICK SAVES)
    time.sleep(0.5)
    shot('4-settings-with-auto-update.png')
    # the cards: resolution, aspect ratio, game speed, (touch cards only with a touch screen), AUTO UPDATE last
    key('Right', 'Right', 'Right'); key('Return')
    time.sleep(0.5)
    shot('5-auto-update-screen.png')
    key('Right'); key('Return')   # NO
    time.sleep(1)
    txt = open(os.path.join(d, 'saves', 'settings.txt')).read()
    r.stop()
    check('(6) AUTO UPDATE NO chosen in the menu is saved', 'auto_update 0' in txt, txt)
    d = os.path.join(W, 'menu')
    srv.log.clear()
    r = start(d)
    time.sleep(6)
    r.stop()
    check('(6) and after a restart it still downloads nothing', not srv.log, srv.log)

    print('\n%s (work folder %s)' % ('all passed' if not failures else 'FAILED: ' + ', '.join(failures), W))
    if not keep:
        shutil.rmtree(W, ignore_errors=True)
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
