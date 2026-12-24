#!/usr/bin/env python3
"""OPTHELP.BIN: the help the title menu's OPTIONS box shows under its list (docs/mods/options.md "Help box").

The help of each row (what the setting is, then what each of its values does) is written in text/<language>/options-help.json
(text/ours for English) and built into one disc file, ETCDAT/OPTHELP.BIN, with a block for every language: the executable
keeps none of it (its strings are padded to the longest language, and the heap has no room for about 4 KB). The game reads the
block of the language in use (three sectors at sector 3 x language, `modOptHelpLoad`, main_menu.c) when OPTIONS opens and
after any change of a row.

The lines are wrapped here, with the project's measurer, for both fonts (NEW and CLASSIC): a line is at most LINE_MAX pixels
wide in each of them, because the text area is 256 pixels wide and a quad's right edge is an 8-bit u. A row has at most
MAX_LINES lines (the box under the list holds that many under the setting's name).

Source: {"of": "of", "rows": {"JP": {"info": "...", "values": ["text of the first value", ...]}, ...}}. The setting's name
(the row's label) and the values' names (OFF, ON, ...) are those of the language's executable strings (names.json), so the
help always uses the words the row shows. LANGUAGE has no values.

Block (little endian), BLOCK_SECTORS sectors from sector BLOCK_SECTORS x the language's index (include/dw/lang.h order):
  u32 MAGIC, u16 rows, u16 offset of the counter's "of" text (NUL ended), u16 row offsets[rows], then the texts.
  a row: u8 lines, and for each line: u8 indent (pixels), the yellow head and the white tail, each NUL ended.

  options_help.py check [LANG ...]        wrap and measure every language (or the given ones); non-zero when one does not fit
  options_help.py build OUT [--langs a,b] write OPTHELP.BIN
  options_help.py show LANG [ROW]         the wrapped lines of a language
"""
import argparse
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))

from tools.languages import ENGINE, CHINESE  # noqa: E402

# the rows of the OPTIONS box, in the order main_menu.c shows them (MOD_OPT_TEXT); FONT is absent from a build with one font
ROWS = ('JP', 'EVO', 'NEWDIGI', 'NEWCARDS', 'STORY', 'DIFF', 'QUICK', 'STRENGTH', 'WALK', 'WILD', 'COLORS', 'WEATHER',
        'FPS', 'FONT', 'LANG', 'SIGNS', 'CHEATS')
VALUES = {'DIFF': ('EASY', 'NORMAL', 'HARD'), 'FPS': ('AUTO', '60', '20'), 'FONT': ('NEW', 'CLASSIC'), 'LANG': (),
          'SIGNS': ('ORIGINAL', 'TRANSLATED')}
DEFAULT_VALUES = ('OFF', 'ON')
ENGLISH = {'OFF': 'OFF', 'ON': 'ON', 'EASY': 'EASY', 'NORMAL': 'NORMAL', 'HARD': 'HARD', 'AUTO': 'AUTO', '60': '60',
           '20': '20', 'NEW': 'NEW', 'CLASSIC': 'CLASSIC', 'ORIGINAL': 'ORIGINAL', 'TRANSLATED': 'TRANSLATED'}
MAGIC = 0x4C48504F          # "OPHL"
BLOCK_SECTORS = 3
SECTOR = 2048
LINE_MAX = 250              # pixels, shadow included (the text area is 256 wide)
INDENT = 8                  # a value's continuation lines
MAX_LINES = 6
FONTS = ('b', 'classic')    # NEW and CLASSIC; the Chinese languages have the one


def source_dir(lang):
    return os.path.join(ROOT, 'text', 'ours' if lang == 'en' else lang)


def load(lang):
    with open(os.path.join(source_dir(lang), 'options-help.json'), encoding='utf-8') as f:
        return json.load(f)


