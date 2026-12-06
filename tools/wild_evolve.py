#!/usr/bin/env python3
"""Wild evolution targets: the species a wild Digimon becomes when it evolves mid-battle (battle-rules.json wildEvolution).

Usage:
  wild_evolve.py gen       rewrites the generated rows of content/tables/wild-evolutions.json (the hand rows stay)
  wild_evolve.py check     exits 1 when the committed rows are not what the tree and the hand rows give
  wild_evolve.py report    every row, by stage, with where it comes from

Rows, for every species with a `wild` block at Rookie, Champion or Ultimate:
- tree: the first child in content/tables/evolution-tree.json whose primary parent is the species (its name), one
  stage up;
- hand: the originals (ids below 180: the enemy-only originals and the game's enemy copies of raisable species) the
  tree gives no such child. Their row in the JSON names the target, or another species whose row they follow, or none;
  a hand row for a species the tree does give a target replaces it (a canon line the tree does not follow, or a
  target that would look hardly different);
- the rest (new species whose children all have another primary parent) get no row: they never evolve.

A target name resolves to the species of that name one stage up: the one with a `wild` block (the game's enemy copy),
else the lowest id. The second column is the target with NEW DIGIMON off: the target itself when it is an original,
else the first original among the species' other children one stage up (the primary-parent ones, then the original
disc routes, then its own evolution list), else none.

The battle overlay reads BTL_WILD_EVOLVE (from, target, target with NEW DIGIMON off; -1 none), sorted by from, and
BTL_WILD_EVOLVE_MOVES (target, four technique animations, four weights) for the targets with a default set in
content/battle/enemy-movesets.json; the others fight with their first usable techniques (battle_main.c, weMoves).
"""
import argparse
import os
import collections
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / 'content/tables/wild-evolutions.json'
TREE = ROOT / 'content/tables/evolution-tree.json'
LEVELS = ['fresh', 'in-training', 'rookie', 'champion', 'ultimate', 'mega']
NUM_ORIGINAL = 180
ROWS = 224          # BTL_WE_ROWS (mod_rules.h)
MOVE_ROWS = 24      # BTL_WE_MOVE_ROWS


def species():
    return {s['id']: s for p in (ROOT / 'content/species').glob('*.json') for s in [json.loads(p.read_text())]}


def level(s):
    return LEVELS.index(s['level']) if s['level'] in LEVELS else -1


class Tree:
    def __init__(self, sp=None):
        self.sp = sp or species()
        self.ids = collections.defaultdict(list)
        for i in sorted(self.sp):
            self.ids[self.sp[i]['name']].append(i)
        tree = json.loads(TREE.read_text())
        self.primary = collections.defaultdict(list)    # parent name -> children names whose first parent it is
        self.disc = collections.defaultdict(list)       # parent name -> children with an original disc route
        self.other = collections.defaultdict(list)      # parent name -> the other children
        for child, row in tree['children'].items():
            for k, parent in enumerate(row['parents']):
                (self.primary if k == 0 else self.disc if row.get('disc') else self.other)[parent].append(child)

    def resolve(self, name, lv, fights=True):
        """the id of `name` at stage lv: the one with a wild block, else the lowest; None when there is none. A target
        (fights) must have techniques: an enemy copy without them, such as Andromon 160, finds none to fight with, so
        weMoves stops its evolution"""
        at = [i for i in self.ids.get(name, []) if level(self.sp[i]) == lv and (not fights or self.sp[i].get('techniques'))]
        wild = [i for i in at if self.sp[i].get('wild')]
        return (wild or at or [None])[0]

    def candidates(self, i):
        """the species' children one stage up, in the order the second column takes them"""
        s, lv = self.sp[i], level(self.sp[i]) + 1
        names = self.primary.get(s['name'], []) + self.disc.get(s['name'], [])
        for j in self.ids[s['name']]:
            names += [self.sp[x]['name'] for x in (self.sp[j].get('evolution') or {}).get('to', []) if x in self.sp]
        names += self.other.get(s['name'], [])
        out = []
        for n in names:
            t = self.resolve(n, lv)
            if t is not None and t not in out:
                out.append(t)
        return out

    def tree_target(self, i):
        lv = level(self.sp[i]) + 1
        for n in self.primary.get(self.sp[i]['name'], []):
            t = self.resolve(n, lv)
            if t is not None:
                return t
        return None

    def off(self, i, t):
        if t is None:
            return None
        if t < NUM_ORIGINAL:
            return t
        return next((c for c in self.candidates(i) if c < NUM_ORIGINAL), None)


