#!/usr/bin/env python3
"""DuckStation (accurate CD timing) version of camera_walk_up.py: one row per logic tick.

python3 tools/dev/playtest/camera_walk_up_ds.py DISC.cue --exe EXE --card CARD.mcd --out build/camwalk-ds \
    --case 0:2 --case 204:0 [--oc 250] [--early] [--ticks 200] [--port 39731 --display :151]

Runs a private copy of the emulator (no shared settings or card change), 2 MB, CD read and seek speedup off.
Continues the card, keeps a DuckStation state of the field, and for every SCREEN:EXIT restarts from that state,
warps, holds UP (from the warp with --early, else from the first tick with control) and stops at every
tickCameraFollowPlayer through the GDB stub, so each row is one logic tick of emulated time.
"""
import argparse
import json
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev import duckstation as ds  # noqa: E402
from tools.dev.playtest.inline_duckstation import Duck  # noqa: E402
from tools.langpatch import elf_symbols  # noqa: E402

COLS = ('tick vsync screen tstate paused gstate pad cx cy wx wy debtx debty shiftx shifty tx tz '
        'camcount pref hits waits misses inflight hold cold fq').split()


def summarize(rows):
    rows = [r for r in rows if r['ctl']]
    if not rows:
        return {}
    debt = [abs(r['debtx']) + abs(r['debty']) for r in rows]
    longest = cur = 0
    for d in debt:
        cur = cur + 1 if d else 0
        longest = max(longest, cur)
    held = [r for r, d in zip(rows, debt) if d]
    return dict(ticks=len(rows), vsyncs=rows[-1]['vsync'] - rows[0]['vsync'], max_debt=max(debt),
                max_debt_tick=debt.index(max(debt)), held_ticks=len(held), longest_held_ticks=longest,
                held_with_queue=sum(1 for r in held if r['fq'] != '-'),
                held_reading=sum(1 for r in held if r['inflight'] >= 0),
                cy=[rows[0]['cy'], rows[-1]['cy']], tz=[rows[0]['tz'], rows[-1]['tz']],
                waits=rows[-1]['waits'] - rows[0]['waits'], misses=rows[-1]['misses'] - rows[0]['misses'])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('disc')
    ap.add_argument('--exe', required=True)
    ap.add_argument('--card', required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--case', action='append', required=True)
    ap.add_argument('--oc', type=int, default=100)
    ap.add_argument('--early', action='store_true')
    ap.add_argument('--ticks', type=int, default=200)
    ap.add_argument('--repeat', type=int, default=1)
    ap.add_argument('--port', type=int, default=39731)
    ap.add_argument('--display', default=':151')
    ap.add_argument('--tag', default='')
    ap.add_argument('--shot-at', type=int, default=60)
    ap.add_argument('--all', action='store_true', help='log every tick before control too')
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    private = out / 'duck'
    private.mkdir(exist_ok=True)
    tree = private / 'squashfs-root'
    if not tree.exists():
        shutil.copytree(ROOT / '.tools/duckstation/squashfs-root', tree, symlinks=True)
    ds.D = str(private); ds.BIN = str(tree / 'usr/bin'); ds.INI = str(Path(ds.BIN) / 'settings.ini')
    ds.RUN = str(private / 'run.json'); ds.MAP = str(Path(a.exe + '.elf.map').resolve())
    ds.DISPLAY = a.display; ds.ENV['DISPLAY'] = a.display; ds.GDB_PORT = a.port
    table = {name: row[0] for name, row in elf_symbols(a.exe + '.elf').items()}
    ds.sym = lambda name: table[name.split('+')[0]] + (int(name.split('+')[1], 0) if '+' in name else 0)
    ds.wide_ids = lambda: True
    for sec, k, v in (('Console', 'Enable8MBRAM', 'false'), ('MemoryCards', 'Card1Type', 'Shared'),
                      ('MemoryCards', 'Card2Type', 'None'), ('CDROM', 'ReadSpeedup', '1'),
                      ('CDROM', 'SeekSpeedup', '1'), ('Main', 'EmulationSpeed', '1')):
        ds.setini(sec, k, v)
    card = out / 'card.mcd'
    shutil.copyfile(a.card, card)
    ds.setini('MemoryCards', 'Card1Path', str(card))
    e = Duck(table)
    A = table
    state = out / f'field{a.tag}.sav'
    results = []
    try:
        ds.main(['start', str(Path(a.disc).resolve()), '--oc', str(a.oc)])
        assert e.continue_game() == 0
        time.sleep(2)
        saves = Path(ds.BIN) / 'savestates'
        before = set(saves.glob('*.sav')) if saves.exists() else set()
        ds.main(['savestate'])
        new = max(saves.glob('*.sav'), key=lambda p: p.stat().st_mtime)
        shutil.copyfile(new, state)
        ds.main(['stop'])
        species = None
        for case in a.case:
            screen, ex = map(int, case.split(':'))
            for rep in range(a.repeat):
                ds.main(['start', str(Path(a.disc).resolve()), '--oc', str(a.oc), '--state', str(state)])
                time.sleep(4)
                w = ds.window(); ds.focus(w)
                g = ds.GDB(); g.s.settimeout(120); g.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                rd = lambda s, n: g.read(A[s] if isinstance(s, str) else s, n)
                u = lambda s, f: struct.unpack('<' + f, rd(s, struct.calcsize(f)))[0]
                species = u('PARTNER_ENTITY', 'I')
                g.write(A['TAMER_SUB_STATE'], b'\0')
                g.write(A['TARGET_MAP'], struct.pack('<h', screen))
                g.write(A['CURRENT_EXIT'], bytes([ex]))
                g.write(A['TAMER_STATE'], b'\5')
                held = False
                if a.early:
                    subprocess.run(['xdotool', 'keydown', 'Up'], env=ds.ENV); held = True
                assert g.cmd('Z0,%x,4' % A['tickCameraFollowPlayer']) == 'OK'
                rows, ctl_ticks, total, shot = [], 0, 0, 0
                md = A['MAP_TILE_DATA']
                st = A['MOD_TFS_STATS']
                try:
                    while ctl_ticks < a.ticks and total < a.ticks + 3000:
                        g.cmd('c')
                        total += 1
                        scr = u('CURRENT_SCREEN', 'h'); ts = u('TAMER_STATE', 'b'); sp = u('IS_SCRIPT_PAUSED', 'i')
                        gs = u('GAME_STATE', 'h')
                        ctl = scr == screen and ts == 0 and sp == 1 and gs == 0
                        if ctl and not held:
                            subprocess.run(['xdotool', 'keydown', 'Up'], env=ds.ENV); held = True
                        if ctl or ctl_ticks:
                            ctl_ticks += 1
                        if not (ctl or ctl_ticks or a.all) and total % 10:
                            continue
                        cx, cy, ww, hh = struct.unpack('<hhbb', rd(md + 0x1bb4, 6))
                        tp = struct.unpack('<I', rd(A['TAMER_ENTITY'] + 4, 4))[0]
                        tx, _, tz = struct.unpack('<3i', rd(tp + 0x78, 12)) if 0x80000000 <= tp < 0x80200000 else (0, 0, 0)
                        stats = struct.unpack('<5i', rd(st, 20))
                        head = u('FILE_READ_QUEUE_HEAD', 'I')
                        fq = '-'
                        if 0x80000000 <= head < 0x80200000:
                            raw = rd(head + 28, 14)
                            fq = raw[1:].split(b'\0')[0].decode('ascii', 'replace').replace(' ', '') + '/' + str(raw[0])
                        r = dict(tick=total, vsync=u('Vcount', 'I') if 'Vcount' in A else 0, screen=scr, tstate=ts,
                                 paused=sp, gstate=gs, pad=u('POLLED_INPUT', 'H'), cx=cx, cy=cy,
                                 wx=u('MAP_TILE_X', 'b'), wy=u('MAP_TILE_Y', 'b'),
                                 debtx=u('modCamDebtX', 'h'), debty=u('modCamDebtY', 'h'),
                                 shiftx=u('MOD_CAM_SHIFT', 'h'), shifty=struct.unpack('<h', rd(A['MOD_CAM_SHIFT'] + 2, 2))[0],
                                 tx=tx, tz=tz, camcount=u('TFS_CAMERA_COUNT', 'i'), pref=stats[1], hits=stats[2],
                                 waits=stats[3], misses=stats[4], inflight=u('TFS_INFLIGHT', 'i'),
                                 hold=u('TFS_HOLD', 'b'), cold=u('MOD_COLD_PENDING', 'I'), fq=fq, ctl=bool(ctl_ticks))
                        rows.append(r)
                        if ctl_ticks and not shot and abs(r['debtx']) + abs(r['debty']) >= a.shot_at:
                            shot = total
                            ds.main(['shot', str(out / f'{a.tag}s{species}-oc{a.oc}-{screen}-{ex}-r{rep}-debt.png')])
                        if ctl_ticks and (scr != screen or ts != 0):
                            break
                finally:
                    subprocess.run(['xdotool', 'keyup', 'Up'], env=ds.ENV)
                    g.cmd('z0,%x,4' % A['tickCameraFollowPlayer'])
                    g.close()
                tag = f'{a.tag}s{species}-oc{a.oc}-{screen}-{ex}-r{rep}{"-early" if a.early else ""}'
                with open(out / f'{tag}.tsv', 'w') as f:
                    f.write('\t'.join(COLS + ['ctl']) + '\n')
                    for r in rows:
                        f.write('\t'.join(str(r[c]) for c in COLS + ['ctl']) + '\n')
                s = summarize(rows)
                s.update(shot=shot, tag=tag, species=species, screen=screen, exit=ex, oc=a.oc, early=a.early, rep=rep)
                results.append(s)
                print(json.dumps(s), flush=True)
                ds.main(['stop'])
    finally:
        ds.main(['stop'])
        with open(out / f'summary{a.tag}.json', 'a') as f:
            f.write(json.dumps(results, indent=1) + '\n')


if __name__ == '__main__':
    main()
