#!/usr/bin/env python3
"""The online referee's data package for a list of arenas: one kit (a game's tick 0) per screen, the disc sectors the
referee dresses a fight in, the list of partners a player may bring, the combat module, and the arena table for the
player.

    make_kits.py DISC --exe EXE --decomp build/decomp-dev --out PKG --runs RUNS  0:3 11:3 36:3 ...

Each arena is SCREEN:SPECIES (the screen's placed Digimon 0 is the wild one each client walks into, SPECIES the partner
it walks in with). Whatever they walk in with, the fight is dressed in the match's two partners, their stats and
techniques (online_dress.c), so one kit per screen serves every pair. For each screen, `online_battle.py pair` plays a
match on two clients (A fighter 0, B fighter 1, every per-client setting different, docs/handoff/online-battles-plan.md
2.4) with two partners of different species (KIT_PAIRS) and A's whole RAM kept at tick 0; that RAM becomes the kit
(snapshot_symbols.py, online_image.mjs). A second pair (CROSS_PAIRS: two other species) plays on the same screen.

The partners: on each kit the referee dresses every species the game's own rule accepts, with all its techniques, as
fighter 0 and as fighter 1 (`go test ./referee -run TestListPartners`, reading the whole .bin beside DISC); one that
cannot be dressed on every screen is an exception (arenas.json, exceptions). The disc files those dresses read, whole,
become disc.sectors (referee/disc.go). Then the referee replays both clients' fights of both pairs on the screen's kit
(`go test ./referee -run TestOnlineFightIsTheGames`, DW_REFEREE_SETUP=1: the kit set up for the match as the server
does), reading only disc.sectors. A screen is proven when A and B agree on every tick and on the end in both pairs,
and the referee agrees with all four.

PKG gets what `online-server -referee-dir PKG` reads: b2p.wasm (the same for every arena of one build) and
kit-KEY.img per proven arena (KEY = referee.KitKey; each ends with the kit stamp, referee/kit.go: this build's battle
stamp and b2p.wasm's SHA-1, so the server refuses a kit of another build; kits in PKG without this stamp are removed),
plus disc.sectors and manifest.json (the package's table of contents: battle stamp, b2p.wasm, disc.sectors and every
kit with its SHA-256 and what it is, and the partners; the server checks it whole before it opens, `online-server -install PKG -referee-dir DIR` puts a checked
package in place, referee/package.go), arenas.json (every arena tried, its arena bytes, result and
why it failed) and online_arenas.h (the proven ones, in tools/player/online_arenas.h's format). The combat module is
built once into PKG/scratch (tools/online/wasm_triage/bootstrap.sh; gen_libgte_tables.py must have run once).
Arenas run in parallel (--jobs), each pair on its own emulator ports.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TRIAGE = ROOT / 'tools/online/wasm_triage'
PAIR = ROOT / 'tools/dev/playtest/online_battle.py'
ARENA_LEN = 86


def fnv(data):
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def kit_key(arena):
    """referee.KitKey: the screen (any fight on it serves every pair of partners)"""
    return fnv(bytes(arena[0:2]))


# The partners each screen's fights are dressed in (online_battle.py pair --fighters): different species on the two
# sides, originals and added ones, small and the largest models; per arena in turn. Techniques: the species' first and
# last ones and two between (content/species: its techniques in slot order); stats differ per side.
KIT_PAIRS = [(5, 126), (6, 213), (10, 309), (100, 8), (207, 11), (212, 4), (324, 9)]
CROSS_PAIRS = [(213, 4), (126, 100), (8, 207), (309, 6), (11, 324), (9, 212), (4, 5)]
STATS = ['/300,200,250,180,1800,900', '/220,280,200,260,2200,700']


def species_moves(species):
    n = len(json.loads(next((ROOT / 'content/species').glob(f'{species}-*.json')).read_text())['techniques'])
    picks = sorted({0, n - 1, n // 3, (2 * n) // 3})[:4]
    return ','.join(hex(0x2e + i) for i in picks)


def fighters(pair):
    return [f'{s}/{species_moves(s)}{STATS[i]}' for i, s in enumerate(pair)]


KIT_MAGIC = b'DWKIT1\x00\x00'


def module_stamp(pkg):
    """b2p.wasm's battle stamp, as the server reads it (online-server -print-stamp)"""
    r = subprocess.run(['go', 'run', './cmd/online-server', '-referee-dir', str(pkg), '-print-stamp'],
                       cwd=ROOT / 'server/online', capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f'online-server -print-stamp failed: {r.stderr.strip()}')
    return int(r.stdout.split()[-1])


