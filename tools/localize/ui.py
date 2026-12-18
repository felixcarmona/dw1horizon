"""Audit the actual cropped menu fields in all languages and runtime fonts.

Coordinates refer to game_menu.c. Packed tab positions use the original cells;
ink is then drawn in New, Original or Classic, as drawGlyphPieces does.
"""
import argparse
import functools
import json
from pathlib import Path

from tools import fontgen
from tools.languages import CODES

ROOT = Path(__file__).resolve().parents[2]
FONTS = ('b', 'original', 'classic')
MOVE_LIMIT = 120
FINISHER_LIMIT = 136
ROLE_LIMIT = 136  # the City tab's line between the name and the prosperity points (fitted further at run time)
ITEM_LIMIT = 93  # Shop lists: 0x69 - 12; inventory and bank allow 96.
BGM_LIMIT = 0xca - 4 - 22  # the music list (script_common.c): the title before the scrollbar
YES_NO_LIMIT = 48
CONFIRM_LIMIT = 36
# (screen x, source u, copied width), PLAYER_TAB_CROPS in game_menu.c.
PLAYER_CROPS = {
 'en': [(-134,0,48),(-69,48,44),(-12,92,32),(37,124,44),(102,168,36)],
 'es': [(-140,0,60),(-67,60,40),(-12,100,32),(33,132,52),(94,184,52)],
 'pt-br': [(-140,0,60),(-63,60,32),(-12,92,32),(33,124,52),(94,176,52)],
 'fr': [(-136,0,52),(-67,52,40),(-12,92,32),(33,124,52),(102,176,36)],
 'de': [(-136,0,52),(-67,52,40),(-12,92,32),(33,124,52),(96,176,48)],
 'it': [(-136,0,52),(-67,52,40),(-12,92,32),(37,124,44),(98,168,44)],
 'ja': [(-122,0,24),(-65,24,36),(-14,60,36),(41,96,36),(108,132,24)],
 'ca': [(-140,0,60),(-67,60,40),(-12,100,32),(33,132,52),(94,184,52)],
 'zh-hans': [(-122,0,24),(-65,24,36),(-14,60,36),(41,96,36),(108,132,24)],
 'id': [(-134,0,48),(-69,48,44),(-12,92,32),(37,124,44),(102,168,36)],
}
PLAYER_CROPS['zh-hant'] = PLAYER_CROPS['zh-hans']   # MOD_LANG_BUILD_ZH: both Chinese builds
PLAYER_TABS = [(-145,70),(-76,58),(-19,46),(26,66),(91,58)]
DIGIMON_TABS = [(-145,76),(-70,64)]


@functools.lru_cache(None)
def glyphs(font, language):
    if language in ('zh-hans', 'zh-hant'):
        from tools.chinese import font_glyphs
        from tools.localize.executable.chinese_layout import cell_width
        return {c:(cell_width(c), [''.join('#' if not bits & (1 << (15-i)) else '.'
                                        for i in range(12)) for bits in data[1:]])
                for c,data in font_glyphs(language).items()}
    codes, base = fontgen.committed_glyphs()
    original = fontgen.by_char(codes, *fontgen.font_tables('original', (codes,base)))
    if font == 'classic':
        out = {c:fontgen.to_pixel(rows, blank_adv=advance) for c,(advance,rows) in original.items()}
        # classicRows centres digits in a fixed seven-pixel advance.
        for c, (advance, rows) in list(out.items()):
            if c.isascii() and c.isdigit():
                shift = int((7 - advance) / 2)
                out[c] = (7, ['.' * shift + row[:12-shift] for row in rows])
        return out
    return original if font == 'original' else fontgen.by_char(codes,*fontgen.font_tables(font,(codes,base)))


def bounds(text, font, language, origin=0, script=False):
    table = glyphs(font, language)
    pen, left, right, previous = origin, None, origin, None
    kern = fontgen.kern('b') if font == 'b' and language not in ('zh-hans', 'zh-hant') else {}
    for char in text:
        advance, rows = table.get(char, table['?'])
        pen += kern.get((previous,char),0)
        x = pen & ~3 if font == 'original' and language not in ('zh-hans', 'zh-hant') else pen
        columns = [i for row in rows for i,ink in enumerate(row) if ink == '#']
        if columns:
            left = x+min(columns) if left is None else min(left,x+min(columns))
            right = max(right,x+max(columns)+1)
        pen += 8 if script and font == 'original' and char == ' ' else advance
        previous = char
    return (origin if left is None else left), right