def wild_species(sp):
    return [i for i in sorted(sp) if sp[i].get('wild') and 2 <= level(sp[i]) <= 4]


def build(doc=None, sp=None):
    """[(from, target, off, source)] for every wild Rookie..Ultimate species with a row"""
    tree = Tree(sp)
    sp = tree.sp
    doc = doc if doc is not None else json.loads(TABLE.read_text())
    hand = {int(k): v for k, v in doc['hand'].items()}
    rows, follow = {}, {}
    for i in wild_species(sp):
        t = tree.tree_target(i)
        if t is not None and i not in hand:
            rows[i] = (t, tree.off(i, t), 'tree')
        elif i in hand or (t is None and i < NUM_ORIGINAL):   # a hand row also replaces the tree's target
            h = hand.get(i)
            if h is None:
                raise ValueError(f'{i} {sp[i]["name"]}: an original with no tree target needs a hand row')
            if 'follow' in h:
                follow[i] = h['follow']
                continue
            lv = level(sp[i]) + 1
            if h['to'] == 'route':      # the canon line the game already has: its disc routes, then its evolution list
                h = dict(h, to=(tree.candidates(i) or [None])[0])
            t = None if h['to'] is None else (h['to'] if isinstance(h['to'], int) else tree.resolve(h['to'], lv))
            if h['to'] is not None and (t is None or level(sp[t]) != lv):
                raise ValueError(f'{i} {sp[i]["name"]}: hand target {h["to"]} is not one stage up')
            off = h.get('off', 'auto')
            off = tree.off(i, t) if off == 'auto' else (None if off is None else tree.resolve(off, lv) if isinstance(off, str) else off)
            if off is not None and (off >= NUM_ORIGINAL or level(sp[off]) != lv):
                raise ValueError(f'{i} {sp[i]["name"]}: off target {off} must be an original one stage up')
            rows[i] = (t, off, 'hand')
    for i, src in follow.items():
        j = src if isinstance(src, int) else tree.resolve(src, level(sp[i]), fights=False)
        if j not in rows or rows[j][2] == 'follow':
            raise ValueError(f'{i} {sp[i]["name"]}: follows {src}, which has no row of its own')
        rows[i] = rows[j][:2] + ('follow',)
    extra = set(hand) - set(rows)
    if extra:
        raise ValueError(f'hand rows for species that are not wild Rookies to Ultimates: {sorted(extra)}')
    return [(i,) + rows[i] for i in sorted(rows) if rows[i][0] is not None]


def committed(doc=None):
    doc = doc if doc is not None else json.loads(TABLE.read_text())
    return [(r['from'], r['to'], r['off'], r['source']) for r in doc['rows']]


def movesets(rows):
    import enemy_movesets
    sets = enemy_movesets.load()
    targets = sorted({t for _, t, _, _ in rows} | {o for _, _, o, _ in rows if o is not None})
    return [(t,) + tuple(sets[t]) for t in targets if t in sets]


def table_bytes(doc=None):
    rows = committed(doc)
    if len(rows) > ROWS:
        raise SystemExit(f'wild evolutions: {len(rows)} rows, BTL_WILD_EVOLVE holds {ROWS}')
    blob = b''.join(struct.pack('<3h', f, t, -1 if o is None else o) for f, t, o, _ in rows)
    return blob + struct.pack('<3h', -1, -1, -1) * (ROWS - len(rows))