def kit_stamp(stamp, wasm):
    """referee.KitStamp: what a start state was made for, after its 4100-byte page records"""
    return KIT_MAGIC + struct.pack('<I', stamp) + hashlib.sha1(wasm).digest()


def stamp_kits(pkg, made):
    """stamps this run's kits; removes the ones of another build (the server would refuse to start with them)"""
    if not (pkg / 'b2p.wasm').exists():
        return
    want = kit_stamp(module_stamp(pkg), (pkg / 'b2p.wasm').read_bytes())
    for k in sorted(pkg.glob('kit-*.img')):
        b = k.read_bytes()
        if len(b) % 4100 == 0:
            if k.name not in made:
                print(f'{k.name}: an older run\'s kit without a stamp, removed', flush=True)
                k.unlink()
                continue
            k.write_bytes(b + want)
        elif b[-len(want):] != want:
            print(f'{k.name}: a kit of another build, removed', flush=True)
            k.unlink()


def write_manifest(pkg, rows):
    """manifest.json (referee/package.go): the module and every kit in PKG (stamp_kits kept only this build's), with
    their SHA-256; what each is from this run's rows or the manifest before"""
    mf = pkg / 'manifest.json'
    if not (pkg / 'b2p.wasm').exists():
        mf.unlink(missing_ok=True)
        return
    try:
        known = {k['file']: k for k in json.loads(mf.read_text())['kits']}
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        known = {}
    known.update({r['kit']: dict(screen=r['screen'], species=r['species'], wild=r['wild']) for r in rows if r.get('kit')})
    partners = json.loads((pkg / 'partners.json').read_text())
    sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
    kits = [dict(file=k.name, sha256=sha(k), key=k.name[4:12], **{f: known.get(k.name, {}).get(f, -1)
                                                                  for f in ('screen', 'species', 'wild')})
            for k in sorted(pkg.glob('kit-*.img'))]
    m = dict(format='dw1horizon-referee-package/2', stamp=module_stamp(pkg),
             module=dict(file='b2p.wasm', sha256=sha(pkg / 'b2p.wasm')),
             disc=dict(file='disc.sectors', sha256=sha(pkg / 'disc.sectors')), kits=kits, partners=partners)
    mf.write_text(json.dumps(m, indent=2) + '\n')


def species_names():
    names = {}
    for p in (ROOT / 'content/species').glob('*.json'):
        n, _, rest = p.stem.partition('-')
        if n.isdigit():
            names[int(n)] = json.loads(p.read_text()).get('name') or rest
    return names


def screen_names():
    out = {}
    for p in (ROOT / 'story/base/zones').glob('*/s*'):
        parts = p.name.split('-')[1:]
        for s in parts:
            if s.isdigit():
                out.setdefault(int(s), p.parent.name.replace('-', ' ').upper())
    return out


def run(cmd, log, env=None, timeout=None):
    with open(log, 'a') as f:
        f.write('$ ' + ' '.join(map(str, cmd)) + '\n')
        f.flush()
        return subprocess.run(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, env=env, timeout=timeout).returncode