def fitted_width(text, font, language):
    """fitStringMode's reachable modes; New and Chinese keep their own glyphs."""
    own = bounds(text,font,language)[1]
    if font == 'b' or language in ('zh-hans', 'zh-hant'):
        return own
    modes = [fontgen.fit_layout(text,m,metrics_only=True)[1] for m in (1,2)]
    return min([own,*modes])


def measure_string2(text, font, language):
    """font.c measureString2 with the original font: measureStringMode's vanilla width (the raw pen, not the 4-pixel
    grid), each space before the last ink 8 pixels as drawString2 draws it, not the glyph's 4."""
    table = glyphs(font, language)
    pen = width = 0
    for char in text:
        advance, rows = table.get(char, table['?'])
        columns = [i for row in rows for i,ink in enumerate(row) if ink == '#']
        if columns:
            width = pen + max(columns) + 1
        pen += 8 if char == ' ' else advance
    return width


def row_fit(text, font, language, limit):
    """(mode, drawn width) of a name in a drawString2 row (font.c textFitCode): 'plain' when it fits as drawString2
    draws it, else 'tight' or 'condensed' (drawStringMode, a space FIT_SPACE). New and Chinese draw it as it is."""
    own = bounds(text,font,language,script=True)[1]
    if font == 'b' or language in ('zh-hans', 'zh-hant'):
        return 'plain', own
    if font == 'original':
        plain = measure_string2(text, font, language) <= limit
    else:   # CLASSIC: fitStringMode's pixel measure; drawString2 draws a space as its glyph
        plain = own <= limit
    if plain:
        return 'plain', own
    tight = fontgen.fit_layout(text,1,metrics_only=True)[1]
    if tight <= limit:
        return 'tight', tight
    return 'condensed', fontgen.fit_layout(text,2,metrics_only=True)[1]


def tab_problems(key, value, font, language):
    if key == 'main.MAIN_D_801238A0':
        crops = [(-138,0,60),(-63 if language == 'en' else -68,60,48 if language == 'en' else 60)]
        tabs = DIGIMON_TABS
    elif key == 'main.MAIN_D_80123A18':
        crops, tabs = PLAYER_CROPS[language], PLAYER_TABS
    else:
        return []
    cells = glyphs('original',language)
    active = glyphs(font,language)
    groups = [[] for _ in crops]
    pos = 0
    for char in value:
        piece = max(i for i,(_,u,_) in enumerate(crops) if u <= pos & ~3)
        advance = cells.get(char,cells['?'])[0]
        groups[piece].append((char,pos,advance))
        pos += advance
    errors = []
    for i,(group,(x,u,width),(tab_x,tab_w)) in enumerate(zip(groups,crops,tabs)):
        while group and group[0][0] == ' ':group.pop(0)
        while group and group[-1][0] == ' ':group.pop()
        if not group:
            errors.append(f'tab {i+1} has no label');continue
        text = ''.join(c for c,_,_ in group)
        span = group[-1][1]+group[-1][2]-group[0][1]
        ink = sum(active.get(c,active['?'])[0] for c,_,_ in group)-1
        if font == 'b' and language not in ('zh-hans', 'zh-hant'):ink += fontgen.kerning(text,'b')
        pen = group[0][1]+(span-ink)//2
        left,right = bounds(text,font,language,pen)
        screen_left,screen_right = x+left-u,x+right-u
        if left < u or right > u+width or screen_left < tab_x+1 or screen_right > tab_x+tab_w-2:
            errors.append(f'tab {i+1} {text!r} ink {screen_left}:{screen_right} exceeds crop {u}:{u+width} or tab {tab_x+1}:{tab_x+tab_w-2}')
    return errors


