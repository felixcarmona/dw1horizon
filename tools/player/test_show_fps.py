#!/usr/bin/env python3
"""SHOW FPS: the frame rate in the corner is there by default, the menu hides it, and it stays hidden (OpenBIOS, no disc).

    python3 tools/player/test_show_fps.py BUNDLE_DIR/horizon-play [--shots DIR]

Run from anywhere; on Linux under xvfb-run. The top left corner of the last frame is looked at: the counter's letters are
the only white pixels there (without a disc the picture under it is OpenBIOS's own, the same in every run).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

SELECT, START, DOWN, LEFT, RIGHT, CONFIRM, TRIANGLE = 2, 3, 5, 6, 7, 8, 9
# SETTINGS is the card before the last one; DISPLAY is its first card and SHOW FPS the last row (6th) of that
TO_ROW = [RIGHT] * 8 + [LEFT, CONFIRM, CONFIRM] + [DOWN] * 5


def run(exe, saves, shot, buttons=()):
    """Opens the menu when there are buttons to press, and presses each in turn; the last frame goes to `shot`."""
    presses, frame = [], 160
    if buttons:
        presses = ['100:%d:6' % SELECT, '100:%d:6' % START]
        for b in buttons:
            presses.append('%d:%d:4' % (frame, b))
            frame += 20
    cmd = [exe, '--no-disc', '--windowed', '--saves', saves, '--frames', str(frame + 160), '--screenshot', shot]
    if presses:
        cmd += ['--press', ','.join(presses)]
    subprocess.run(cmd, cwd=os.path.dirname(exe), check=True, timeout=120)
    with open(shot, 'rb') as f:
        return f.read()


def corner(ppm):
    """The bytes of the corner the counter is drawn in."""
    m = re.match(rb'P6\s(\d+)\s(\d+)\s255\n', ppm)
    w, h = int(m.group(1)), int(m.group(2))
    cw, ch = w // 8, h // 18
    return b''.join(ppm[m.end() + y * w * 3:m.end() + y * w * 3 + cw * 3] for y in range(ch))


def setting(saves):
    with open(os.path.join(saves, 'settings.txt')) as f:
        return re.findall(r'^show_fps (\d)$', f.read(), re.M)


def main():
    exe = os.path.abspath(sys.argv[1])
    shots = os.path.abspath(sys.argv[sys.argv.index('--shots') + 1]) if '--shots' in sys.argv else None
    with tempfile.TemporaryDirectory() as work:
        saves = os.path.join(work, 'saves')
        os.makedirs(saves)
        with open(os.path.join(saves, 'settings.txt'), 'w') as f:
            f.write('language en\nauto_pause 0\n')   # a settings file from before the option
        def shot(name): return os.path.join(work, name + '.ppm')
        default = run(exe, saves, shot('1-default'))
        run(exe, saves, shot('2-menu'), TO_ROW + [CONFIRM])
        assert setting(saves) == ['0'], 'the row did not switch SHOW FPS off: %s' % setting(saves)
        hidden = run(exe, saves, shot('3-hidden'))
        run(exe, saves, shot('4-menu-again'), TO_ROW + [CONFIRM])
        assert setting(saves) == ['1'], 'the row did not switch SHOW FPS on again: %s' % setting(saves)
        again = run(exe, saves, shot('5-again'))
        if shots:
            shutil.copytree(work, shots, dirs_exist_ok=True, ignore=shutil.ignore_patterns('saves'))
    white = [sum(1 for b in corner(p) if b > 200) for p in (default, hidden, again)]
    print('white in the corner: default %d, off %d, on again %d' % tuple(white))
    assert white[0] > 30, 'the counter is not there by default'
    assert white[1] == 0, 'the counter is still there with SHOW FPS off'
    assert white[2] > 30, 'the counter did not come back'
    print('SHOW FPS: ok')


if __name__ == '__main__':
    main()