def value_names(lang):
    """{'OFF': the language's text, ...} of the row values, as the executable's strings have them."""
    names = {}
    for src in (('ours',) if lang == 'en' else ('ours', lang)):
        with open(os.path.join(ROOT, 'text', src, 'names.json'), encoding='utf-8') as f:
            for k, v in json.load(f).items():
                if k.startswith('main.MOD_OPT_STR_'):
                    names[k[len('main.MOD_OPT_STR_'):]] = v
    return {k: names.get(k, ENGLISH[k]) for k in ENGLISH}


def fonts_for(lang):
    return ('b',) if lang in CHINESE else FONTS


def width(text, lang):
    """The widest the text is in the fonts the language can have, the shadow's pixel included."""
    from tools.localize.ui import bounds
    return max(bounds(text, f, lang)[1] for f in fonts_for(lang)) + 1


def missing_glyphs(text, lang):
    """The characters the game's font cannot draw for the language."""
    from tools.localize import ui
    out = set()
    for f in fonts_for(lang):
        table = ui.glyphs(f, lang)
        out |= {c for c in text if c != ' ' and c not in table}
    return out


def cjk(lang):
    return lang in ('ja',) or lang in CHINESE


NO_START = set('。、，．！？）」』】,.!?:;)')


def tokens(text, lang):
    """Words (with the space that follows), or single characters for Japanese and Chinese."""
    if not cjk(lang):
        return [w + ' ' for w in text.split()]
    out, word = [], ''
    for c in text:
        if c.isascii() and c != ' ':
            word += c
            continue
        if word:
            out.append(word)
            word = ''
        if c != ' ':
            out.append(c)
    if word:
        out.append(word)
    return out


def wrap(head, text, lang, first_x, cont=INDENT):
    """-> [(indent, head, tail), ...]: the head and the first words on the first line, the rest indented by cont."""
    lines, cur, x, indent, h = [], '', first_x, 0, head
    for tok in tokens(text, lang):
        candidate = cur + tok
        if cur and x + width(candidate.rstrip(), lang) > LINE_MAX and not (cjk(lang) and tok in NO_START):
            lines.append((indent, h, cur.rstrip()))
            cur, h, x, indent = tok, '', cont, cont
            candidate = tok
        cur = candidate
    lines.append((indent, h, cur.rstrip()))
    return lines


def head_x(head, lang):
    """Where the tail starts after a head: 2 pixels past it on the font's 4-pixel grid (main_menu.c modOptHelpDraw)."""
    return (width(head, lang) + 2 + 3) & ~3 if head else 0


def layout(lang):
    """-> (of, [row lines]) for a language; raises ValueError on anything that does not fit or is missing."""
    data = load(lang)
    names = value_names(lang)
    rows, problems = [], []
    unknown = set(data.get('rows', {})) - set(ROWS)
    if unknown:
        problems.append(f'unknown rows {sorted(unknown)}')
    for row in ROWS:
        entry = data.get('rows', {}).get(row)
        if entry is None:
            problems.append(f'{row}: missing')
            rows.append([])
            continue
        labels = VALUES.get(row, DEFAULT_VALUES)
        if len(entry.get('values', [])) != len(labels):
            problems.append(f'{row}: {len(labels)} values expected, {len(entry.get("values", []))} given')
            rows.append([])
            continue
        lines = wrap('', entry['info'], lang, 0, 0)
        for label, text in zip(labels, entry['values']):
            head = names[label] + ':'
            lines += wrap(head, text, lang, head_x(head, lang))
        for _, h, t in lines:
            bad = missing_glyphs(h + t, lang)
            if bad:
                problems.append(f'{row}: no glyph for {"".join(sorted(bad))!r}')
        if len(lines) > MAX_LINES:
            problems.append(f'{row}: {len(lines)} lines, at most {MAX_LINES}')
        for ind, h, t in lines:
            end = ind + (head_x(h, lang) if h else 0) + width(t, lang)
            if end > LINE_MAX:
                problems.append(f'{row}: a line is {end} px wide (at most {LINE_MAX}): {h} {t}')
        rows.append(lines)
    of = data.get('of', 'of')
    if missing_glyphs(of, lang):
        problems.append(f'"of": no glyph for {"".join(sorted(missing_glyphs(of, lang)))!r}')
    if problems:
        raise ValueError(f'{lang}: ' + '; '.join(problems))
    return of, rows


