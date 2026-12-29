#!/usr/bin/env python3
"""Online battles: every allowed partner can be the opponent. The opponent's field model is loaded into the heap the
Arena fight leaves (a model of 96 KB once missed it by 256 bytes and the game stopped before the fight: no TReady, the
other player waited 60 s). Runs one real online client per pair (`online_battle.py pair --clients A`, the test host plays
the server) and requires the fight to run to its tick limit.

  online_fit.py --disc build/fit.cue --exe build/fit/exe/SLUS_010.32 --out /tmp/fit --port 41000 \
      [--screens 0 11 36 ...] [--opponents 478 124 405]

The default is the pairs that failed (5, 126 and 207 against 478 on screen 0) and the three largest field models
(478, 124, 405) as the opponent on every arena map. Takes about four minutes a pair.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
ARENAS = [0, 11, 36, 72, 90, 116, 128, 12, 79, 138]


def run(args, name, screen, home, opp, port):
    out = Path(args.out) / name
    cmd = [sys.executable, str(ROOT / 'tools/dev/playtest/online_battle.py'), 'pair', args.disc, '--exe', args.exe,
           '--out', str(out), '--screen', str(screen), '--species', '3', '--fighters', '%d/0x2e' % home,
           '%d/0x2e' % opp, '--limit', '120', '--seed', '19088743', '--clients', 'A', '--no-rand-count',
           '--port', str(port), '--timeout', '1500']
    log = subprocess.run(cmd, capture_output=True, text=True).stdout
    m = re.search(r'"ticks": (\d+)', log)
    e = re.search(r'"end": \["end (\d+) winner (\d+) reason (\d+)"\]', log)
    ok = bool(m and e and int(m.group(1)) > 0 and e.group(3) == '3')
    print('%-14s screen %3d %3d vs %3d: %s' % (name, screen, home, opp, 'ok, %s ticks' % m.group(1) if ok else 'FAILED'),
          flush=True)
    return ok


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--disc', required=True)
    p.add_argument('--exe', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--port', type=int, required=True)
    p.add_argument('--screens', type=int, nargs='*', default=ARENAS)
    p.add_argument('--opponents', type=int, nargs='*', default=[478, 124, 405])
    args = p.parse_args()
    jobs = [('home%d' % h, 0, h, 478) for h in (5, 126, 207)]
    jobs += [('opp%d-s%d' % (o, s), s, 5, o) for s in args.screens for o in args.opponents]
    bad = [j[0] for i, j in enumerate(jobs) if not run(args, j[0], j[1], j[2], j[3], args.port + i)]
    print('%d pairs, %d failed%s' % (len(jobs), len(bad), (': ' + ', '.join(bad)) if bad else ''))
    raise SystemExit(1 if bad else 0)


if __name__ == '__main__':
    main()
