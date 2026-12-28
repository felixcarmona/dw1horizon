#!/usr/bin/env python3
"""Check every setup section of a built MAPHEAD against its executable and model archive."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import membudget


ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / 'docs/data/story-heap-margins.json'
FLOOR = 128          # a screen with less free heap than this at its worst point fails: the next patch that adds a model,
                     # a script load or a string takes it below 0 and its loading never ends. The tightest screen sits
                     # just above it on a full-language build; a patch that takes it lower must give heap back first
COMFORT = 8192       # a screen with more margin than this is not tracked against the baseline
MAX_DROP = 2048      # a tight screen may lose at most this much since the baseline (the last cut's)


def margin_report(rows, baseline, floor=FLOOR, comfort=COMFORT, max_drop=MAX_DROP):
    """(lines, errors): the tight screens' margin now against the baseline, and what fails.

    A screen fails under the floor, or when it is tight (under COMFORT now) and lost more than max_drop since the
    baseline. 0.0.15 lost 19 KB of heap over 73 patches and no check said so; each patch fit, the sum was File City at
    night with 632 bytes."""
    old = {int(k): v for k, v in (baseline or {}).get('margins', {}).items()}
    lines, errors = [], []
    for r in rows:
        before = old.get(r['screen'])
        drop = None if before is None else before - r['margin']
        if r['margin'] < floor:
            errors.append(f"screen {r['screen']}: margin {r['margin']} B is under the floor of {floor} B"
                          + ('' if before is None else f' (it was {before} B at {baseline.get("tag", "the baseline")})'))
        elif r['margin'] < comfort and drop is not None and drop > max_drop:
            errors.append(f"screen {r['screen']}: margin {r['margin']} B, {drop} B less than at "
                          f"{baseline.get('tag', 'the baseline')} ({before} B): over {max_drop} B lost on a tight screen")
        if r['margin'] < comfort:
            lines.append(f"  screen {r['screen']:3}: margin {r['margin']:6} B"
                         + ('' if before is None else f' (baseline {before:6} B, {-drop:+d})'))
    return lines, errors


def add_arguments(ap):
    ap.add_argument('maphead')
    ap.add_argument('--map', required=True)
    ap.add_argument('--archive', required=True)
    ap.add_argument('--facts', required=True)
    ap.add_argument('--json', help='write every screen budget')
    ap.add_argument('--baseline', default=str(BASELINE), help='margins of the last cut (docs/data/story-heap-margins.json)')
    ap.add_argument('--floor', type=int, default=FLOOR, help='fail when a screen keeps less free heap than this')
    ap.add_argument('--max-drop', type=int, default=MAX_DROP,
                    help=f'fail when a screen under {COMFORT} B lost more than this since the baseline')
    ap.add_argument('--write-baseline', metavar='TAG', help='write the baseline from this build, named TAG (at a cut)')


def run(args):
    membudget.configure(env={'DW_MODEL_ARCHIVE': os.path.abspath(args.archive),
                             'DW_EXE_FACTS': os.path.abspath(args.facts)}, heap_map=args.map)
    membudget.TRIMMED = True
    with tempfile.TemporaryDirectory(prefix='story-heap-') as work:
        subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'bytecode' / '__main__.py'),
                        'dis', args.maphead, work], check=True, stdout=subprocess.DEVNULL)
        text = (Path(work) / 'maphead.scn.txt').read_text()
    rows = []
    for screen in sorted({int(x) for x in re.findall(r'^\.section (\d+)', text, re.M) if int(x) < 1000}):
        row = membudget.screen_budget(screen, maphead_text=text)
        row.pop('paths')
        rows.append(row)
    if not rows:
        raise SystemExit('no screen setup sections found')
    rows.sort(key=lambda r: r['margin'])
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=1) + '\n')
    for row in rows[:5]:
        print(f"screen {row['screen']:3}: peak {row['peak']:6} B, margin {row['margin']:6} B; "
              + ', '.join(row['worst']))
    failed = [r for r in rows if r['margin'] < 0]
    print(f'{len(rows)} screen setups checked against actual archive bytes; {len(failed)} do not fit')
    if args.write_baseline:
        Path(args.baseline).write_text(json.dumps({'tag': args.write_baseline,
                                                   'margins': {str(r['screen']): r['margin'] for r in rows}},
                                                  indent=0, sort_keys=True) + '\n')
        print(f'baseline {args.baseline}: {len(rows)} margins as of {args.write_baseline}')
    baseline = json.loads(Path(args.baseline).read_text()) if Path(args.baseline).exists() else None
    lines, errors = margin_report(rows, baseline, args.floor, max_drop=args.max_drop)
    print(f'screens under {COMFORT} B of free heap at their worst point'
          + (f' (baseline {baseline["tag"]})' if baseline else ' (no baseline)') + ':')
    print('\n'.join(lines) or '  none')
    for e in errors:
        print('FAIL ' + e)
    return bool(failed) or bool(errors)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    add_arguments(ap)
    return run(ap.parse_args(argv))


if __name__ == '__main__':
    sys.exit(main())
