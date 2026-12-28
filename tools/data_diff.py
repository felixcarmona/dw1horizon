#!/usr/bin/env python3
"""What the game data lost or moved since a release: the removals and renumberings that an old save, or code elsewhere, can
still point at.

  data_diff.py [--base REV] [--head REV] [--json] [--allow FILE] [--no-fail]

BASE is a git revision (default: the newest v* tag); HEAD is another revision, or the working tree when omitted. Everything is
read from the committed JSON data, the story sources and the save locks of the two trees, so it needs no disc and no build
and takes a few seconds. Exit status 1 when a BLOCK finding is not in the allow file, 0 otherwise.

BLOCK: a thing a saved game or running code can hold by number or name is gone, or means something else now.
WARN: it changed in a way that is probably fine but is the shape of the bugs we shipped (look at who reads it).

What it compares, and what can still point at the removed thing:
  species ids      removed, or an id now another species: saved partnerType, roster, recruited/raised bits, VS registration
  technique lists  a slot that was filled and is empty now (BLOCK: a saved selection or learned bit of that slot, as the
                   0.0.15 Techset freeze), a slot that now holds another technique (WARN: the learned bit means the new one)
  techniques       id removed or renamed: species lists, finishers, effects
  items            id removed or renamed: saved inventory and bank, shops, drops, ground items, recipes
  cards, medals    the table shorter, or an entry changed: saved card and medal bits, shops, duels
  flags and vars   story.lock and every mod's save.lock: a name removed, a name on another number, a number now on another
                   name (the story state of an old save is read by those numbers)
  story NPCs       an `npc(...)` declaration removed, moved (`at`) or given another species, and every NPC that now leaves
                   its screen (`.leave()`): code that reads a screen's NPC by slot (the gyms' end-of-session animation,
                   walk routes, setup slots) finds an empty or different one (0.0.15 Brains freeze)
A finding that is on purpose is listed in the allow file (one `KIND key` per line, # comments) and stops failing the run.
"""
import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The code that reads a screen's NPCs by slot, by the story module of the screen. A new leave()/removal of an NPC on one of
# these screens is a BLOCK until somebody has run that code with the slot empty (PR 1317).
SLOT_READERS = {
    'green_gym': 'the gyms\' Brains/HP session end animates the screen\'s first NPC slot (TRN_ overlay; screens 112, 99, 107)',
}
BLOCK, WARN = 'BLOCK', 'WARN'


class Finding:
    def __init__(self, level, kind, key, what, refs):
        self.level, self.kind, self.key, self.what, self.refs = level, kind, key, what, refs

    def allow_key(self):
        return f'{self.kind} {self.key}'

    def as_dict(self):
        return dict(level=self.level, kind=self.kind, key=self.key, what=self.what, refs=self.refs)


# ---- the two trees ---------------------------------------------------------------------------------------------------------

PATHS = ['content/species', 'content/techniques', 'content/items', 'content/tables/cards.json', 'content/tables/medals.json',
         'story/story.lock', 'story/mods/*.py', 'story/mods/*/save.lock']


