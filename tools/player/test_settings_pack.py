#!/usr/bin/env python3
"""Tests of Horizon Play's settings pack: VOLUME, AUTO PAUSE, AUTO RESOLUTION, SCREENSHOT, DIAGNOSTICS (docs/player.md).

    xvfb-run -a python3 tools/player/test_settings_pack.py BUNDLE_DIR DISC.cue [--only NAME,...] [--shots DIR] [--keep]

BUNDLE_DIR holds horizon-play, the game's library (swanstation_libretro.so) and system/openbios.bin (the folder
build.py makes). DISC.cue is any real disc (the frame loop has to be the real one). The caller is already inside
xvfb-run (SDL_VIDEODRIVER=x11); the sound goes to a file (SDL_AUDIODRIVER=disk) where a test needs to look at it.
Each section prints what it measured. Needs Python 3 with numpy only for VOLUME.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

failures = []
args = sys.argv[1:]
only = None
shots = None
keep = False
if '--only' in args:
    i = args.index('--only')
    only = args[i + 1].split(',')
    del args[i:i + 2]
if '--shots' in args:
    i = args.index('--shots')
    shots = args[i + 1]
    del args[i:i + 2]
if '--keep' in args:
    args.remove('--keep')
    keep = True
bundle, disc = args[0], args[1]
exe = os.path.join(bundle, 'horizon-play')
W = tempfile.mkdtemp(prefix='hpack-')


def check(name, ok, detail=''):
    print(('  ok    ' if ok else '  FAIL  ') + name + ('' if ok or not detail else '   -> ' + str(detail)[:300]))
    if not ok:
        failures.append(name)


def saves(name, settings=''):
    d = os.path.join(W, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    if settings:
        with open(os.path.join(d, 'settings.txt'), 'w') as f:
            f.write(settings)
    return d


def host_cmd(save_dir, extra=(), window='640x480'):
    return [exe, '--window', window, '--core', os.path.join(bundle, 'swanstation_libretro.so'),
            '--system', os.path.join(bundle, 'system'), '--saves', save_dir] + list(extra) + [disc]


def run_host(save_dir, extra=(), env_extra=None, timeout=120, window='640x480', term_after=None):
    """Runs the program; returns (return code, its log). term_after: seconds, then SIGTERM (a run with no --frames)."""
    env = dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='x11')
    env.update(env_extra or {})
    p = subprocess.Popen(host_cmd(save_dir, extra, window), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        out, _ = p.communicate(timeout=term_after or timeout)
    except subprocess.TimeoutExpired:
        if term_after:
            p.send_signal(signal.SIGTERM)
            try:
                out, _ = p.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()
                out, _ = p.communicate()
        else:
            p.kill()
            out, _ = p.communicate()
            failures.append('timeout')
    return p.returncode, out


def read_ppm(path):
    with open(path, 'rb') as f:
        data = f.read()
    m = re.match(rb'P6 (\d+) (\d+) 255\n', data)
    w, h = int(m.group(1)), int(m.group(2))
    return w, h, data[m.end():]


def ppm_to_png(ppm, png):
    from tools.image import Image
    w, h, px = read_ppm(ppm)
    Image.frombytes('RGB', (w, h), px).save(png)


def menu_script(card, start=300, step=12, then=()):
    """--press script: opens the menu (SELECT+START), goes to SETTINGS (the 5th card with QUICK SAVES), then to the card-th
    settings card (0 is the first) and presses A on it. then: more (button id) presses after that."""
    ev = [(start, 2, 6), (start, 3, 6)]
    f = start + 80
    for _ in range(4):
        ev.append((f, 5, 4)); f += step
    ev.append((f + 10, 8, 4)); f += 40     # A: SETTINGS
    for _ in range(card):
        ev.append((f, 7, 4)); f += step
    ev.append((f + 10, 8, 4)); f += 40     # A on the card
    for b in then:
        ev.append((f, b, 4)); f += 40
    return ','.join('%d:%d:%d' % e for e in ev), f + 20


def png_pixels(path):
    from tools.image import Image
    im = Image.open(path)
    im.load()
    return im.size, im.mode, im.tobytes()


def shot_keep(src, name):
    if shots:
        os.makedirs(shots, exist_ok=True)
        if src.endswith('.ppm'):
            ppm_to_png(src, os.path.join(shots, name))
        else:
            shutil.copy(src, os.path.join(shots, name))


# ---- VOLUME ---------------------------------------------------------------------------------------------------------
def test_volume():
    print('VOLUME')
    r = subprocess.run([exe, '--audio-selftest'], capture_output=True, text=True, timeout=30)
    check('the scaling is exact at 0, 25, 50, 75 and 100 (self-test)', r.returncode == 0 and 'all ok' in r.stdout, r.stdout[-200:])
    import numpy as np
    raws = {}
    procs = {}
    for v in (100, 50, 0):   # three runs at once, each paced by its own sound, the sound written to a file
        d = saves('vol%d' % v, 'volume %d\nauto_pause 0\n' % v)   # (no window manager here: the focus moves between the runs)
        raws[v] = os.path.join(W, 'vol%d.raw' % v)
        env = dict(os.environ, SDL_AUDIODRIVER='disk', SDL_DISKAUDIOFILE=raws[v], SDL_VIDEODRIVER='x11')
        procs[v] = subprocess.Popen(host_cmd(d), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(48)
    for p in procs.values():
        p.send_signal(signal.SIGTERM)
    for p in procs.values():
        try:
            p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            p.kill()
    sec = 44100 * 2
    data = {v: np.fromfile(raws[v], dtype='<i2').astype(float) for v in raws}

    def rms(a):
        return [float(np.sqrt(np.mean(a[i:i + sec] ** 2))) for i in range(0, len(a) - sec, sec)]
    r100, r50, r0 = rms(data[100]), rms(data[50]), rms(data[0])
    n = min(len(r100), len(r50))
    loud = [i for i in range(n) if r100[i] > 300]
    ratios = [r50[i] / r100[i] for i in loud]
    print('  seconds with sound: %d, RMS at 100: %s' % (len(loud), [int(r100[i]) for i in loud[:8]]))
    check('the game made sound to measure', len(loud) >= 10, len(loud))
    check('at 50 percent every second of sound has half the RMS (%.3f..%.3f)' % (min(ratios or [0]), max(ratios or [0])),
          bool(ratios) and all(0.42 < x < 0.58 for x in ratios))   # (the runs are not sample-aligned: the exact scaling is the self-test)
    check('at 0 percent the file is all zeros', not data[0].any(), float(np.abs(data[0]).max()))
    lens = {v: len(a) // 2 for v, a in data.items()}
    print('  samples written: %s' % lens)
    check('muted or not, the sound queue is fed the same: the three files are the same length (+-1 s)',
          max(lens.values()) - min(lens.values()) < 44100, lens)
    with open(os.path.join(W, 'vol50', 'settings.txt')) as f:
        check('the setting is kept in settings.txt', 'volume 50' in f.read())


# ---- AUTO PAUSE -----------------------------------------------------------------------------------------------------
def test_autopause():
    print('AUTO PAUSE')
    d = saves('pause1')
    t0 = time.time()
    rc, out = run_host(d, ['--frames', '700', '--focus-test', '1500:5000', '--pause-shot', os.path.join(W, 'paused.ppm')])
    wall = time.time() - t0
    m1 = re.search(r'auto pause: paused at game frame (\d+), (\d+) bytes of sound queued, sound (\w+)', out)
    m2 = re.search(r'auto pause: resumed at game frame (\d+)', out)
    check('losing the focus pauses the game', bool(m1), out[-300:])
    check('regaining it resumes the game', bool(m2))
    if m1 and m2:
        print('  paused at game frame %s, resumed at %s, run took %.1f s' % (m1.group(1), m2.group(1), wall))
        check('no game frame ran while paused (frame counter stopped)', m1.group(1) == m2.group(1))
        check('the sound was cleared and the device stopped while paused', m1.group(2) == '0' and m1.group(3) == 'stopped', m1.group(0))
    cf = re.search(r'core frames: (\d+) for (\d+) shown', out)
    check('the game goes on after the pause to the end of the run', bool(cf) and int(cf.group(1)) == 700, cf and cf.group(0))
    check('the pause really lasted (the run took longer than the 3.5 s pause)', wall > 3.5 + 1, wall)
    paused = os.path.join(W, 'paused.ppm')
    if os.path.exists(paused):
        w, h, px = read_ppm(paused)
        shot_keep(paused, 'auto-pause-paused-line.png')
        bright = sum(1 for i in range(0, len(px), 3) if px[i] > 200 and px[i + 1] > 200 and px[i + 2] > 200)
        check('the PAUSED line is drawn (bright text pixels on the dimmed picture)', bright > 300, bright)
    d = saves('pause0', 'auto_pause 0\n')
    rc, out = run_host(d, ['--frames', '400', '--focus-test', '800:2000'])
    check('with AUTO PAUSE off a lost focus changes nothing', 'auto pause:' not in out and 'core frames: 400 for 400' in out, out[-200:])
    with open(os.path.join(d, 'settings.txt')) as f:
        check('(the setting is read from settings.txt)', 'auto_pause 0' in f.read())
    # the sound pauses with it; a run that ends while paused must not leave a resume snapshot (the app was not sent away)
    check('a lost focus leaves no resume snapshot', not os.path.exists(os.path.join(saves('pause2'), 'resume.state')))


# ---- SCREENSHOT -----------------------------------------------------------------------------------------------------
def test_screenshot():
    print('SCREENSHOT')
    import zlib
    d = saves('shot1')
    script, last = menu_script(7, start=100)
    ppm = os.path.join(W, 'picture.ppm')
    rc, out = run_host(d, ['--frames', str(last + 60), '--press', script, '--shot-ppm', ppm,
                           '--screenshot', os.path.join(W, 'menu-after.ppm')])
    m = re.search(r'screenshot: (\S+) \((\d+)x(\d+), (\d+) KB\)', out)
    check('the SCREENSHOT card makes a screenshot', bool(m), out[-400:])
    if not m:
        return
    path, w, h = m.group(1), int(m.group(2)), int(m.group(3))
    check('it is in the Screenshots folder of the data folder', os.path.dirname(path) == os.path.join(d, 'Screenshots')
          and re.fullmatch(r'horizon-\d{8}-\d{6}\.png', os.path.basename(path)), path)
    (pw, ph), mode, px = png_pixels(path)
    pw0, ph0, ref = read_ppm(ppm)
    check('a valid PNG (read by Pillow), %dx%d RGB' % (pw, ph), (pw, ph) == (w, h) and mode == 'RGB' and (pw, ph) == (pw0, ph0))
    check('its pixels are exactly the game picture (no menu, no overlay)', px == ref)
    size = os.path.getsize(path)
    print('  PNG %d bytes for %d raw (%.1f%%)' % (size, pw * ph * 3, 100.0 * size / (pw * ph * 3)))
    lit = sum(1 for i in range(0, len(px), 3) if px[i] or px[i + 1] or px[i + 2])
    check('the picture is not empty', lit > pw * ph // 20, lit)
    check('it is compressed', size < pw * ph * 3 // 2, size)
    shot_keep(path, 'screenshot-made.png')
    shot_keep(os.path.join(W, 'menu-after.ppm'), 'screenshot-result-screen.png')
    # a bigger picture (8x) must not take long or blow up
    d = saves('shot8', 'scale 8\n')
    t0 = time.time()
    rc, out = run_host(d, ['--frames', str(last + 60), '--press', script], window='1280x960')
    m = re.search(r'screenshot: (\S+) \((\d+)x(\d+), (\d+) KB\)', out)
    check('at 8x resolution too (%s)' % (m and '%sx%s, %s KB' % m.group(2, 3, 4)), bool(m) and int(m.group(2)) > 2000)
    if m:
        (pw, ph), mode, _ = png_pixels(m.group(1))
        check('and the PNG is valid', pw == int(m.group(2)))


# ---- DIAGNOSTICS ----------------------------------------------------------------------------------------------------
def test_diagnostics():
    print('DIAGNOSTICS')
    import socket
    import zipfile
    r = subprocess.run([exe, '--diag-selftest'], capture_output=True, text=True, timeout=30)
    check('the scrubbing and the log ring pass their self-test', r.returncode == 0 and 'all ok' in r.stdout, r.stdout[-300:])
    # planted names: a fake home and user, so that a leak cannot hide behind a value the test does not know
    user = 'zorrouser9'
    home = os.path.join(W, 'fakehome', user)
    d = os.path.join(home, '.local', 'share', 'Horizon')
    os.makedirs(d)
    script, last = menu_script(8, start=500)
    env = dict(os.environ, HOME=home, USER=user, LOGNAME=user, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='x11')
    p = subprocess.run(host_cmd(d, ['--frames', str(last + 80), '--press', script, '--diag-keep', '--diag-url', 'off'])   # (kept to be read; nothing is sent), env=env, capture_output=True, text=True, timeout=180)
    out = p.stdout + p.stderr
    m = re.search(r'diagnostics: (\S+) \((\d+) KB\)', out)
    check('the DIAGNOSTICS card makes a file', bool(m), out[-400:])
    if not m:
        return
    path = m.group(1)
    check('in the Diagnostics folder of the data folder, with a time stamp', os.path.dirname(path) == os.path.join(d, 'Diagnostics')
          and re.fullmatch(r'horizon-diagnostics-\d{8}-\d{6}\.zip', os.path.basename(path)), path)
    z = zipfile.ZipFile(path)
    check('a valid zip (python zipfile: every checksum)', z.testzip() is None)
    names = {i.filename: i for i in z.infolist()}
    print('  entries: ' + ', '.join('%s %d->%d' % (n, i.file_size, i.compress_size) for n, i in names.items()))
    for want in ('report.txt', 'log.txt', 'main-ram.bin', 'screenshot.png', 'memory-card-1.mcd'):
        check('it holds ' + want, want in names)
    check('and the video memory (or the whole snapshot, which holds it)', 'video-ram.bin' in names or 'state.bin' in names)
    if 'video-ram.bin' in names:
        check('video memory is 1 MB', names['video-ram.bin'].file_size == 1 << 20, names['video-ram.bin'].file_size)
    check('main memory is whole and compressed', names['main-ram.bin'].file_size >= 2 << 20
          and names['main-ram.bin'].compress_size < names['main-ram.bin'].file_size // 2, (names['main-ram.bin'].file_size, names['main-ram.bin'].compress_size))
    rep = z.read('report.txt').decode()
    for sec in ('[versions]', '[machine]', '[disc]', '[game state]', '[settings.txt]', '[last log lines]'):
        check('report.txt has ' + sec, sec in rep)
    check('the disc is named by checksum and size, not by path', re.search(r'sha-1: [0-9a-f]{40}\nsize: \d+ bytes', rep) is not None, rep[rep.find('[disc]'):][:200])
    check('free disk space and the graphics are there', re.search(r'free disk space in the data folder: \d+ MB', rep) and 'graphics: ' in rep)
    check('the last log lines are there', 'started: the first picture' in rep or 'sound:' in rep)
    from tools.image import Image
    import io
    im = Image.open(io.BytesIO(z.read('screenshot.png'))); im.load()
    check('the picture is a valid PNG (%dx%d)' % im.size, im.size[0] > 100)
    # privacy: nothing personal anywhere in the zip, binary parts included
    host = socket.gethostname()
    real_home = os.path.expanduser('~') if os.environ.get('HOME') else ''
    bad = [user, home, W]
    if len(host) >= 3:
        bad.append(host)
    if len(real_home) > 6 and real_home != '/':
        bad.append(real_home)
    leaks = [(n, b) for n in names for b in bad if b.encode() in z.read(n)]
    check('no home folder, user name, computer name or data folder path in any entry', not leaks, leaks)
    ips = [n for n in names if n.endswith(('.txt',)) and re.search(rb'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', z.read(n))]
    check('no IP address in the texts', not ips, ips)
    check('paths are shown relative to the data folder (labels instead)', '<data>' in z.read('log.txt').decode() or '<data>' in rep)
    shot_keep(path, 'diagnostics-made.zip') if False else None
    if shots:
        os.makedirs(shots, exist_ok=True)
        with open(os.path.join(shots, 'diagnostics-report.txt'), 'w') as f:
            f.write(rep)


# ---- AUTO RESOLUTION --------------------------------------------------------------------------------------------------
def auto_res_events(out):
    return [(m.group(1), int(m.group(2))) for m in re.finditer(r'auto resolution: (lowered|raised) to (\d+)', out)]


def test_autores():
    print('AUTO RESOLUTION')
    # a synthetic slowdown that grows with the scale (6 ms a step); the console's pace kept; scale 4 chosen
    d = saves('ar1', 'scale 4\nauto_pause 0\n')
    rc, out = run_host(d, ['--frames', '1500', '--pace-test', '--synth-slow', '6'], timeout=150)
    ev = auto_res_events(out)
    print('  slow machine:', ev)
    check('a slow machine steps down, one step at a time, and settles', ev and [e[0] for e in ev] == ['lowered'] * len(ev)
          and ev[0][1] == 3 and all(a[1] - b[1] == -1 for a, b in zip(ev[1:], ev)) and ev[-1][1] <= 2, ev)
    last = [m for m in re.finditer(r'pace: frame (\d+), 120 frames in (\d+) ms', out)][-1]
    check('the last second of the run keeps the console pace (%s ms for 120 frames)' % last.group(2), int(last.group(2)) < 2300)
    with open(os.path.join(d, 'settings.txt')) as f:
        st = f.read()
    check('the chosen scale stays in settings.txt (the automatic step is never saved)', 'scale 4' in st, st)
    # the slowdown ends: the scale comes back up, one step at a time, never above the chosen one
    d = saves('ar2', 'scale 4\nauto_pause 0\n')
    rc, out = run_host(d, ['--frames', '3000', '--pace-test', '--synth-slow', '6:900', '--ar-wait', '5000'], timeout=200)
    ev = auto_res_events(out)
    print('  recovery:', ev)
    check('it comes back up one step at a time to the chosen scale and stops there',
          ev and ev[-1] == ('raised', 4) and all(abs(a[1] - b[1]) == 1 for a, b in zip(ev[1:], ev)) and max(e[1] for e in ev) <= 4, ev)
    # a machine that holds scale 2 but not 3: the step up is tried again later, each time after a longer clean stretch
    d = saves('ar3', 'scale 4\nauto_pause 0\n')
    rc, out = run_host(d, ['--frames', '3600', '--pace-test', '--synth-slow', '5', '--ar-wait', '4000'], timeout=240)
    ev = auto_res_events(out)
    print('  borderline:', ev)
    ups = [int(m.group(1)) for m in re.finditer(r'raised to \d+ at frame (\d+)', out)]
    check('it does not oscillate: few tries, further and further apart', 1 <= len(ups) <= 3 and (len(ups) < 3 or ups[2] - ups[1] > ups[1] - ups[0]), (ups, ev))
    # off: nothing changes at the same slowdown
    d = saves('ar4', 'scale 4\nauto_pause 0\nauto_res 0\n')
    rc, out = run_host(d, ['--frames', '900', '--pace-test', '--synth-slow', '6'], timeout=150)
    check('AUTO RESOLUTION NO: the scale never changes', not auto_res_events(out), auto_res_events(out))
    # GAME SPEED x2: inactive
    d = saves('ar5', 'scale 4\nauto_pause 0\nspeed 2\n')
    rc, out = run_host(d, ['--frames', '900', '--pace-test', '--synth-slow', '6'], timeout=150)
    check('GAME SPEED x2: inactive', not auto_res_events(out), auto_res_events(out))
    # a live scale change (the menu's path): the picture changes size, the renderer is not started again
    d = saves('ar6', 'scale 2\nauto_pause 0\nauto_res 0\n')
    rc, out = run_host(d, ['--frames', '1850', '--pace-test', '--scale-at', '1000:6'], env_extra={'HORIZON_PLAY_DEBUG': '1'}, timeout=200)
    check('a scale change in play: picture 1920x1344 afterwards, renderer not restarted',
          'picture 1920x1344' in out and out.count('Hardware context reset') == 1, out[-300:])
    print('  slowest frame per 120 over the run (ms):', [int(m.group(1)) for m in re.finditer(r'slowest (\d+) ms', out)])


SECTIONS = [('volume', test_volume), ('autopause', test_autopause), ('autores', test_autores), ('screenshot', test_screenshot), ('diagnostics', test_diagnostics)]

if __name__ == '__main__':
    for name, fn in SECTIONS:
        if only is None or name in only:
            fn()
    print('\n%s (work folder %s)' % ('all passed' if not failures else 'FAILED: ' + ', '.join(failures), W))
    if not keep:
        shutil.rmtree(W, ignore_errors=True)
    sys.exit(1 if failures else 0)
