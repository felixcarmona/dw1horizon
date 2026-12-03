#!/usr/bin/env python3
"""Tests of Horizon Play's languages (docs/player.md, "Languages"):
    python3 tools/player/test_lang.py [PATH_TO_horizon-play]
Every text exists in all ten languages, the printf fields agree, every character is in the font the overlay draws
with, lang_glyphs.c is current, and (with the program) the language choice, the locale names and the memory card
parsing work (--lang-selftest)."""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_lang_glyphs as gen

LANGS = ['en', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id']
failures = []


def check(name, ok, detail=''):
    print(('  ok    ' if ok else '  FAIL  ') + name + ('' if ok or not detail else '   -> ' + str(detail)[:300]))
    if not ok:
        failures.append(name)


def specs(s):
    return sorted(re.findall(r'%[-+ 0#]*\d*(?:\.\d+)?[a-zA-Z]', s.replace('%%', '')))


def latin_font():
    src = (HERE / 'overlay.c').read_text(encoding='utf8')
    font = src[src.index('font[] = {'):src.index('composed[] = {')]
    have = set()
    for m in re.finditer(r"\{\s*(?:'(\\?.)'|(0x[0-9A-Fa-f]+))\s*(?:/\*[^*]*\*/)?\s*,\s*\{", font):
        have.add(ord(m.group(1)[-1]) if m.group(1) else int(m.group(2), 16))
    comp = src[src.index('composed[] = {'):]
    comp = comp[:comp.index('};')]
    have |= {int(x, 16) for x in re.findall(r'\{(0x[0-9A-Fa-f]+),', comp)}
    return have


def upper(cp):
    if 0x61 <= cp <= 0x7A or (0xE0 <= cp <= 0xFE and cp != 0xF7):
        return cp - 32
    return cp


def main():
    rows = gen.parse_def()
    check('the table has rows', len(rows) > 100, len(rows))
    keys = [k for k, _ in rows]
    check('no key twice', len(keys) == len(set(keys)))
    check('every row has ten texts', all(len(s) == len(LANGS) for _, s in rows), [k for k, s in rows if len(s) != len(LANGS)])
    check('no text is empty', all(all(t for t in s) for _, s in rows), [k for k, s in rows if not all(s)])
    bad = [k for k, s in rows if len({tuple(specs(t)) for t in s}) != 1]
    check('printf fields agree in every language', not bad, bad)
    words = re.compile(r'emulator|libretro|swanstation|\bcore\b', re.I)
    check('no word of the inside machinery in a text', not [k for k, s in rows for t in s if words.search(t)])

    have = latin_font()
    cjk = {}
    for m in re.finditer(r'\{0x([0-9A-F]+), (\d),', (HERE / 'lang_glyphs.c').read_text(encoding='utf8')):
        cjk.setdefault(int(m.group(1), 16), set()).add(int(m.group(2)))
    missing, missing_cjk = set(), set()
    for k, s in rows:
        if k.startswith('MB_'):   # the system's message boxes: the system draws them
            continue
        for li, t in enumerate(s):
            for ch in t:
                cp = upper(ord(ch))
                if ch in ' \n':
                    continue
                if cp == 0x2019:
                    cp = ord("'")
                if cp > 0x24F:
                    # the Japanese text and the Chinese text each need their class; the names of the languages are forced
                    want = 1 if (li == 6 or k == 'T_LN_JA') else 2 if (li == 8 or k == 'T_LN_ZH') else 0
                    if not want or not any(c & want for c in cjk.get(cp, ())):
                        missing_cjk.add((k, LANGS[li], ch))
                elif cp not in have:
                    missing.add((k, LANGS[li], ch))
    check('every Latin character is in the font', not missing, sorted(missing)[:8])
    check('every Japanese and Chinese character is in the glyph table', not missing_cjk, sorted(missing_cjk)[:8])
    try:
        gen_text = gen.build()
        check('lang_glyphs.c is current', (HERE / 'lang_glyphs.c').read_text(encoding='utf8') == gen_text)
    except SystemExit as e:
        check('lang_glyphs.c can be generated', False, e)

    if len(sys.argv) > 1:
        r = subprocess.run([sys.argv[1], '--lang-selftest'], capture_output=True, text=True, timeout=60)
        check('the program\'s language self test', r.returncode == 0, r.stdout[-300:])
    print('FAILED: ' + ', '.join(failures) if failures else 'all passed')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