class Encoder:
    """The characters as the executable's strings have them (tools/localize/executable/bank.py: the extra glyphs of the
    mod font, Shift-JIS, and the Chinese codebook)."""

    def __init__(self, lang, glyphs=None):
        self.lang = lang
        if lang in CHINESE:
            from tools.chinese import encoding, repertoire
            self.zh = {c: code for c, code in encoding(repertoire(language=lang)).items()}
            self.font = {}
        else:
            from tools.localize.executable.bank import font_map
            self.zh = None
            self.font = {c: int(code, 16) for c, code in font_map(glyphs).items()}

    def __call__(self, text):
        from tools.localize.executable.bank import full_width
        out = bytearray()
        for c in text:
            if self.zh is not None:
                if c.isascii():
                    out.append(ord(c))
                elif c in self.zh:
                    out += self.zh[c].to_bytes(2, 'big')
                else:
                    raise ValueError(f'{self.lang}: no Chinese glyph for {c!r}')
                continue
            f = full_width(c) if not c.isdigit() and full_width(c) != c and full_width(c) in self.font else c
            if f in self.font:
                out += self.font[f].to_bytes(2, 'big')
                continue
            try:
                out += f.encode('cp932')
            except UnicodeEncodeError:
                raise ValueError(f'{self.lang}: no Shift-JIS character nor glyph of the mod font for {c!r}')
        return bytes(out)


def block(lang, glyphs=None):
    of, rows = layout(lang)
    enc = Encoder(lang, glyphs)
    count = len(rows)
    head = 8 + 2 * count
    of_bytes = enc(of) + b'\0'
    body = bytearray(of_bytes)
    offsets = []
    for lines in rows:
        offsets.append(head + len(body))
        body.append(len(lines))
        for ind, h, t in lines:
            body.append(ind)
            body += enc(h) + b'\0' + enc(t) + b'\0'
    data = struct.pack('<IHH', MAGIC, count, head) + struct.pack(f'<{count}H', *offsets) + bytes(body)
    if len(data) > BLOCK_SECTORS * SECTOR:
        raise ValueError(f'{lang}: the help is {len(data)} bytes, the block holds {BLOCK_SECTORS * SECTOR}')
    return data


def build(out, langs=None, glyphs=None):
    """Write OPTHELP.BIN with a block for each of langs (default: every language that has a source)."""
    slots = {code: i for i, code in enumerate(ENGINE)}
    data = bytearray(len(ENGINE) * BLOCK_SECTORS * SECTOR)
    for lang in langs if langs is not None else ENGINE:
        b = block(lang, glyphs)
        at = slots[lang] * BLOCK_SECTORS * SECTOR
        data[at:at + len(b)] = b
    with open(out, 'wb') as f:
        f.write(data)
    return len(data)


def main(argv):
    ap = argparse.ArgumentParser(prog='options_help.py')
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check')
    c.add_argument('langs', nargs='*')
    b = sub.add_parser('build')
    b.add_argument('out')
    b.add_argument('--langs')
    b.add_argument('--glyphs', type=int)
    s = sub.add_parser('show')
    s.add_argument('lang')
    s.add_argument('row', nargs='?')
    a = ap.parse_args(argv)
    if a.cmd == 'check':
        bad = 0
        for lang in a.langs or ENGINE:
            try:
                block(lang)
                print(f'{lang}: ok')
            except (ValueError, OSError) as e:
                bad += 1
                print(e)
        return 1 if bad else 0
    if a.cmd == 'build':
        print(f'{a.out}: {build(a.out, a.langs.split(",") if a.langs else None, a.glyphs)} bytes')
        return 0
    of, rows = layout(a.lang)
    for row, lines in zip(ROWS, rows):
        if a.row in (None, row):
            print(f'[{row}]')
            for ind, h, t in lines:
                print(f'  {" " * (ind // 4)}{h} {t}'.rstrip())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
