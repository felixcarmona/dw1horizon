"""A translated-sign copy of a .MAP must carry the same Digimon, warps, collision and sprites as the map the disc carries.

  python3 tools/check_sign_copies.py BUILD_DIR     (a derive output folder, e.g. build/wtif)

Every OUT/lang-signs/<lang>/<disc path>.MAP (and lang-signs-base for the original story) is compared with the map it was
pasted from: the story step's copy (story-maps/<disc path>) when the story compiler made the map, else the balance step's
(balance-maps/<disc path>, the Digimon lists of content/maps). The copy may differ in its sprites (the translated signs)
but not in anything else (Digimon, warps, collision, sprites): a copy made from the disc's own file put the original list back, so a rival
scripted into a slot never appeared (Myotismon on screens 168-179 with MAP SIGNS = TRANSLATED).
Exit 1 and one line per map and language that differs.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dwmap  # noqa: E402

PASSES = (('lang-signs', 'dws', ''), ('lang-signs-base', 'base', 'base'))


def table(path):
    """every part of the map but its pictures (tims: where the translated signs go)"""
    m = dwmap.MapFile(open(path, 'rb').read())
    return {k: v for k, v in vars(m).items() if k != 'tims'}


def reference(build, story, rel):
    """The file the sign copy of rel was made from (None: the disc's own, nothing to compare)"""
    for folder in (os.path.join(build, story, 'story-maps') if story else os.path.join(build, 'story-maps'),
                   os.path.join(build, 'balance-maps', story, 'maps')):
        p = os.path.join(folder, rel)
        if os.path.isfile(p):
            return p
    return None


def differences(build):
    """[(pass folder, language, disc path, what differs)] over every sign copy of a .MAP in build"""
    out = []
    for folder, _, story in PASSES:
        root = os.path.join(build, folder)
        if not os.path.isdir(root):
            continue
        for lang in sorted(os.listdir(root)):
            base = os.path.join(root, lang)
            if not os.path.isdir(base):
                continue
            for d, _, names in os.walk(base):
                for n in sorted(names):
                    if not n.endswith('.MAP'):
                        continue
                    rel = os.path.relpath(os.path.join(d, n), base)
                    ref = reference(build, story, rel)
                    if ref is None:
                        continue
                    a, b = table(ref), table(os.path.join(d, n))
                    for what in a:
                        if a[what] != b[what]:
                            out.append((folder, lang, rel, what))
    return out


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    diffs = differences(argv[1])
    for folder, lang, rel, what in diffs:
        print(f'{folder}/{lang}/{rel}: {what} differ from the map the disc carries')
    n = len({(f, r) for f, _, r, _ in diffs})
    print(f'{len(diffs)} sign copies differ ({n} maps)' if diffs else 'every sign copy of a map keeps everything but its pictures')
    return 1 if diffs else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