def name_problems(key, value, font, language):
    if key.startswith('species.') and key.endswith('.finisher'):
        limit = FINISHER_LIMIT          # an import's own finisher name (docs/mods/unique-finishers.md)
    elif key.startswith('species.') and key.endswith('.role'):
        limit = ROLE_LIMIT              # what a City resident does, beside its prosperity points
    elif not key.startswith('main.MOVE_NAMES.'):
        return []
    else:
        move = int(key.rsplit('.',1)[1])
        limit = FINISHER_LIMIT if 58 <= move <= 112 else MOVE_LIMIT
    width = fitted_width(value,font,language)
    return [f'move name {value!r} is {width} px after fitting; field is {limit} px'] if width > limit else []


def answer_problems(value, font, language, width, centred=False):
    words = value.split()
    if len(words) != 2:
        return ['Yes/No row must contain exactly two whole answers']
    errors = []
    table = glyphs(font, language)
    for word in words:
        advance = sum(table.get(c, table['?'])[0] for c in word)
        if font == 'b' and language not in ('zh-hans', 'zh-hant'):
            advance += fontgen.kerning(word, 'b')
        # drawString2Pieces centres the glyph advances in each source crop.
        origin = (width - (advance - 1)) // 2 if centred else 0
        left, right = bounds(word, font, language, origin)
        if left < 0 or right > width:
            errors.append(f'answer {word!r} ink {left}:{right} exceeds {width}-px crop')
    return errors


def confirmation_problems(key, value, font, language):
    if key != 'm1240.u0':
        return []
    def rows(value):
        if isinstance(value, str):
            return [value]
        return [row for part in value for row in rows(part)]
    lines = rows(value)
    if len(lines) != 2:
        return ['item/card confirmation must have two physical rows: question, then Yes No']
    errors = answer_problems(lines[1], font, language, CONFIRM_LIMIT, centred=True)
    width = bounds(lines[0], font, language, script=True)[1]
    if width > 96:
        errors.append(f'confirmation question is {width} px; crop is 96 px')
    return errors


# Match modNoticeDraw crops; the renderer adds one shadow pixel outside each field.
NOTICE_FIELDS = {'HEAD1': 254, 'HEAD2': 254, 'RAM': 150, 'CPU': 150,
                 'MISSING': 120, 'READY': 120}


def notice_problems(key, value, font, language):
    field = key.removeprefix('main.MOD_NOTICE_STR_')
    if field not in NOTICE_FIELDS:
        return []
    limit = NOTICE_FIELDS[field]
    # v0.0.7's German/Portuguese statuses exceed the fitting target by 1–2 px
    # in cell fonts. The popup renders their measured width, not a fixed crop.
    # Preserve those exact historical strings and layout; reject new overflows.
    legacy_width = {('de', 'NICHT ERKANNT'): 121,
                    ('pt-br', 'NÃO DETECTADO'): 122}
    if field == 'MISSING' and font in ('original', 'classic'):
        limit = legacy_width.get((language, value), limit)
    width = fitted_width(value, font, language)
    if width > limit:
        return [f'title-notice text {value!r} is {width} px; field is {limit} px']
    return []


# The card-pack results head (script_menu.c openPackResults): "<cards><STR_PACK_CARDS><new><STR_PACK_NEW>" drawn by
# drawString2 into the 0xde-wide box, centred above the dividing line that runs from x 4 to 0xd7.
PACK_HEAD_LIMIT = 0xd7 - 4
PACK_HEAD_DEFAULT = {'shop.STR_PACK_CARDS': ' cards, ', 'shop.STR_PACK_NEW': ' new'}


def pack_head_problems(names, font, language):
    cards = names.get('shop.STR_PACK_CARDS', PACK_HEAD_DEFAULT['shop.STR_PACK_CARDS'])
    new = names.get('shop.STR_PACK_NEW', PACK_HEAD_DEFAULT['shop.STR_PACK_NEW'])
    errors = []
    if language not in ('ja', 'zh-hans', 'zh-hant') and not (cards.startswith(' ') and cards.endswith(' ') and new.startswith(' ')):
        errors.append(f'card-pack head {cards!r}/{new!r} glues its numbers to the words (needs the spaces around them)')
    # the widest the counts get: 99 packs of 3 cards, 99 of them new
    width = bounds('297' + cards + '99' + new, font, language, script=True)[1]
    if width > PACK_HEAD_LIMIT:
        errors.append(f'card-pack head is {width} px; the box has {PACK_HEAD_LIMIT}')
    return errors


