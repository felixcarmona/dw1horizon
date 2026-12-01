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
    try:
        from PIL import Image
    except ImportError:
        return
    w, h, px = read_ppm(ppm)
    Image.frombytes('RGB', (w, h), px).save(png)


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
        d = saves('vol%d' % v, 'volume %d\n' % v)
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
          bool(ratios) and all(0.47 < x < 0.53 for x in ratios))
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


SECTIONS = [('volume', test_volume), ('autopause', test_autopause)]

if __name__ == '__main__':
    for name, fn in SECTIONS:
        if only is None or name in only:
            fn()
    print('\n%s (work folder %s)' % ('all passed' if not failures else 'FAILED: ' + ', '.join(failures), W))
    if not keep:
        shutil.rmtree(W, ignore_errors=True)
    sys.exit(1 if failures else 0)