def referee_check(a, pkg, kit, run_dir, seed, log):
    """the referee's replay of one client's fight on the kit (set up for the match), reading only disc.sectors: 'ok'
    or the failure line"""
    d = pkg / 'check' / f'{kit.stem}-{run_dir.parent.name}-{run_dir.name}'
    d.mkdir(parents=True, exist_ok=True)
    for name, src in (('b2p.wasm', pkg / 'b2p.wasm'), ('start.img', kit)):
        (d / name).unlink(missing_ok=True)
        (d / name).symlink_to(src.resolve())
    env = dict(os.environ, DW_REFEREE_DIR=str(d), DW_REFEREE_RUN=str(run_dir), DW_REFEREE_SETUP='1',
               DW_REFEREE_SEED=hex(seed), DW_REFEREE_DISC=str(pkg / 'disc.sectors'))
    r = subprocess.run(['go', 'test', '-count=1', '-run', 'TestOnlineFightIsTheGames', '-v', './referee'],
                       cwd=ROOT / 'server/online', env=env, capture_output=True, text=True)
    with open(log, 'a') as f:
        f.write(f'$ referee {run_dir}\n{r.stdout}{r.stderr}')
    if r.returncode == 0 and '--- PASS' in r.stdout:
        return 'ok'
    lines = [l.strip() for l in (r.stdout + r.stderr).splitlines() if 'tick' in l or 'FAIL' in l or 'SKIP' in l]
    return lines[0] if lines else f'go test exit {r.returncode}'


