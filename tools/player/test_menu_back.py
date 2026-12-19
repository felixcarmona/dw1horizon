#!/usr/bin/env python3
"""The back button leads from SETTINGS to the main menu (OpenBIOS, no disc).

    python3 tools/player/test_menu_back.py BUNDLE_DIR/horizon-play

Run from anywhere; on Linux under xvfb-run. Two runs end on the main menu with SETTINGS lit: one only moves the focus
there, the other opens SETTINGS and presses Triangle (the same menu_back as the arrow and Escape). Their pictures
must be the same. A third run stays in SETTINGS, so that the comparison is shown to tell the two screens apart.
"""
import os
import subprocess
import sys
import tempfile

SELECT, START, LEFT, RIGHT, CONFIRM, TRIANGLE = 2, 3, 6, 7, 8, 9


def picture(exe, work, name, buttons):
    """The menu is opened, then each button is pressed in turn; returns the last frame."""
    presses = ['100:%d:6' % SELECT, '100:%d:6' % START]
    frame = 160
    for b in buttons:
        presses.append('%d:%d:4' % (frame, b))
        frame += 20
    saves = os.path.join(work, name)
    os.makedirs(saves)
    with open(os.path.join(saves, 'settings.txt'), 'w') as f:
        f.write('language en\nauto_pause 0\n')
    shot = os.path.join(work, name + '.ppm')
    subprocess.run([exe, '--no-disc', '--windowed', '--saves', saves, '--frames', str(frame + 40),
                    '--press', ','.join(presses), '--screenshot', shot],
                   cwd=os.path.dirname(exe), check=True, timeout=120)
    with open(shot, 'rb') as f:
        return f.read()


def main():
    exe = os.path.abspath(sys.argv[1])
    # the card before the last one (RESTART) is SETTINGS, however many cards the main menu has
    to_settings = [RIGHT] * 8 + [LEFT]
    with tempfile.TemporaryDirectory() as work:
        lit = picture(exe, work, 'lit', to_settings)
        inside = picture(exe, work, 'inside', to_settings + [CONFIRM])
        back = picture(exe, work, 'back', to_settings + [CONFIRM, TRIANGLE])
    assert inside != lit, 'SETTINGS did not open'
    assert back == lit, 'back from SETTINGS does not lead to the main menu'
    print('back from SETTINGS: ok')


if __name__ == '__main__':
    main()
