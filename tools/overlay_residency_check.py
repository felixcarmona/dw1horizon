#!/usr/bin/env python3
"""Executable code that runs before an overlay is read must not reach into that overlay.

Usage: python3 tools/overlay_residency_check.py ELF [ELF...]

Overlays share one load area, so an address in an overlay holds that overlay's code only while it is the last one read
there. A function of the main executable that runs before the overlay is read and calls (or takes the address of)
anything in it runs whatever another overlay left at that address. v0.0.13 did this: handleBattleStart (main
executable) asked BTL_hasAnimation (BTL_REL) whether a pulled-in wild Digimon has its faint clip, but startBattle calls
handleBattleStart before loadBattleData reads BTL_REL. With QUICK BATTLES off, or its read ahead blocked by a menu,
the address held the menu's code: fights with two or more wild Digimon froze at the start (the touched one shows its
red balloon, the others none) or ended at once with no rewards.

An overlay can make the same mistake with another overlay. v0.0.13's training overlays (TRN, TRN2) called
modCapStatsGains, linked into BTL, when they opened the stats box at the end of every session: after loading a save on a
training screen with no battle fought since, BTL was not loaded and the jump ran whatever was there; the game froze with
the Tamer pointing at the board.

Beyond those two rules, a ratchet (tools/overlay_residency_known.txt) lists every reference that already exists: an
executable function that touches the shared overlay area, an overlay function that touches another overlay, and a
static that only overlay code writes but that the linker placed in the executable's data (-G8 small data; loading the
overlay again does not reset it: v0.0.10's evolution cancel left EVL_cancelPhase at 2 for the rest of the session). A new
entry fails the check until someone has confirmed what loads the overlay at that moment (or, for a static, where it is
reset) and adds the line with that reason. `--update ELF...` adds the entries of those ELFs, keeping the reasons.

Each rule names a root function and the overlay that is not loaded while it runs. The check walks the executable's call
graph from the root (calls between executable functions, tools/xref.py) and fails on any reached function that
references the overlay, printing the call chain. Each overlay in ISOLATED runs where no other overlay is sure to be
loaded: the check fails on any reference from it into another overlay's addresses. Run on the linked ELF of a build (build/decomp-dev/build/us/psx/gcc/
SLUS_010.32.elf, or build/NAME/exe*/SLUS_010.32.elf).
"""
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from xref import MAIN, graph  # noqa: E402

KNOWN = Path(__file__).resolve().parent / 'overlay_residency_known.txt'

# (root function, overlay section, why the overlay is not resident while the root runs)
RULES = (
    ('handleBattleStart', '.BTL', 'startBattle calls it before loadBattleData reads BTL_REL'),
)

# (overlay section, why no other overlay is sure to be loaded while it runs)
ISOLATED = (
    ('.TRN', 'a training runs on a field screen, loaded or not after a battle'),
    ('.TRN2', 'a training runs on a field screen, loaded or not after a battle'),
)


def overlay_hits(target, overlay):
    """The overlay symbols a reference names: an overlay section target, or the candidates of an executable reference
    into the shared load area ('?overlay', 'ADDR OV:sym|OV:sym')."""
    sec, name = target
    if sec == overlay:
        return [name]
    if sec == '?overlay':
        return [h.split(':', 1)[1] for h in name.split(' ', 1)[1].split('|') if h.startswith(overlay[1:] + ':')]
    return []


def stem(name):
    """A name that survives a rebuild: a compiler suffix (bumped.16, fn.constprop.0, fn.part.0) and an anonymous literal
    site (?80114b78) are not part of it."""
    if name.startswith('?'):
        return '?literal'
    return re.sub(r'(\.(constprop|part|isra|cold)\.\d+|\.\d+)+$', '', name)


def references(size, kind, edges, cross):
    """The ratchet's entries of one executable: {entry: how it reads}.

    main FN             an executable function referencing an address of the shared overlay area
    cross OV FN         a function of overlay OV referencing another overlay's address range
    static SYM          a static of the executable's data that overlay code writes and no executable code touches"""
    found = {}
    for target, sites in edges.items():
        for (sec, fn), how in sites:
            if sec in MAIN and target[0] not in MAIN:
                found.setdefault(f'main {stem(fn)}', f'{how} into {target[0].lstrip("?")}')
        if target[0] in MAIN and kind.get(target) == 'data':
            # written, and by overlay code only: nothing outside the overlay sets it, and reading the overlay again
            # leaves it as it was
            if all(s[0] not in MAIN for s, _ in sites) and any(how in ('gpw', 'addrw') for _, how in sites):
                users = sorted({s[0][1:] for s, _ in sites})
                found.setdefault(f'static {stem(target[1])}', 'written by ' + ', '.join(users))
    for (sec, fn), how, f in cross:
        found.setdefault(f'cross {sec[1:]} {stem(fn)}', f'{how} into {f}')
    return found


