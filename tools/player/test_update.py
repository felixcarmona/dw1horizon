#!/usr/bin/env python3
"""Tests of Horizon Play's updater with no network (tools/player/update.c, docs/player.md).

    python3 tools/player/test_update.py PATH/TO/horizon-play

Needs the `zstd` command. Builds small synthetic discs (16 MB of random 2352-byte sectors, later releases moving and
changing some), makes the deltas with `zstd -19 --long=31 --patch-from`, writes a horizon-update.txt by hand, and runs
`horizon-play --update-selftest MANIFEST DIR OLD_DISC OUT_DISC` for: a chain of two patches, a shortcut edge (the
shortest path wins), a disc already at the latest, a disc nobody published, a corrupted patch, a wrong checksum in the
manifest. Then the swap (`--update-swap-selftest`): a fake install folder gets the new disc and program files, the old
disc and a locked-looking file go aside as `.hzold`, and the saves beside it are untouched.
"""
import hashlib
import os, time
import random
import shutil
import subprocess
import sys
import tempfile

SECTOR = 2352
SECTORS = 7000   # about 16.5 MB


def sha(data, algo='sha1'):
    return hashlib.new(algo, data).hexdigest()


def make_discs(rng):
    base = [rng.randbytes(SECTOR) for _ in range(SECTORS)]
    a = list(base)
    b = list(base)
    b[1000:1300] = base[4000:4300]                    # sectors moved
    b[4000:4300] = base[1000:1300]
    for i in range(200, 260):
        b[i] = rng.randbytes(SECTOR)                  # changed
    c = list(b)
    c[5000:5100], c[6000:6100] = b[6000:6100], b[5000:5100]
    for i in range(10, 50):
        c[i] = rng.randbytes(SECTOR)
    return [b''.join(x) for x in (a, b, c)]


def zstd_patch(old, new, out):
    subprocess.run(['zstd', '-q', '-19', '--long=31', '-f', f'--patch-from={old}', new, '-o', out], check=True)


