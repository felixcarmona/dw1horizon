"""What one unit's worker may need in memory (MiB), so that a build with a memory budget (DERIVE_MEM_MIB) runs light units up to
the job count and holds heavy ones back until they fit, instead of reserving the same MiB for every job.

    mib(step, unit_name)   the MiB of the unit's class: TABLE "units" ("STEP/NAME", the longest prefix of the
                           unit's name wins), else its step's class, else the default (medium: a step or unit the
                           table does not know is not assumed light)
    budget(free_mib)       the budget the patcher gives derive from the free memory (DERIVE_MEM_MIB)
    python -m tools.derive.memclass BUILD_FOLDER   checks the table against a build's logs: every unit's measured peak
                           (derived/logs/*.log, "N MB peak") with its class, the units whose peak is not covered

The numbers are conservative. Measured on Linux with forked workers (496 units of a full build): a worker's peak resident
size (counting the pages it shares with its step's process) was at most 80 MiB for the light units, 125 for the medium
ones and 225 (imports) or 207 (story) for the heavy ones, and a full build with 8 jobs peaked at 1.1 GB in all (proportional
set size of every process, 1.3 GB resident counted twice); the classes are 1.4 to 1.6 times those peaks. Spawned workers
(Windows, macOS) import everything again and were measured earlier at about 340 MiB: their classes are SPAWN_FACTOR times
these. Not measured yet on Windows and macOS: the per-unit peaks of a spawned build (units log them: runner.peak_kib uses
the peak working set there), which should replace the factor.
"""
import os
import re
import sys

BASE_MIB = 512            # the build's own processes: its steps (about 20 forks, mostly shared pages) and the main process
SPAWN_FACTOR = 2           # spawned workers (Windows, macOS) import everything again: twice the forked ones, until measured there
MARGIN = 0.85             # of the free memory the build plans for, the rest is for the system and the player's other programs
TABLE = {
  # the classes, in MiB a worker may need
  'classes': {'light': 128, 'medium': 192, 'heavy': 320},
  'default': 'medium',
  # a step's units, unless one is listed below
  'steps': {
    'imports': 'light',
    'maps': 'light',
    'models': 'light',
    'overlays': 'light',
    'retouch': 'light',
    'storyheap': 'light',
    'story': 'heavy',
    'signs': 'heavy',
  },
  # "STEP/UNIT NAME" prefixes (the longest wins): units of a light step that need more, the ones measured above 100 MiB
  'units': {
    'imports/329': 'heavy',
    'imports/332': 'heavy',
    'imports/460': 'heavy',
    'imports/478': 'medium',
    'imports/373': 'medium',
    'imports/322': 'medium',
    'imports/203': 'medium',
    'imports/194': 'medium',
    'imports/461': 'heavy',
    'imports/486': 'heavy',
    'maps/maps/infinity-engine': 'medium',
    'maps/maps/stone-bridge': 'medium',
    'maps/maps/bone-field': 'medium',
    'retouch/maps/dgha01-pass': 'medium',
    'retouch/maps/omoc01-brick': 'medium',
    'retouch/maps/twnb-gate': 'medium',
  },
}


def table():
    return TABLE


def spawned():
    """Whether this platform starts its unit workers by spawn (runner.start_method)."""
    return (os.environ.get('DERIVE_START') or ('fork' if sys.platform.startswith('linux') else 'spawn')) == 'spawn'


def mib(step, name, spawn=None):
    """The MiB of a unit's worker (spawn: None this platform's way)."""
    return _mib(step, name) * (SPAWN_FACTOR if (spawned() if spawn is None else spawn) else 1)


def _mib(step, name):
    t = table()
    cls = t['classes']
    default = cls[t['default']]
    if not step:
        return default
    key = f'{step}/{name}'
    best = max((k for k in t['units'] if key.startswith(k)), key=len, default=None)
    if best is not None:
        return cls[t['units'][best]]
    return cls[t['steps'][step]] if step in t['steps'] else default


def light_mib(spawn=None):
    return min(table()['classes'].values()) * (SPAWN_FACTOR if (spawned() if spawn is None else spawn) else 1)


def budget(free_mib, spawn=None):
    """The MiB the units of a build may hold together when `free_mib` are free (floor: one heavy unit alone always runs)."""
    heavy = max(table()['classes'].values()) * (SPAWN_FACTOR if (spawned() if spawn is None else spawn) else 1)
    return max(heavy, int(free_mib * MARGIN) - BASE_MIB)


def from_env(env=os.environ):
    """DERIVE_MEM_MIB -> the build's budget in MiB, None for no limit (unset, empty, 0 or off)."""
    v = (env.get('DERIVE_MEM_MIB') or '').strip().lower()
    if v in ('', '0', 'off', 'none'):
        return None
    try:
        n = int(v)
    except ValueError:
        raise SystemExit(f'DERIVE_MEM_MIB={v}: a number of MiB, or 0/off for no limit')
    return n if n > 0 else None


def check(folder):
    """-> (units, not covered): [(step, unit, peak MiB, class MiB)] of a build's logs, and those with peak > class."""
    logs = os.path.join(folder, 'derived', 'logs')
    rows = []
    for fn in sorted(os.listdir(logs)):
        step = fn[:-4]
        for line in open(os.path.join(logs, fn), encoding='utf-8', errors='replace'):
            m = re.match(r'unit (.*?)  \([\d.]+ s, (\d+) MB peak', line)
            if m:
                rows.append((step, m[1], int(m[2]), mib(step, m[1])))
    return rows, [r for r in rows if r[2] > r[3]]


if __name__ == '__main__':
    rows, bad = check(sys.argv[1])
    print(f'{len(rows)} units with a measured peak, {len(bad)} above their class')
    for r in bad:
        print('  ', *r)
    sys.exit(1 if bad else 0)