def read_known(path=KNOWN):
    known = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            entry, _, why = line.partition('  #')
            known[entry.strip()] = why.strip()
    return known


def check_known(path, found, known):
    errors = []
    for entry in sorted(found):
        if entry in known:
            continue
        todo = {'main': 'confirm the overlay is read before this function runs (v0.0.13 handleBattleStart ran before '
                        'BTL_REL was read)',
                'cross': 'confirm the other overlay is resident whenever this one runs (v0.0.13 TRN called into BTL)',
                'static': 'confirm the overlay resets it when it starts (v0.0.10 EVL_cancelPhase was never reset)'
                }[entry.split()[0]]
        errors.append(f'new reference "{entry}" ({found[entry]}) is not in tools/overlay_residency_known.txt: {todo}, '
                      f'then add the line with the reason')
    stale = sorted(set(known) - set(found))
    print(f'{path}: {len(found)} references checked against {len(known)} known'
          + (f' ({len(stale)} known ones not in this build)' if stale else ''))
    return errors


def check(path, known=None):
    cross = []
    size, kind, edges = graph(path, cross)
    calls = collections.defaultdict(set)   # executable function -> executable functions it calls
    into = collections.defaultdict(list)   # executable function -> (target, how) references outside the executable
    for target, sites in edges.items():
        for site, how in sites:
            if site[0] not in MAIN:
                continue
            if target[0] in MAIN:
                if how == 'call':
                    calls[site].add(target)
            else:
                into[site].append((target, how))
    errors = []
    for root, overlay, why in RULES:
        start = ('.main', root)
        if start not in size:
            errors.append(f'{root}: not in {path} (rename the rule in tools/overlay_residency_check.py)')
            continue
        parent = {start: None}
        queue = collections.deque([start])
        while queue:
            fn = queue.popleft()
            for target, how in sorted(into.get(fn, ())):
                for sym in overlay_hits(target, overlay):
                    chain, x = [], fn
                    while x:
                        chain.append(x[1])
                        x = parent[x]
                    errors.append(f'{" -> ".join(reversed(chain))} -> {overlay[1:]}:{sym} ({how}): {root} runs while '
                                  f'{overlay[1:]} is not loaded ({why})')
            for t in sorted(calls.get(fn, ())):
                if t not in parent:
                    parent[t] = fn
                    queue.append(t)
        print(f'{path}: {root}: {len(parent)} executable functions reached, checked for references into {overlay[1:]}')
    for overlay, why in ISOLATED:
        if not any(sec == overlay for sec, _ in size):
            errors.append(f'{overlay[1:]}: not in {path} (rename it in tools/overlay_residency_check.py)')
            continue
        found = sorted({(site, how, f) for site, how, f in cross if site[0] == overlay})
        for (sec, fn), how, f in found:
            errors.append(f'{sec[1:]}:{fn} -> {f} ({how}): {overlay[1:]} runs with no other overlay sure to be '
                          f'loaded ({why})')
        print(f'{path}: {overlay[1:]}: checked for references into other overlays')
    if known is not None:
        errors += check_known(path, references(size, kind, edges, cross), known)
    return errors


def update(paths, drop=False):
    """Add the references of these ELFs to the list (the reason of an entry already there is kept)."""
    old = read_known() if KNOWN.exists() else {}
    merged = {} if drop else dict(old)
    for path in paths:
        cross = []
        size, kind, edges = graph(path, cross)
        for entry in references(size, kind, edges, cross):
            merged.setdefault(entry, old.get(entry) or 'grandfathered: present when the list was made, not reviewed one by one')
    head = [l for l in (KNOWN.read_text().splitlines() if KNOWN.exists() else []) if l.startswith('#')]
    lines = sorted(merged, key=lambda e: (e.split()[0], e))
    KNOWN.write_text('\n'.join(head + [''] + [f'{e}  # {merged[e]}' for e in lines]) + '\n')
    print(f'{KNOWN.name}: {len(merged)} entries ({len(merged) - len(old)} added)')
    return 0


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 2
    if argv[0] == '--update':
        return update(argv[1:])
    if argv[0] == '--regenerate':     # the list is these ELFs' references exactly: an entry no build has any more goes
        return update(argv[1:], drop=True)
    known = read_known()
    errors = []
    for path in argv:
        errors += check(path, known)
    for e in errors:
        print('FAIL ' + e)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