# Mojyamon's trade list (script_common.c calculateItemListStrings): a row is a mark ('-' once traded, else a space),
# the item given, spaces to eight characters, a 6-pixel gap and the item got, all drawn by drawString2. When the two
# names and the padding measure more than 218 - 22 (or in Chinese), the item got goes to the column at 0x72, each name
# then fitted (textFitCode): the given one in 0x72 - 6 - 12, the got one in ITEM_FIELD_W.
TRADE_ROW_END = 218
TRADE_COLUMN = 0x72
TRADE_FIELD = 96


def _pen(text, font, language, origin=0):
    """Where drawString2's pen ends after `text` (bounds' advance rules)."""
    table = glyphs(font, language)
    kern = fontgen.kern('b') if font == 'b' and language not in ('zh-hans', 'zh-hant') else {}
    pen, previous = origin, None
    for char in text:
        pen += kern.get((previous, char), 0)
        pen += 8 if font == 'original' and char == ' ' else table.get(char, table['?'])[0]
        previous = char
    return pen


def trade_row(give, got, font, language):
    """('inline' or 'column', [problems]) of one trade row as the game lays it out and draws it. The padding counts the
    given name's bytes; ASCII punctuation can be stored as a two-byte glyph (bank.ascii_glyphs), so both counts must fit."""
    from tools.dws.text.layout import encoded_length
    measure = ((lambda t: measure_string2(t, font, language)) if font == 'original' and language not in ('zh-hans', 'zh-hant')
               else (lambda t: bounds(t, font, language, script=True)[1]))
    # the wider of the two marks, so a row fits whichever it gets
    start = max(_pen(mark, font, language) for mark in ' -')
    sizes = dict.fromkeys(encoded_length(give, punctuation) for punctuation in ((), {c for c in give if c.isascii() and not c.isalnum()} - {' '}))
    layouts = []
    for size in sizes:
        pad = 8 - (size >> 1) if size < 16 else 0
        if language not in ('zh-hans', 'zh-hant') and measure(give) + pad * 8 + measure(got) <= TRADE_ROW_END - 22:
            gap = _pen(give + ' ' * max(pad, 0), font, language, start) + 6
            right = bounds(got, font, language, gap, script=True)[1]
            errors = [] if right <= TRADE_ROW_END else [
                f'trade row {give!r} + {got!r} ends at {right} px drawn on one line; the row ends at {TRADE_ROW_END}']
            layouts.append(('inline', errors))
        else:
            layouts.append(('column', _trade_columns(give, got, font, language, start)))
    return layouts[0][0], list(dict.fromkeys(e for _, errors in layouts for e in errors))


def _trade_columns(give, got, font, language, start):
    errors = []
    mode, width = row_fit(give, font, language, TRADE_COLUMN - 6 - 12)
    if start + width > TRADE_COLUMN - 6:
        errors.append(f'trade row: given {give!r} ends at {start + width} px drawn {mode}; the column starts at {TRADE_COLUMN}')
    mode, width = row_fit(got, font, language, TRADE_FIELD)
    if width > TRADE_FIELD:
        errors.append(f'trade row: got {got!r} is {width} px drawn {mode}; its field is {TRADE_FIELD}')
    return errors


def trade_problems(names, font, language):
    shops = json.loads((ROOT/'content'/'tables'/'shops.json').read_text())
    errors = []
    for give, got in zip(shops['mojyamonGives'], shops['mojyamonTakes']):
        if give == got == 0:
            continue
        # MOJYAMON_ITEMS_GIVE is what the player hands over (the row's first name), GET what he receives
        a, b = (names.get(f'main.ITEM_NAMES.{i}', '') for i in (give, got))
        if language in ('zh-hans', 'zh-hant'):
            from tools.localize.executable.chinese_layout import align
            a, b = align(f'main.ITEM_NAMES.{give}', a), align(f'main.ITEM_NAMES.{got}', b)
        errors += trade_row(a, b, font, language)[1]
    return errors


