#!/usr/bin/env python3
"""Open a diagnostics upload in Horizon Play on this computer (docs/player.md, "Screenshot and diagnostics").

    python3 tools/player/diag_load.py K7M2QX --host SERVER --player PATH/TO/horizon-play --disc DISC.cue
    python3 tools/player/diag_load.py some.zip --player PATH/TO/horizon-play --disc DISC.cue --tap

With an id the zip is copied from the server's diagnostics folder with scp (SERVER is an ssh host; --remote-dir is the
folder there, `online/diag` by default); with a file it is read where it is. The zip is unpacked to a folder of its own
(--out, `build/diag/ID` by default): `saves/` gets the upload's memory card and its settings.txt, so nothing of this
computer's own data folder is read or written, and the game starts from the upload's snapshot (`--load-state`). Online
battles and the diagnostics upload are off in that folder.

The snapshot holds the game's memory, so it only goes on well on the disc it was made on: the report's disc checksum and
player version are printed, and compared with --disc when given. Without --player the folder is only prepared. Any
other argument goes to the player as it is (--tap, --window 1148x528).

HORIZON_DIAG_HOST, HORIZON_PLAYER and HORIZON_DISC stand in for --host, --player and --disc.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile

ID = re.compile(r'[A-Z2-9]{6}')


def section(report, name):
    """the lines of report.txt's [name] section"""
    m = re.search(r'^\[' + re.escape(name) + r'\][^\n]*\n(.*?)(?=^\[|\Z)', report, re.S | re.M)
    return m.group(1).strip('\n') if m else ''


def disc_sha1(cue):
    """the checksum the report shows: of the disc's .bin"""
    path = cue
    if cue.lower().endswith('.cue'):
        with open(cue, encoding='utf-8', errors='replace') as f:
            m = re.search(r'FILE\s+"([^"]+)"', f.read())
        if m:
            path = os.path.join(os.path.dirname(cue), m.group(1))
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', help='an upload id (K7M2QX) or a diagnostics zip')
    ap.add_argument('--host', default=os.environ.get('HORIZON_DIAG_HOST'), help='the ssh host that keeps the uploads')
    ap.add_argument('--remote-dir', default='online/diag', help="the uploads' folder on that host")
    ap.add_argument('--out', help='where to unpack (build/diag/ID)')
    ap.add_argument('--player', default=os.environ.get('HORIZON_PLAYER'), help='the horizon-play program')
    ap.add_argument('--disc', default=os.environ.get('HORIZON_DISC'), help='the disc (.cue) the upload was made on')
    a, rest = ap.parse_known_args()   # what is not this tool's goes to the player

    if os.path.isfile(a.what):
        name = os.path.splitext(os.path.basename(a.what))[0]
        out = a.out or os.path.join('build', 'diag', name)
        os.makedirs(out, exist_ok=True)
        zpath = a.what
    else:
        name = a.what.upper()
        if not ID.fullmatch(name):
            sys.exit(f'{a.what}: neither a file nor an upload id')
        if not a.host:
            sys.exit('an id needs --host SERVER (or HORIZON_DIAG_HOST)')
        out = a.out or os.path.join('build', 'diag', name)
        os.makedirs(out, exist_ok=True)
        zpath = os.path.join(out, name + '.zip')
        if not os.path.isfile(zpath):
            r = subprocess.run(['scp', '-q', f'{a.host}:{a.remote_dir}/{name}.zip', zpath])
            if r.returncode != 0 or not os.path.isfile(zpath):
                sys.exit(f'{name}: not copied from {a.host}:{a.remote_dir}')

    saves = os.path.join(out, 'saves')
    shutil.rmtree(saves, ignore_errors=True)
    os.makedirs(saves)
    with zipfile.ZipFile(zpath) as z:
        names = set(z.namelist())
        report = z.read('report.txt').decode('utf-8', 'replace') if 'report.txt' in names else ''
        for n in ('report.txt', 'log.txt', 'screenshot.png', 'state.bin'):
            if n in names:
                with open(os.path.join(out, n), 'wb') as f:
                    f.write(z.read(n))
        for n in sorted(names):
            m = re.fullmatch(r'memory-card-([12])\.mcd', n)
            if m:
                with open(os.path.join(saves, f'duckstation_shared_card_{m.group(1)}.mcd'), 'wb') as f:
                    f.write(z.read(n))
    settings = section(report, 'settings.txt')
    if settings and not settings.startswith('(none'):
        with open(os.path.join(saves, 'settings.txt'), 'w', encoding='utf-8') as f:
            f.write(settings + '\n')
    with open(os.path.join(saves, 'options.txt'), 'w', encoding='utf-8') as f:
        f.write('online=off\nonline_diag=off\n')   # the upload's own options stay in report.txt

    print(f'{name}: unpacked to {out}')
    for part in ('versions', 'disc', 'game state'):
        for line in section(report, part).split('\n'):
            if line:
                print('  ' + line)
    state = os.path.join(out, 'state.bin')
    if not os.path.isfile(state):
        print('  no state.bin (the game had not started): the game starts from the memory card')
    if a.disc:
        m = re.search(r'^sha-1: ([0-9a-f]{40})', section(report, 'disc'), re.M)
        mine = disc_sha1(a.disc)
        if not m:
            print("  the report has no disc checksum: not compared with this disc")
        elif m.group(1) != mine:
            print(f'  WARNING: this disc is another build ({mine}): the snapshot may not go on well on it')
        else:
            print('  the disc is the same build')
    if not a.player:
        print('no --player: nothing started')
        return 0
    if not a.disc:
        sys.exit('--player needs --disc')
    cmd = [a.player, '--saves', saves]
    if os.path.isfile(state):
        cmd += ['--load-state', state]
    cmd += [x for x in rest if x != '--'] + [a.disc]
    return subprocess.call(cmd)


if __name__ == '__main__':
    sys.exit(main())