def pair_run(a, out, log, screen, species, pair, port, ram0):
    """one match on two clients, dressed in PAIR: None, or why it failed; its row (ticks, end, the match's arena)"""
    (a.reuse and (out / 'A/ram0.bin' if ram0 else out / 'A/hashes.txt').exists() and (out / 'B/hashes.txt').exists()) or run(
        [sys.executable, PAIR, 'pair', a.disc, '--exe', a.exe, '--out', out, '--screen', screen, '--species', species,
         '--fighters', *fighters(pair), '--limit', a.limit, '--seed', a.seed, *(['--ram0'] if ram0 else []),
         '--no-rand-count', '--port', port, '--timeout', a.timeout], log, timeout=a.timeout * 2 + 600)
    try:
        ca = json.loads((out / 'A/client.json').read_text())
        cb = json.loads((out / 'B/client.json').read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return 'no fight: ' + next((l for l in reversed(log.read_text().splitlines()) if 'Error' in l), 'see log'), {}
    if ca.get('error') or cb.get('error'):
        return 'client: ' + (ca.get('error') or cb.get('error')), {}
    ha, hb = (out / 'A/hashes.txt').read_text().split(), (out / 'B/hashes.txt').read_text().split()
    arena_bytes = bytes.fromhex(ca['match'])[15:15 + ARENA_LEN]
    row = dict(pair=list(pair), arena_hex=arena_bytes.hex(), ticks=[len(ha), len(hb)],
               end=[ca.get('end'), cb.get('end')], last=ca.get('last'))
    if not (ha == hb and ca.get('end') == cb.get('end') and len(ca.get('end') or []) == 1):
        return 'the two clients differ', row
    return None, row


def arena(a, pkg, spec, index):
    screen, species = (int(x) for x in spec.split(':')[:2])
    name = f's{screen}'
    out = a.runs.resolve() / name
    log = a.runs.resolve() / f'{name}.log'
    row = dict(arena=name, screen=screen, species=species)
    if out.exists() and not a.reuse:
        shutil.rmtree(out)
    port = a.port + 10 * index
    why, kit_row = pair_run(a, out / 'kit', log, screen, species, KIT_PAIRS[index % len(KIT_PAIRS)], port, True)
    row.update(kit_row)
    if why:
        row['failed'] = why
        return row
    arena_bytes = bytes.fromhex(row['arena_hex'])
    row['wild'] = json.loads((out / 'kit/A/client.json').read_text()).get('wild', -1)  # what both walk into
    why, row['cross'] = pair_run(a, out / 'cross', log, screen, species, CROSS_PAIRS[index % len(CROSS_PAIRS)], port, False)
    if why:
        row['failed'] = 'second pair: ' + why
        return row
    # the kit: A's RAM at tick 0, its pointers rewritten for the module
    w = pkg / 'scratch' / name
    (w / 'ref').mkdir(parents=True, exist_ok=True)
    for f in ('b2.wasm', 'b.map'):
        (w / f).unlink(missing_ok=True)
        (w / f).symlink_to((pkg / 'scratch/module' / f).resolve())
    if run([sys.executable, TRIAGE / 'snapshot_symbols.py', str(a.exe) + '.elf', out / 'kit/A/ram0.bin', w / 'ref/syms.json'], log) or \
            run(['node', TRIAGE / 'online_image.mjs', w, out / 'kit/A/ram0.bin', w / 'b2p'], log):
        row['failed'] = 'kit image'
        return row
    key = kit_key(arena_bytes)
    kit = pkg / f'kit-{key:08x}.img'
    shutil.copyfile(w / 'b2p.img', kit)
    row.update(kit=kit.name, kit_bytes=kit.stat().st_size,
               module_sha1=hashlib.sha1((w / 'b2p.wasm').read_bytes()).hexdigest())
    if not (pkg / 'b2p.wasm').exists():
        shutil.copyfile(w / 'b2p.wasm', pkg / 'b2p.wasm')
    shutil.rmtree(w, ignore_errors=True)
    return row


def survey(a, pkg, row):
    """TestListPartners on this screen's kit: the partners it dresses (and why the others not) and the disc sectors
    read, from the whole .bin"""
    d = pkg / 'check' / f'survey-{row["arena"]}'
    d.mkdir(parents=True, exist_ok=True)
    for name, src in (('b2p.wasm', pkg / 'b2p.wasm'), ('start.img', pkg / row['kit'])):
        (d / name).unlink(missing_ok=True)
        (d / name).symlink_to(src.resolve())
    env = dict(os.environ, DW_REFEREE_DIR=str(d), DW_REFEREE_PARTNERS=str(d / 'partners.json'),
               DW_REFEREE_DISC=str(a.disc.resolve().with_suffix('.bin')), DW_REFEREE_ARENA=row['arena_hex'],
               DW_REFEREE_READS=str(d / 'reads.txt'))
    r = subprocess.run(['go', 'test', '-count=1', '-timeout', '2h', '-run', 'TestListPartners', '-v', './referee'],
                       cwd=ROOT / 'server/online', env=env, capture_output=True, text=True)
    (a.runs.resolve() / f'{row["arena"]}-survey.log').write_text(r.stdout + r.stderr)
    if r.returncode != 0:
        return None, None, {}
    why = {}
    for l in r.stdout.splitlines():
        if 'not dressed:' in l:
            sp = l.split('species ', 1)[1].split(':', 1)[0]
            why[int(sp)] = l.split('not dressed:', 1)[1].strip()
    reads = [tuple(map(int, l.split())) for l in (d / 'reads.txt').read_text().splitlines() if l.strip()]
    return json.loads((d / 'partners.json').read_text()), reads, why


def disc_files(bin_path):
    """[(first sector, sectors, path)] of the disc's files (ISO 9660)"""
    sys.path.insert(0, str(ROOT / 'tools'))
    import isolist
    img = isolist.Img(bin_path)
    pvd = img.data(16)
    root = pvd[156:190]
    out = []
    isolist.walk(img, struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '', out)
    return sorted((f['lba'], f['sectors'], f['path']) for f in out)


def write_disc(a, pkg, reads):
    """disc.sectors (referee/disc.go): every disc file the dresses read, whole; returns the files"""
    bin_path = a.disc.resolve().with_suffix('.bin')
    files = disc_files(bin_path)
    want = {}
    for lba, n in reads:
        for s in range(lba, lba + max(n, 1)):
            f = next((f for f in files if f[0] <= s < f[0] + max(f[1], 1)), None)
            if f is None:
                sys.exit(f'sector {s} read by a dress is in no file of the disc')
            want[f[0]] = f
    ext = sorted(want.values())
    with open(bin_path, 'rb') as src, open(pkg / 'disc.sectors', 'wb') as out:
        out.write(b'HZSECT01' + struct.pack('<I', len(ext)))
        for lba, n, _ in ext:
            out.write(struct.pack('<II', lba, n))
        for lba, n, _ in ext:
            for s in range(lba, lba + n):
                src.seek(s * 2352 + 24)
                out.write(src.read(2048))
    return [p for _, _, p in ext]


def header(rows):
    sp, sc = species_names(), screen_names()
    out = []
    for r in rows:
        if r.get('failed'):
            continue
        b = bytes.fromhex(r['arena_hex'])
        lines = [', '.join(f'0x{x:02x}' for x in b[i:i + 20]) for i in range(0, len(b), 20)]
        where = sc.get(r['screen'], f'SCREEN {r["screen"]}')
        k = b[6] << 8 | b[7]  # the kit's own partner: only a place, the server puts each player's partner in
        out.append(f'  {{"{where.split()[-1]} {r["screen"]}", "{sp.get(k, k).upper()}", '
                   f'"{sp.get(r["wild"], r["wild"]).upper()}", "{where}", {{\n    ' + ',\n    '.join(lines) + '}},')
    return '\n'.join(out) + '\n'


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('disc', type=Path)
    p.add_argument('arenas', nargs='+', help='SCREEN:SPECIES (the partner both players bring)')
    p.add_argument('--exe', required=True, type=Path, help="the build's SLUS_010.32 (its .elf beside it)")
    p.add_argument('--decomp', type=Path, help='the build\'s decomp tree (build/decomp-dev), for the combat module')
    p.add_argument('--out', required=True, type=Path, help='the package folder (online-server -referee-dir)')
    p.add_argument('--runs', required=True, type=Path, help='where each arena\'s pair run goes')
    p.add_argument('--limit', type=int, default=300, help="each check match's tick limit")
    p.add_argument('--seed', type=lambda s: int(s, 0), default=0x1234567)
    p.add_argument('--jobs', type=int, default=2, help='arenas at once (two emulators each)')
    p.add_argument('--port', type=int, default=39811)
    p.add_argument('--timeout', type=float, default=1500)
    p.add_argument('--reuse', action='store_true', help='keep pair runs already in RUNS')
    a = p.parse_args()
    pkg = a.out.resolve()
    pkg.mkdir(parents=True, exist_ok=True)
    a.runs.mkdir(parents=True, exist_ok=True)
    mod = pkg / 'scratch/module'
    # a module left by an earlier run is kept only while it is of this tree's battle code: one of older sources keeps
    # proving kits (the referee starts from the kit, not from BTL_onlineBegin) but carries the old battle stamp, and a
    # real server then ends every match with ReasonVersion
    if a.decomp and (mod / 'b2.wasm').exists():
        have, want = mod / 'gen/online_stamp.h', a.decomp / 'build/us/psx/generated/online_stamp.h'
        if want.exists() and (not have.exists() or have.read_text() != want.read_text()):
            print('the combat module in PKG/scratch is of other sources: built again', flush=True)
            shutil.rmtree(mod)
    if (mod / 'b2.wasm').exists() and any(f.stat().st_mtime > (mod / 'b2.wasm').stat().st_mtime
                                          for f in [*TRIAGE.glob('*.c'), TRIAGE / 'bootstrap.sh']):
        print('the module harness changed since the combat module was built: built again', flush=True)
        shutil.rmtree(mod)
    if not (mod / 'b2.wasm').exists():
        if not a.decomp:
            sys.exit('no combat module in PKG/scratch/module: give --decomp')
        mod.mkdir(parents=True, exist_ok=True)
        if not (TRIAGE / 'gen/libgte_tables.h').exists():  # libgte's tables from the disc's code (git-ignored), once
            run([sys.executable, TRIAGE / 'gen_libgte_tables.py', a.decomp.resolve() / 'asm/us/main', TRIAGE / 'gen'],
                pkg / 'module.log')
        # its exit code is the last grep's (no link error found: 1); the module is there or not
        run(['sh', TRIAGE / 'bootstrap.sh', a.decomp.resolve(), mod], pkg / 'module.log')
        if not (mod / 'b2.wasm').exists():
            sys.exit(f'bootstrap.sh failed: {pkg / "module.log"}')
    (pkg / 'b2p.wasm').unlink(missing_ok=True)
    (pkg / 'disc.sectors').unlink(missing_ok=True)
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(lambda t: arena(a, pkg, t[1], t[0]), enumerate(a.arenas)))
        # the test host's walk and its game_state pokes fail now and then on an arena that is proven on the next try:
        # one fresh try for those (a fight that ran and differed is not retried)
        again = [i for i, r in enumerate(rows) if r.get('failed', '').removeprefix('second pair: ').startswith(('no fight', 'client:'))]
        for i in again:
            shutil.rmtree(a.runs.resolve() / rows[i]['arena'], ignore_errors=True)
        for i, r in zip(again, ex.map(lambda i: arena(a, pkg, a.arenas[i], i), again)):
            r['tries'] = 2
            rows[i] = r
    shas = {r['module_sha1'] for r in rows if 'module_sha1' in r}
    if len(shas) > 1:
        sys.exit(f'the module differs between arenas: {shas}')
    # the partners every kit dresses, and the disc files they read
    made = [r for r in rows if r.get('kit')]
    with cf.ThreadPoolExecutor(max(1, a.jobs)) as ex:
        surveys = list(ex.map(lambda r: survey(a, pkg, r), made))
    partners, reads, exceptions = None, set(), {}
    for r, (plist, rd, why) in zip(made, surveys):
        if plist is None:
            r['failed'] = 'partner survey failed'
            continue
        reads.update(rd)
        have = {p['species']: p for p in plist}
        partners = have if partners is None else {s: p for s, p in partners.items() if s in have}
        for s, w in why.items():
            exceptions.setdefault(s, f's{r["screen"]}: {w}')
    names = species_names()
    # a species the data makes a partner (content/species, "partner") that the game's own rule refuses is named too
    for p in sorted((ROOT / 'content/species').glob('*.json')):
        n = p.stem.partition('-')[0]
        if n.isdigit() and int(n) not in (partners or {}) and 'partner' in json.loads(p.read_text()):
            exceptions.setdefault(int(n), 'the game does not take it as a partner (olPartnerSpecies: model or record)')
    plist = [dict(species=s, name=names.get(s, str(s)), moves=p['moves']) for s, p in sorted((partners or {}).items())]
    (pkg / 'partners.json').write_text(json.dumps(plist, indent=1) + '\n')
    files = write_disc(a, pkg, sorted(reads)) if reads else []
    # the referee on every screen's kit: both pairs' clients, from disc.sectors alone
    for r in made:
        if r.get('failed'):
            continue
        out = a.runs.resolve() / r['arena']
        log = a.runs.resolve() / f'{r["arena"]}.log'
        r['referee'] = {f'{p}/{c}': referee_check(a, pkg, pkg / r['kit'], out / p / c, a.seed, log)
                        for p in ('kit', 'cross') for c in 'AB'}
        if any(v != 'ok' for v in r['referee'].values()):
            r['failed'] = 'the referee differs'
    for r in rows:
        if r.get('failed') and r.get('kit'):
            (pkg / r['kit']).unlink(missing_ok=True)
            r.pop('kit')
    stamp_kits(pkg, {r['kit'] for r in rows if r.get('kit')})
    write_manifest(pkg, rows)
    (pkg / 'arenas.json').write_text(json.dumps(dict(arenas=rows, partners=len(plist), disc_files=len(files),
                                                     disc_bytes=(pkg / 'disc.sectors').stat().st_size if files else 0,
                                                     exceptions={str(k): v for k, v in sorted(exceptions.items())}),
                                                indent=2) + '\n')
    print(f'{len(plist)} partners, {len(exceptions)} exceptions, disc.sectors {len(files)} files', flush=True)
    (pkg / 'online_arenas.h').write_text(header(rows))
    for r in rows:
        print(f"{r['arena']}: {r.get('failed') or 'proven'}  pairs {r.get('pair')} {r.get('cross', {}).get('pair')} "
              f"ticks {r.get('ticks')} end {r.get('end')} "
              f"referee {r.get('referee')} {r.get('kit', '')}", flush=True)
    return 0 if all(not r.get('failed') for r in rows) else 1


if __name__ == '__main__':
    sys.exit(main())
