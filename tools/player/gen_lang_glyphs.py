#!/usr/bin/env python3
"""Developer: regenerate tools/player/lang_glyphs.c, the Japanese and Chinese glyphs Horizon Play's menu needs.

Reads the characters of lang_strings.def (the Japanese column, the Chinese column and the two language names) and takes
their 12 x 12 pixel shapes from the committed, SIL OFL licensed Fusion Pixel subsets the game's own fonts use:
tools/font/japanese.txt and tools/font/chinese.json (licences in tools/font/*-license/). Nothing is downloaded.
Usage: python3 tools/player/gen_lang_glyphs.py [--check]   (--check: fail when lang_glyphs.c is out of date)
"""
import json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
FONT = HERE.parent / 'font'
LANGS = ['en', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id']


def parse_def(path=HERE / 'lang_strings.def'):
    rows = []
    for line in path.read_text(encoding='utf8').splitlines():
        m = re.match(r'^(L|S)\(\s*(\w+)\s*,\s*(.*)\)\s*$', line)
        if not m:
            continue
        strs = [s.encode().decode('unicode_escape') if '\\' in s else s
                for s in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(3))]
        if m.group(1) == 'S':
            strs = strs * len(LANGS)
        rows.append((m.group(2), strs))
    return rows


def ja_glyphs():
    out, cur = {}, None
    for line in (FONT / 'japanese.txt').read_text(encoding='utf8').splitlines():
        if line.startswith('glyph '):
            cur = line.split(' ')[1]; out[cur] = []
        elif cur and line and not line.startswith(';') and len(out[cur]) < 11:
            out[cur].append(line)
    return {c: r for c, r in out.items() if len(r) == 11 and all(len(x) == 12 for x in r)}


EXTRA = HERE / 'lang_glyphs_zh_extra.json'   # the few more shapes the menu needs, from the same release's BDF


def zh_glyphs():
    d = json.load(open(FONT / 'chinese.json', encoding='utf8'))['glyphs']
    out = {}
    for c, v in d.items():
        rows = v[1:]
        if len(rows) == 12:
            out[c] = [''.join('#' if not (r >> (15 - i)) & 1 else '.' for i in range(12)) for r in rows]
    if EXTRA.exists():
        out.update(json.loads(EXTRA.read_text(encoding='utf8'))['glyphs'])
    return out


def import_zh_extra(bdf_path):
    """Developer: the Chinese characters the menu needs that tools/font/chinese.json lacks, from the release's
    fusion-pixel-12px-monospaced-zh_hans.bdf (the file tools/font/chinese-license/source.json pins; sha256 checked)."""
    import hashlib
    raw = pathlib.Path(bdf_path).read_bytes()
    pinned = json.loads((FONT / 'chinese-license/source.json').read_text())['sha256']
    if hashlib.sha256(raw).hexdigest() != pinned:
        raise SystemExit('not the pinned font file')
    bdf = raw.decode('utf8')
    asc = int(re.search(r'^FONT_ASCENT (\d+)', bdf, re.M)[1])
    have = zh_glyphs()
    _, zh_need = needed(parse_def())
    out = {}
    for blk in bdf.split('STARTCHAR ')[1:]:
        ch = chr(int(re.search(r'^ENCODING (\d+)', blk, re.M)[1]))
        if ch not in zh_need or ch in have:
            continue
        w, h, x, y = map(int, re.search(r'^BBX (-?\d+) (-?\d+) (-?\d+) (-?\d+)', blk, re.M).groups())
        rows = blk.split('BITMAP\n', 1)[1].split('ENDCHAR')[0].split()
        cv = [['.'] * 12 for _ in range(12)]
        for r, b in enumerate(rows):
            v = int(b, 16)
            for c in range(w):
                if v & (1 << ((w + 7) // 8 * 8 - c - 1)):
                    cv[asc - y - h + r][x + c] = '#'
        out[ch] = [''.join(r) for r in cv]
    EXTRA.write_text(json.dumps({'_license': 'SIL-OFL-1.1; see tools/font/chinese-license/',
                                 '_source': 'fusion-pixel-12px-monospaced-zh_hans.bdf, release 2026.10.25, sha256 ' + pinned,
                                 'glyphs': out}, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    print('wrote', EXTRA, len(out), 'glyphs')


def needed(rows):
    ja, zh = set(), set()
    for key, s in rows:
        if key.startswith('MB_'):
            continue
        ja |= {c for c in s[6] if ord(c) > 0x24F}   # (the Latin letters with accents are the Latin font's)
        zh |= {c for c in s[8] if ord(c) > 0x24F}
    ja |= set('日本語'); zh |= set('中文')
    # the Japanese button names and the like use only what is above; punctuation of the Latin columns is drawn by the Latin font
    return sorted(ja), sorted(zh)


def build():
    rows = parse_def()
    ja_need, zh_need = needed(rows)
    jg, zg = ja_glyphs(), zh_glyphs()
    missing = [('ja', c) for c in ja_need if c not in jg] + [('zh', c) for c in zh_need if c not in zg]
    if missing:
        raise SystemExit('no font shape for: ' + ' '.join('%s:%s' % m for m in missing))
    ent = {}
    def bits(r):
        r = list(r) + ['.' * 12] * (12 - len(r))
        return tuple(int(x.replace('#', '1').replace('.', '0'), 2) for x in r)
    for c in ja_need: ent.setdefault((c, bits(jg[c])), 0); ent[(c, bits(jg[c]))] |= 1
    for c in zh_need: ent.setdefault((c, bits(zg[c])), 0); ent[(c, bits(zg[c]))] |= 2
    lines = ['/* Generated by tools/player/gen_lang_glyphs.py from lang_strings.def: do not edit.',
             ' * 12 x 12 shapes from Fusion Pixel (SIL OFL 1.1; tools/font/japanese-license, chinese-license).',
             ' * cls: 1 Japanese, 2 Chinese, 3 both. Rows are 12 bits, the leftmost pixel the highest bit. */',
             '#include "lang.h"', '', 'const LangGlyph lang_cjk[] = {']
    for (c, b), cls in sorted(ent.items(), key=lambda kv: (ord(kv[0][0]), kv[0][1])):
        lines.append('  {0x%X, %d, {%s}},  /* %s */' % (ord(c), cls, ','.join('0x%03X' % x for x in b), c))
    lines += ['};', 'const int lang_cjk_count = %d;' % len(ent), '']
    return '\n'.join(lines)


if __name__ == '__main__':
    if '--import-zh' in sys.argv:
        import_zh_extra(sys.argv[sys.argv.index('--import-zh') + 1]); sys.exit(0)
    text = build()
    out = HERE / 'lang_glyphs.c'
    if '--check' in sys.argv:
        if not out.exists() or out.read_text(encoding='utf8') != text:
            raise SystemExit('lang_glyphs.c is out of date: run tools/player/gen_lang_glyphs.py')
    else:
        out.write_text(text, encoding='utf8')
        print('wrote', out, text.count('\n  {'), 'glyphs')
