"""Regenerate the Traditional Chinese (Hong Kong) text from the Simplified Chinese banks.

Authoring tool only: OpenCC is NOT a build or player dependency. The converted banks are
committed under text/zh-hant/ (and as zh-hant.json beside each mod bank); the build reads those files.

    python3 -m venv /tmp/zht-venv && /tmp/zht-venv/bin/pip install opencc==1.4.2
    /tmp/zht-venv/bin/python -m tools.chinese_convert            # rewrite the committed files
    /tmp/zht-venv/bin/python -m tools.chinese_convert --check    # fail if they differ from a fresh conversion

Method: OpenCC `s2hk` (Simplified to Traditional with Hong Kong variant forms, using OpenCC's
phrase dictionary), then the OVERRIDES below, applied to the Traditional output. Control codes
(`{...}`, `#X`, `%d`) must come out identical; this is asserted. Translation changes belong in
text/zh-hans (the source of truth) or in OVERRIDES, never in text/zh-hant by hand.
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ESCAPE = re.compile(r'\{[^{}]+\}|#[A-Z]\d*|%[-+0-9.]*[a-zA-Z]')
CJK = re.compile(r'[㐀-鿿]')
HANS, HANT = 'zh-hans', 'zh-hant'

# (Traditional text after s2hk, replacement of the same length, reason). Hong Kong usage was picked wherever
# Mainland and Hong Kong wording differ. Everything s2hk already gets right is not listed.
OVERRIDES = (
    ('數碼寶貝', '數碼暴龍',
     'Digimon: the Hong Kong release is 數碼暴龍 (數碼寶貝 is the Mainland/Taiwan wording)'),
    ('文件城', '檔案城', 'File City: 文件 is a document; the HK computing word for a file is 檔案'),
    ('文件島', '檔案島', 'File Island: 檔案島, as in the Hong Kong Adventure dub'),
    ('軟盤', '軟碟', 'floppy disk (the recovery items): HK says 軟碟, 盤 is Mainland'),
    ('磁盤', '磁碟', 'disk (the attack/defence items): HK says 磁碟'),
    ('光盤', '光碟', 'disc: HK says 光碟'),
    ('內存', '記憶體', 'RAM (the 8 MB notices): HK says 記憶體, 內存 is Mainland; longer, so only for strings that are not wrapped pages'),
    ('冰係', '冰系', 's2hk reads 系 as 關係 in 冰系 (ice type); here it is the type suffix'),
)


def converter():
    try:
        import opencc
    except ImportError:
        sys.exit('OpenCC is needed to regenerate zh-hant (authoring only): pip install opencc==1.4.2 in a throwaway venv')
    return opencc.OpenCC('s2hk')


def text(cc, value):
    out = cc.convert(value)
    for old, new, _ in OVERRIDES:
        out = out.replace(old, new)
    if ESCAPE.findall(out) != ESCAPE.findall(value):
        raise ValueError(f'control codes changed: {value!r}')
    return out


def rows(cc, page):
    """One page of wrapped rows converts as a unit, so a term the wrapping split over two rows is
    still found. Every conversion and override keeps the length, so the rows are cut back as they were."""
    joined = text(cc, ''.join(page))
    if len(joined) != sum(map(len, page)):
        raise ValueError(f'conversion changed the length of {page!r}')
    out, at = [], 0
    for row in page:
        out.append(joined[at:at + len(row)])
        at += len(row)
    return out


def walk(cc, value, key=None):
    if isinstance(value, str):
        # URLs are not Chinese text.
        return value if key == 'source' or value.startswith('http') else text(cc, value)
    if isinstance(value, list):
        if value and all(isinstance(v, str) for v in value):
            return rows(cc, value)
        return [walk(cc, v, key) for v in value]
    if isinstance(value, dict):
        # Glossary `avoid` maps wrong wording to the right one: both sides convert.
        return {(text(cc, k) if CJK.search(k) else k): walk(cc, v, k) for k, v in value.items()}
    return value


def jobs(root=ROOT):
    """(source, destination) pairs: every zh-hans bank that has a zh-hant counterpart."""
    base = root / 'text'
    for p in sorted((base / HANS / 'dialogue').glob('*.json')):
        yield p, base / HANT / 'dialogue' / p.name
    for name in ('names', 'places', 'glossary'):
        yield base / HANS / f'{name}.json', base / HANT / f'{name}.json'
    yield base / f'{HANS}.json', base / f'{HANT}.json'
    for p in sorted((root / 'story/mods').glob(f'*/text/{HANS}.json')):
        yield p, p.with_name(f'{HANT}.json')
    for p in sorted((root / 'story/mods').glob(f'*/arcs/*/wild-screens.{HANS}.json')):
        yield p, p.with_name(f'wild-screens.{HANT}.json')


def catalog(root=ROOT):
    """Baked label wording (tools/localize/chinese_catalog.py) as a flat list, for the glyph repertoire."""
    sys.path.insert(0, str(root))
    from tools.localize.chinese_catalog import texts
    return sorted(set(texts()))


def render(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def outputs(root=ROOT):
    cc = converter()
    for source, dest in jobs(root):
        data = walk(cc, json.loads(source.read_text(encoding='utf-8')))
        if dest.name == 'glossary.json':
            data['_about'] = ('Traditional Chinese (Hong Kong) terminology, converted from the Simplified glossary by '
                              'tools/chinese_convert.py; species spellings follow the Simplified encyclopedia names '
                              'converted to Traditional forms and need native Hong Kong review.')
        yield dest, render(data)
    yield root / 'text' / HANT / 'catalog.json', render(
        {'_about': 'Baked-label wording (tools/localize/chinese_catalog.py) converted for the glyph repertoire; '
                   '"map" gives each Simplified label its Traditional form for the baked art.',
         'texts': [text(cc, t) for t in catalog(root)],
         'map': {t: text(cc, t) for t in catalog(root)}})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true', help='report files that differ from a fresh conversion')
    args = parser.parse_args(argv)
    stale = 0
    for dest, content in outputs():
        current = dest.read_text(encoding='utf-8') if dest.exists() else None
        if current != content:
            stale += 1
            if args.check:
                print('differs:', dest.relative_to(ROOT))
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding='utf-8')
    print(f'{stale} file(s) {"differ" if args.check else "written"}')
    return 1 if (args.check and stale) else 0


if __name__ == '__main__':
    raise SystemExit(main())