def field_problems(key, value, font, language):
    errors = (tab_problems(key, value, font, language) + name_problems(key, value, font, language)
              + notice_problems(key, value, font, language))
    if key.startswith('main.ITEM_NAMES.'):
        # the item lists are script rows: drawString2 draws a name that fits (with the original font a space is 8 px)
        mode, width = row_fit(value, font, language, ITEM_LIMIT)
        if width > ITEM_LIMIT:
            errors.append(f'item name {value!r} is {width} px drawn {mode}; shop field is {ITEM_LIMIT} px')
    elif key.startswith('main.STR_BGM_TRACK_'):
        mode, width = row_fit(value, font, language, BGM_LIMIT)
        if width > BGM_LIMIT:
            errors.append(f'music title {value!r} is {width} px drawn {mode}; field is {BGM_LIMIT} px')
    elif key == 'main.STR_YES_NO_SPACED':
        errors += answer_problems(value, font, language, YES_NO_LIMIT)
    elif key in ('main.MAIN_D_801346AC', 'main.MAIN_D_801346B0'):
        width = bounds(value, font, language)[1]
        # Registration/save prompts use a 48-pixel label slot.
        if width > YES_NO_LIMIT:
            errors.append(f'save/registration answer is {width} px; field is {YES_NO_LIMIT} px')
    return errors


def audit(region=None):
    """Every cropped field in every language and font, measured with the USA disc's font, or with base disc `region`'s
    (tools/font/regional-ink.json: the European and Japanese discs put their own glyphs in the USA cells, and some are
    wider). Chinese draws its own font on every base, so a regional pass leaves it out."""
    fontgen.use_region(region)
    glyphs.cache_clear()
    try:
        return _audit(region)
    finally:
        fontgen.use_region(None)
        glyphs.cache_clear()


def regional_audit(languages=CODES, fonts=FONTS):
    """The errors that another base disc's font has and the USA's does not, each with its base."""
    usa = {(e['language'], e['font'], e['key']) for e in audit()['errors']}
    return [e for region in fontgen.regional_bases() for e in audit(region)['errors']
            if e['language'] in languages and e['font'] in fonts and (e['language'], e['font'], e['key']) not in usa]


def _audit(region):
    base = region or 'us'
    errors, counts = [], {}
    for language in CODES:
        if region and language in ('zh-hans', 'zh-hant'):
            continue
        names = json.loads((ROOT/'text'/('ours' if language == 'en' else language)/'names.json').read_text())
        for font in FONTS:
            count = 0
            for key,value in names.items():
                if key in ('main.MAIN_D_801238A0', 'main.MAIN_D_80123A18', 'main.STR_YES_NO_SPACED', 'main.MAIN_D_801346AC', 'main.MAIN_D_801346B0') or key.startswith(('main.MOVE_NAMES.', 'main.ITEM_NAMES.', 'main.MOD_NOTICE_STR_', 'main.STR_BGM_TRACK_')) or (key.startswith('species.') and key.endswith(('.finisher', '.role'))):
                    if language in ('zh-hans', 'zh-hant'):
                        from tools.localize.executable.chinese_layout import align
                        value = align(key,value)
                    count += 1
                    for why in field_problems(key,value,font,language):
                        errors.append(dict(language=language,font=font,key=key,why=why,base=base))
            for why in pack_head_problems(names, font, language):
                errors.append(dict(language=language,font=font,key='shop.STR_PACK_CARDS',why=why,base=base))
            for why in trade_problems(names, font, language):
                errors.append(dict(language=language,font=font,key='shop.MOJYAMON_TRADES',why=why,base=base))
            confirmation = json.loads((ROOT/'text'/('ours' if language == 'en' else language)/'dialogue/maphead.json').read_text())['m1240.u0']
            for why in confirmation_problems('m1240.u0', confirmation, font, language):
                errors.append(dict(language=language,font=font,key='m1240.u0',why=why,base=base))
            counts[language+':'+font]=count+1
    return dict(errors=errors,entries=counts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',type=Path)
    args=parser.parse_args();result=audit()
    result['errors'] += regional_audit()
    if args.json:
        args.json.parent.mkdir(parents=True,exist_ok=True)
        args.json.write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')
    for e in result['errors']:print('{base} {language}/{font} {key}: {why}'.format(**e))
    print(f"{sum(result['entries'].values())} UI fields checked; {len(result['errors'])} errors")
    return bool(result['errors'])


if __name__=='__main__':raise SystemExit(main())