def write_manifest(path, latest, edges, player=None):
    lines = ['horizon-update 1', f'latest {latest}']
    for e in edges:
        lines.append('edge ' + ' '.join(str(x) for x in e))
    if player:
        lines.append('player ' + ' '.join(str(x) for x in player))
    with open(path, 'w', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


def selftest(exe, manifest, assets, old, out):
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([exe, '--update-selftest', manifest, assets, old, out], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    if len(sys.argv) != 2 or not shutil.which('zstd'):
        sys.exit(__doc__)
    exe = os.path.abspath(sys.argv[1])
    rng = random.Random(1969)
    failures = []

    def check(name, cond, detail=''):
        print(('ok   ' if cond else 'FAIL ') + name + (('  ' + detail.strip().replace('\n', ' | ')) if detail and not cond else ''))
        if not cond:
            failures.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        t = lambda *p: os.path.join(tmp, *p)
        os.makedirs(t('assets'))
        discs = make_discs(rng)
        names = ['a.bin', 'b.bin', 'c.bin']
        for n, d in zip(names, discs):
            with open(t(n), 'wb') as f:
                f.write(d)
        h = [sha(d) for d in discs]
        for src, dst in ((0, 1), (1, 2), (0, 2)):
            zstd_patch(t(names[src]), t(names[dst]), t('assets', f'update-{src}{dst}.zst'))

        def edge(src, dst, version, tag, bad_sha=False):
            data = open(t('assets', f'update-{src}{dst}.zst'), 'rb').read()
            return (h[src], h[dst], version, f'update-{src}{dst}.zst', len(data),
                    '0' * 64 if bad_sha else sha(data, 'sha256'), tag)

        # a chain of two patches: A to B (0.0.2) to C (0.0.3)
        write_manifest(t('chain.txt'), '0.0.3', [edge(0, 1, '0.0.2', 'v0.0.2'), edge(1, 2, '0.0.3', 'v0.0.3')])
        rc, out = selftest(exe, t('chain.txt'), t('assets'), t('a.bin'), t('out.bin'))
        check('chain of two patches applies', rc == 0 and '2 step(s)' in out, out)
        check('chain result is byte for byte the latest disc', os.path.exists(t('out.bin')) and open(t('out.bin'), 'rb').read() == discs[2])
        check('no work files are left beside the result', sorted(os.listdir(tmp)) == sorted(
            ['assets', 'a.bin', 'b.bin', 'c.bin', 'chain.txt', 'out.bin']), str(sorted(os.listdir(tmp))))

        # the shortcut A to C is taken instead of the chain
        write_manifest(t('short.txt'), '0.0.3', [edge(0, 1, '0.0.2', 'v0.0.2'), edge(1, 2, '0.0.3', 'v0.0.3'),
                                                   edge(0, 2, '0.0.3', 'v0.0.3')])
        rc, out = selftest(exe, t('short.txt'), t('assets'), t('a.bin'), t('out.bin'))
        check('the shortcut is the shortest path', rc == 0 and '1 step(s)' in out and open(t('out.bin'), 'rb').read() == discs[2], out)

        # starting from B: one patch
        rc, out = selftest(exe, t('chain.txt'), t('assets'), t('b.bin'), t('out.bin'))
        check('from the middle disc: one patch', rc == 0 and '1 step(s)' in out and open(t('out.bin'), 'rb').read() == discs[2], out)

        # already the latest: nothing to do
        rc, out = selftest(exe, t('chain.txt'), t('assets'), t('c.bin'), t('out.bin'))
        check('a disc already at the latest needs no steps', rc == 0 and '0 step(s)' in out and not os.path.exists(t('out.bin')), out)

        # a disc that is none of ours
        with open(t('x.bin'), 'wb') as f:
            f.write(rng.randbytes(SECTOR * 50))
        rc, out = selftest(exe, t('chain.txt'), t('assets'), t('x.bin'), t('out.bin'))
        check('an unknown disc has no path', rc == 3 and 'no path' in out and not os.path.exists(t('out.bin')), out)

        # a corrupted patch (one byte flipped): refused by its checksum, nothing written
        os.makedirs(t('bad'))
        for f in os.listdir(t('assets')):
            shutil.copy(t('assets', f), t('bad', f))
        data = bytearray(open(t('bad', 'update-01.zst'), 'rb').read())
        data[len(data) // 2] ^= 0x55
        open(t('bad', 'update-01.zst'), 'wb').write(data)
        rc, out = selftest(exe, t('chain.txt'), t('bad'), t('a.bin'), t('out.bin'))
        check('a corrupted patch is refused', rc != 0 and not os.path.exists(t('out.bin')), out)

        # a patch that passes its checksum but yields another disc: the SHA-1 check refuses it
        write_manifest(t('wrong.txt'), '0.0.3', [(h[0], h[2], '0.0.3', 'update-01.zst', os.path.getsize(t('assets', 'update-01.zst')),
                                                   sha(open(t('assets', 'update-01.zst'), 'rb').read(), 'sha256'), 'v0.0.3')])
        rc, out = selftest(exe, t('wrong.txt'), t('assets'), t('a.bin'), t('out.bin'))
        check('a result that is not the recorded disc is refused', rc != 0 and not os.path.exists(t('out.bin')), out)

        # a wrong checksum in the manifest
        write_manifest(t('sum.txt'), '0.0.3', [edge(0, 2, '0.0.3', 'v0.0.3', bad_sha=True)])
        rc, out = selftest(exe, t('sum.txt'), t('assets'), t('a.bin'), t('out.bin'))
        check('a wrong checksum in the manifest is refused', rc != 0 and not os.path.exists(t('out.bin')), out)

        # a manifest that is not one
        open(t('junk.txt'), 'w').write('hello\n')
        rc, out = selftest(exe, t('junk.txt'), t('assets'), t('a.bin'), t('out.bin'))
        check('a damaged manifest is refused', rc != 0, out)

        # committing chain (what the app does): each verified disc replaces the current one at once
        os.makedirs(t('inst2'))
        disc2 = t('inst2', 'd.bin')
        shutil.copy(t('a.bin'), disc2)
        os.makedirs(t('bad2'))
        for f in os.listdir(t('assets')):
            shutil.copy(t('assets', f), t('bad2', f))
        data = bytearray(open(t('assets', 'update-12.zst'), 'rb').read())
        data[len(data) // 2] ^= 0x55
        open(t('bad2', 'update-12.zst'), 'wb').write(data)
        r = subprocess.run([exe, '--update-selftest-commit', t('chain.txt'), t('bad2'), disc2], capture_output=True, text=True)
        check('step 2 failing is an error', r.returncode != 0, r.stdout + r.stderr)
        check('step 1 stays in place, the disc is playable', open(disc2, 'rb').read() == discs[1] and 'reached 0.0.2' in r.stdout,
              r.stdout)
        check('a failed step leaves no other files', sorted(os.listdir(t('inst2'))) == ['d.bin'], str(os.listdir(t('inst2'))))
        r = subprocess.run([exe, '--update-selftest-commit', t('chain.txt'), t('assets'), disc2], capture_output=True, text=True)
        check('the retry re-plans from the disc and finishes', r.returncode == 0 and '1 step(s)' in r.stdout
              and open(disc2, 'rb').read() == discs[2], r.stdout + r.stderr)
        shutil.copy(t('a.bin'), disc2)
        r = subprocess.run([exe, '--update-selftest-commit', t('chain.txt'), t('assets'), disc2], capture_output=True, text=True)
        peak = [int(x.split()[1].rstrip(',')) for x in r.stdout.split('committed')[1].split(',') if x.strip().startswith('peak')]
        discsize = len(discs[0])
        check('the chain commits both steps', r.returncode == 0 and 'committed 2' in r.stdout and open(disc2, 'rb').read() == discs[2], r.stdout)
        check('the peak is two discs, not three', peak and peak[0] <= 2 * discsize + 4096 and peak[0] > discsize, r.stdout)

        # the swap: a fake install with the program, the disc and (beside it) saves
        inst, stage = t('install'), t('stage', 'Horizon Play')
        os.makedirs(os.path.join(inst, 'system'))
        os.makedirs(os.path.join(stage, 'system'))
        for rel, text in (('horizon-play', 'old program'), ('swanstation.so', 'old core'), ('system/openbios.bin', 'old bios'),
                          ('keep.txt', 'not part of the update')):
            open(os.path.join(inst, rel), 'w').write(text)
        for rel, text in (('horizon-play', 'new program'), ('swanstation.so', 'new core'), ('system/openbios.bin', 'new bios'),
                          ('NOTICE.txt', 'new file')):
            open(os.path.join(stage, rel), 'w').write(text)
        os.makedirs(t('saves'))
        open(t('saves', 'duckstation_shared_card_1.mcd'), 'wb').write(b'MC' + bytes(100))
        disc = os.path.join(inst, 'Digimon World Horizon.bin')
        shutil.copy(t('a.bin'), disc)
        shutil.copy(t('c.bin'), disc + '.new')
        # a file the system will not let be replaced is simulated by nothing here: this tests the plain path and cleanup
        # (the stage folder is the one folder inside the unpacked archive, as the program finds it)
        r = subprocess.run([exe, '--update-swap-selftest', stage, inst, disc + '.new', disc], capture_output=True, text=True)
        check('the swap reports success', r.returncode == 0, r.stdout + r.stderr)
        check('the disc is the new one', open(disc, 'rb').read() == discs[2])
        check('the old disc waits as .hzold', os.path.exists(disc + '.hzold') and open(disc + '.hzold', 'rb').read() == discs[0])
        check('the program files are new', all(open(os.path.join(inst, p)).read().startswith('new') for p in
                                              ('horizon-play', 'swanstation.so', 'system/openbios.bin', 'NOTICE.txt')))
        check('other files and the saves are untouched', open(os.path.join(inst, 'keep.txt')).read() == 'not part of the update'
              and open(t('saves', 'duckstation_shared_card_1.mcd'), 'rb').read() == b'MC' + bytes(100))
        check('the stage folder is gone', not os.path.exists(stage))
        open(os.path.join(inst, 'system', 'x.dll.hzold'), 'w').write('left from an update')
        r = subprocess.run([exe, '--update-cleanup-selftest', inst], capture_output=True, text=True)
        check('the next start removes what was set aside', r.returncode == 0 and not os.path.exists(disc + '.hzold')
              and not os.path.exists(os.path.join(inst, 'system', 'x.dll.hzold')) and os.path.exists(disc), r.stdout + r.stderr)

    # a program that is never closed: a later check finds a newer release and the popup comes again
    with tempfile.TemporaryDirectory() as d:
        mf = os.path.join(d, 'horizon-update.txt')
        write_manifest(mf, '0.0.5', [])
        p = subprocess.Popen([exe, '--newver-selftest', d, '6', '1'], stdout=subprocess.PIPE, text=True)
        time.sleep(2.5)
        write_manifest(mf, '0.0.6', [])
        out = p.communicate()[0].split('\n')
        check('the popup shows once for a found release, again for a newer one found by a later check',
              [l for l in out if l] == ['popup v0.0.5', 'popup v0.0.6'], str(out))

    print('\n%s' % ('all passed' if not failures else 'FAILED: ' + ', '.join(failures)))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