def moves_bytes(doc=None):
    sys.path.insert(0, str(ROOT / 'tools'))
    m = movesets(committed(doc))
    if len(m) > MOVE_ROWS:
        raise SystemExit(f'wild evolutions: {len(m)} default move sets, BTL_WILD_EVOLVE_MOVES holds {MOVE_ROWS}')
    blob = b''.join(struct.pack('<h4B4B', t, *slots, *weights) for t, slots, weights in m)
    return blob + struct.pack('<h4B4B', -1, 255, 255, 255, 255, 0, 0, 0, 0) * (MOVE_ROWS - len(m))


def regenerate():
    doc = json.loads(TABLE.read_text())
    doc['rows'] = [{'from': f, 'to': t, 'off': o, 'source': s} for f, t, o, s in build(doc)]
    return doc


def heap_report(screens=None, archive=None):
    """Per screen and hour of docs/data/memory-budget.csv (the field heap the sweep measured): for each wild Digimon
    there with an evolution, whether its target's model and bones fit the largest free block as weProbe asks
    (model block + position and momentum data + 64 units, and the texture's 0x4800 staging). A static estimate: the
    battle's own blocks come out of the same heap, and the runtime probe decides; what does not fit does not evolve."""
    import csv
    import membudget
    if archive:   # a build's DIGI.DAT: the new species' models are only measured there
        membudget.configure(dict(os.environ, DW_MODEL_ARCHIVE=str(archive)))
    sp = species()
    rows = {f: t for f, t, _, _ in committed()}
    by_name = {s['name']: i for i, s in sp.items()}
    fits = misses = 0
    for r in csv.DictReader(open(ROOT / 'docs/data/memory-budget.csv')):
        if screens and r['map'] not in screens:
            continue
        largest = int(r['heap_largest'] or 0)
        out = []
        for name in r['models'].split():
            f = by_name.get(name)
            t = rows.get(f)
            if t is None:
                continue
            if membudget.mmd_size(t) <= 0:
                raise SystemExit(f'{sp[t]["name"]}: no model size (give a build\'s DIGI.DAT with --archive)')
            need = membudget.model_block(t) + membudget.instance_blocks(t) + 64 * 8
            ok = largest >= max(need, 0x4800 + 8)
            fits += ok; misses += not ok
            out.append(f'{name}->{sp[t]["name"]} {need // 1024}K {"evolves" if ok else "stays"}')
        if out:
            print(f'{r["screen"]:>4} {r["map"]:8} {r["hour"]:>2}h largest {largest // 1024:4}K  ' + ', '.join(out))
    print(f'{fits} evolutions fit, {misses} would not (field heap; the battle probe decides)')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=('gen', 'check', 'report', 'heap'))
    ap.add_argument('screens', nargs='*', help='heap: only these maps (e.g. OGRE03 TROP04)')
    ap.add_argument('--archive', help="heap: a build's DIGI.DAT (build/NAME/DIGI.DAT), for the new species' models")
    a = ap.parse_args()
    if a.cmd == 'heap':
        return heap_report(set(a.screens), a.archive)
    if a.cmd == 'gen':
        doc = regenerate()
        TABLE.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n')
        print(f'{TABLE.relative_to(ROOT)}: {len(doc["rows"])} rows')
    elif a.cmd == 'check':
        if committed() != build():
            sys.exit('content/tables/wild-evolutions.json: rows differ from the tree and the hand rows (wild_evolve.py gen)')
        table_bytes()
        moves_bytes()
        print(f'wild evolutions: {len(committed())} rows, as the tree and the hand rows give them')
    else:
        sp = species()
        rows = {f: (t, o, s) for f, t, o, s in committed()}
        for i in wild_species(sp):
            t, o, s = rows.get(i, (None, None, 'none'))
            name = lambda x: '-' if x is None else f'{sp[x]["name"]} ({x})'
            print(f'{sp[i]["level"]:9} {sp[i]["name"]:18} {i:4} -> {name(t):28} off: {name(o):28} {s}')
        c = collections.Counter(s for _, _, _, s in committed())
        print(f'{sum(c.values())} rows ({dict(c)}); {len(wild_species(sp)) - sum(c.values())} wild species without one')


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT / 'tools'))
    main()