class Tree:
    """A revision exported to a temporary directory, or the working tree itself (root=None means the repository)."""

    def __init__(self, rev=None, root=None):
        self.rev, self.tmp = rev, None
        if rev is None:
            self.root = Path(root) if root else ROOT
            return
        self.tmp = tempfile.mkdtemp(prefix='data-diff-')
        # (pathspecs that a revision lacks are an error for git: ask for the ones it has)
        have = subprocess.run(['git', 'ls-tree', '-r', '--name-only', rev], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        specs = [p for p in PATHS if any(f == p or f.startswith(p.split('*')[0]) for f in have.splitlines())]
        arc = subprocess.run(['git', 'archive', rev, '--', *specs], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(['tar', '-x', '-C', self.tmp], input=arc, check=True)
        self.root = Path(self.tmp)

    def close(self):
        if self.tmp: shutil.rmtree(self.tmp, ignore_errors=True)

    def json(self, rel):
        p = self.root / rel
        return json.loads(p.read_text()) if p.exists() else None

    def numbered(self, rel):
        """{id: (name, parsed json)} of a folder of N-name.json files."""
        out = {}
        for p in sorted((self.root / rel).glob('*.json')):
            m = re.match(r'(\d+)-', p.name)
            if m:
                d = json.loads(p.read_text())
                out[int(d.get('id', m.group(1)))] = (d.get('name', p.stem), d)
        return out


# ---- the comparisons -------------------------------------------------------------------------------------------------------

def id_tables(old, new, rel, thing, refs):
    out = []
    a, b = old.numbered(rel), new.numbered(rel)
    for i, (name, _) in sorted(a.items()):
        if i not in b:
            out.append(Finding(BLOCK, f'{thing}-removed', f'{i}', f'{thing} {i} {name!r} is gone', refs))
        elif b[i][0] != name:
            out.append(Finding(WARN, f'{thing}-renamed', f'{i}', f'{thing} {i} was {name!r}, now {b[i][0]!r}', refs))
    return out


def species(old, new):
    refs = 'saved partnerType, roster, recruited/raised bits, VS registration, evolution tree, shops, story species checks'
    out = id_tables(old, new, 'content/species', 'species', refs)
    a, b = old.numbered('content/species'), new.numbered('content/species')
    for i, (name, d) in sorted(a.items()):
        if i not in b: continue
        old_t, new_t = d.get('techniques') or [], b[i][1].get('techniques') or []
        for slot in range(max(len(old_t), len(new_t))):
            o = old_t[slot] if slot < len(old_t) else None
            n = new_t[slot] if slot < len(new_t) else None
            if o == n: continue
            where = f'{i} {name} slot {slot}'
            if o is not None and n is None:
                out.append(Finding(BLOCK, 'technique-slot-removed', where, f'{name}: slot {slot} {o!r} has no entry now',
                                   'a saved selected technique and the learned bit of that slot (entityGetTechFromAnim gives 0xFF, the Techset tab '
                                   'drew past MOVE_NAMES: PR 1323); a partner holding it must be dropped on load'))
            elif o is None:
                out.append(Finding(WARN, 'technique-slot-added', where, f'{name}: slot {slot} is now {n!r}',
                                   'the learned bit of that slot in saves of the old build was never earned for it'))
            else:
                out.append(Finding(WARN, 'technique-slot-changed', where, f'{name}: slot {slot} was {o!r}, now {n!r}',
                                   'a saved selection or learned bit of the slot now means the new technique'))
    return out


def techniques(old, new):
    return id_tables(old, new, 'content/techniques', 'technique',
                     'species technique lists (by name), finishers, effects, saved learned bits')


def items(old, new):
    return id_tables(old, new, 'content/items', 'item',
                     'saved inventory and bank (item ids), shops, drops, ground items, evolution items, recipes')


def listed(old, new, rel, key, thing, ident, refs):
    a, b = (t.json(rel) for t in (old, new))
    if a is None or b is None: return []
    a, b = a[key], b[key]
    out = []
    for i, e in enumerate(a):
        if i >= len(b):
            out.append(Finding(BLOCK, f'{thing}-removed', str(i), f'{thing} {i} is gone ({len(b)} entries now, {len(a)} before)', refs))
        elif b[i] != e:
            held = e.get(ident) if isinstance(e, dict) else e
            now = b[i].get(ident) if isinstance(b[i], dict) else b[i]
            out.append(Finding(BLOCK if held != now else WARN, f'{thing}-changed', str(i),
                               f'{thing} {i} was {json.dumps(e)[:200]}, now {json.dumps(b[i])[:200]}', refs))
    return out


def locks(old, new):
    out = []

    def read(t):
        res = {}
        base = t.json('story/story.lock')
        if base is not None: res['base'] = base
        for p in sorted((t.root / 'story/mods').glob('*/save.lock')):
            res[p.parent.name] = json.loads(p.read_text())
        return res

    a, b = read(old), read(new)
    refs = 'the trigger bits and story variables saved by every earlier build are read by these numbers'
    for mod, lk in a.items():
        if mod not in b:
            out.append(Finding(BLOCK, 'lock-removed', mod, f'the {mod} locks are gone', refs))
            continue
        for kind in ('flags', 'vars'):
            was, now = lk.get(kind, {}), b[mod].get(kind, {})
            for name, n in sorted(was.items()):
                if name not in now:
                    out.append(Finding(BLOCK, f'{kind[:-1]}-removed', f'{mod}:{name}', f'{mod} {kind[:-1]} {name} ({n}) is gone', refs))
                elif now[name] != n:
                    out.append(Finding(BLOCK, f'{kind[:-1]}-renumbered', f'{mod}:{name}',
                                       f'{mod} {kind[:-1]} {name} was {n}, now {now[name]}', refs))
            by_num = {n: name for name, n in was.items()}
            for name, n in sorted(now.items()):
                if n in by_num and by_num[n] != name and name not in was:
                    out.append(Finding(BLOCK, f'{kind[:-1]}-reused', f'{mod}:{n}',
                                       f'{mod} {kind[:-1]} number {n} was {by_num[n]!r}, now {name!r}', refs))
    return out


# ---- the story NPCs --------------------------------------------------------------------------------------------------------

def story_npcs(tree):
    """{(file, variable): dict(species, screen, at, when)} for the `V = SCREEN.npc(...)` declarations of the story sources,
    and the list of (file, variable, hook) for every `V.leave()` in a function that a decorator hooks to a screen."""
    decls, leaves = {}, []
    for p in sorted((tree.root / 'story/mods').rglob('*.py')):
        rel = p.relative_to(tree.root).as_posix()
        try:
            mod = ast.parse(p.read_text())
        except SyntaxError:
            continue
        imports = {}                                    # name -> the module it comes from (dw.base.green_gym -> green_gym)
        for n in ast.walk(mod):
            if isinstance(n, ast.ImportFrom) and n.module:
                for a in n.names: imports[a.asname or a.name] = n.module.split('.')[-1]
        for n in ast.walk(mod):
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute) \
                    and n.value.func.attr == 'npc' and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                kw = {k.arg: ast.unparse(k.value) for k in n.value.keywords}
                decls[(rel, n.targets[0].id)] = dict(
                    species=ast.unparse(n.value.args[0]) if n.value.args else kw.get('species', '?'),
                    screen=ast.unparse(n.value.func.value), at=kw.get('at'), when=kw.get('when'))
            if isinstance(n, ast.FunctionDef):
                hooks = [ast.unparse(d) for d in n.decorator_list]
                for c in ast.walk(n):
                    if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == 'leave' \
                            and isinstance(c.func.value, ast.Name):
                        leaves.append((rel, c.func.value.id, imports.get(c.func.value.id), ' '.join(hooks), n.name))
    return decls, leaves


def npcs(old, new):
    out = []
    (da, la), (db, lb) = story_npcs(old), story_npcs(new)
    refs = ('code that reads the screen\'s NPCs by slot: the gyms\' end-of-session animation, setup slots, walk routes, '
            'resident-challenge departures')
    # an NPC may move to another file together with its declaration: match by species and screen expression too
    moved_to = {(d['species'], d['screen']) for d in db.values()}
    for key, d in sorted(da.items()):
        if key not in db:
            level = WARN if (d['species'], d['screen']) in moved_to else BLOCK
            out.append(Finding(level, 'npc-removed', f'{key[0]}:{key[1]}', f'{d["screen"]}.npc({d["species"]}) is no longer declared'
                               + (' here (declared elsewhere now)' if level == WARN else ''), refs))
            continue
        e = db[key]
        for field in ('species', 'at', 'when'):
            if d[field] != e[field]:
                lvl = WARN
                out.append(Finding(lvl, f'npc-{field}-changed', f'{key[0]}:{key[1]}',
                                   f'{key[1]} on {d["screen"]}: {field} was {d[field]}, now {e[field]}', refs))
    seen = {(f, v, h) for f, v, _, h, _ in la}
    for f, v, mod, hook, fn in lb:
        if (f, v, hook) in seen: continue
        readers = SLOT_READERS.get(mod)
        out.append(Finding(BLOCK if readers else WARN, 'npc-leaves', f'{f}:{v}@{fn}',
                           f'{v} ({mod or "this file"}) now leaves its screen in {fn}, hooked as {hook}',
                           readers or refs))
    return out


# ---- the run ---------------------------------------------------------------------------------------------------------------

def compare(old, new):
    f = []
    for part in (species, techniques, items):
        f += part(old, new)
    f += listed(old, new, 'content/tables/cards.json', 'cards', 'card', 'species', 'saved card bits, card shops and duel decks, species card art')
    f += listed(old, new, 'content/tables/medals.json', 'medals', 'medal', 'medal', 'saved medal bits, the medal shop and the cup rewards')
    f += locks(old, new)
    f += npcs(old, new)
    return f


def latest_tag():
    tags = subprocess.run(['git', 'tag', '--list', 'v*', '--sort=-v:refname'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if not tags: sys.exit('no v* tag: give --base')
    return tags[0]


def allowed(path):
    if not path or not Path(path).exists(): return set()
    return {l.strip() for l in Path(path).read_text().splitlines() if l.strip() and not l.lstrip().startswith('#')}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', help='the revision to compare from (default: the newest v* tag)')
    ap.add_argument('--head', help='the revision to compare to (default: the working tree)')
    ap.add_argument('--allow', default=str(ROOT / 'tools/data_diff.allow'), help='findings that are on purpose, one "KIND key" per line')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--accept', action='store_true', help='after reading the findings: add every blocking one to the allow file')
    ap.add_argument('--no-fail', action='store_true', help='exit 0 whatever is found')
    a = ap.parse_args(argv)
    base = a.base or latest_tag()
    old, new = Tree(base), Tree(a.head)
    try:
        findings = compare(old, new)
    finally:
        old.close(); new.close()
    ok = allowed(a.allow)
    bad = [f for f in findings if f.level == BLOCK and f.allow_key() not in ok]
    if a.accept and bad:
        with open(a.allow, 'a') as fh:
            fh.write(f'# accepted against {base}\n' + ''.join(f.allow_key() + '\n' for f in bad))
        print(f'{len(bad)} findings added to {a.allow}')
        return 0
    if a.json:
        print(json.dumps([dict(f.as_dict(), allowed=f.allow_key() in ok) for f in findings], indent=1))
    else:
        for f in sorted(findings, key=lambda f: (f.level != BLOCK, f.kind, f.key)):
            tag = f.level + (' (allowed)' if f.allow_key() in ok else '')
            print(f'{tag:7} {f.kind} {f.key}\n        {f.what}\n        still read by: {f.refs}')
        print(f'{len(bad)} blocking, {sum(f.level == BLOCK for f in findings) - len(bad)} allowed, '
              f'{sum(f.level == WARN for f in findings)} to look at ({base} -> {a.head or "working tree"})')
    return 0 if a.no_fail or not bad else 1


if __name__ == '__main__':
    sys.exit(main())
