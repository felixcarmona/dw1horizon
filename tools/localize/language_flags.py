"""Exact title-picker flags, encoded as colour runs without changing any pixel."""
import json
import struct
from pathlib import Path

LANGS = 11  # include/dw/lang.h MOD_LANGS, in its order

# Hong Kong: a white five-petal bauhinia, its petals turning, on red (two colours, both already in the pool)
BAUHINIA = ('........................',
            '...........###..........',
            '..........###...........',
            '.........###............',
            '......#..###.####.......',
            '.....##..#########......',
            '.....###.##########.....',
            '......###.#####...#.....',
            '......##########........',
            '.......##########.......',
            '...........######.......',
            '.........####.###.......',
            '.......######.###.......',
            '........###...##........',
            '..............#.........',
            '........................')


def pixel(lang,x,y):
    dx,dy=x-12,y-8
    diagonal,other=abs(2*x-3*y),abs(2*(23-x)-3*y)
    if lang == 0:
        if 11 <= x <= 12 or 7 <= y <= 8:return 0xd82038
        if 9 <= x <= 14 or 5 <= y <= 10:return 0xffffff
        if diagonal < 2 or other < 2:return 0xd82038
        return 0xffffff if diagonal < 5 or other < 5 else 0x163478
    if lang == 1:return 0xc82030 if y < 4 or y >= 12 else 0xffcf30
    if lang == 2:
        if dx*dx+dy*dy < 19:return 0xffffff if dy == 0 else 0x16449a
        return 0xffd632 if abs(dx)*7+abs(dy)*10 < 70 else 0x129044
    if lang == 3:return 0x19489c if x < 8 else 0xffffff if x < 16 else 0xe83040
    if lang == 4:return 0x101010 if y < 5 else 0xd82430 if y < 11 else 0xffce30
    if lang == 5:return 0x15945a if x < 8 else 0xffffff if x < 16 else 0xda3042
    if lang == 6:return 0xc82042 if dx*dx+dy*dy < 21 else 0xffffff
    if lang == 7:return 0xda2430 if y in (1,2,5,6,9,10,13,14) else 0xffd23a
    if lang == 8:
        # A large five-point star and four small stars in the same 24x16 grid.
        large = (0b00100, 0b11111, 0b01110, 0b01010, 0b10001)
        gold = 3 <= x < 8 and 3 <= y < 8 and large[y-3] & (1 << (7-x))
        # Three-pixel glints keep all four small stars distinct at this size.
        small = (x,y) in ((10,1),(9,2),(10,2), (12,3),(12,4),(13,4),
                          (12,7),(13,7),(12,8), (10,9),(9,9),(10,10))
        return 0xffd23a if gold or small else 0xda2430
    if lang == 9:return 0xda2430 if y < 8 else 0xffffff
    if lang == 10:return 0xffffff if BAUHINIA[y][x] == '#' else 0xda2430
    raise ValueError('unknown language flag')


def colours(lang):
    """A flag's colours in first-seen order (at most four: two bits of a run byte)."""
    seen=[]
    for y in range(16):
        for x in range(24):
            if pixel(lang,x,y) not in seen:seen.append(pixel(lang,x,y))
    assert len(seen)<=4
    return seen


def pool():
    """One shared colour pool: every flag's colours are a window of it, and windows
    overlap where flags share colours (white, the reds), instead of a padded
    four-entry palette per flag. Returns the pool and each flag's window start."""
    sets=[colours(lang) for lang in range(LANGS)];entries=[];bases=[None]*LANGS
    for lang in sorted(range(LANGS),key=lambda i:-len(sets[i])):
        want=set(sets[lang]);k=len(want)
        bases[lang]=next((j for j in range(len(entries)-k+1) if set(entries[j:j+k])==want),None)
        if bases[lang] is None:
            tail=0
            for t in range(min(k-1,len(entries)),0,-1):
                if len(set(entries[-t:]))==t and set(entries[-t:])<=want:tail=t;break
            entries+=[c for c in sets[lang] if c not in entries[len(entries)-tail:]]
            bases[lang]=len(entries)-k
    assert max(bases)<64
    return entries,bases


def tables():
    """Per flag: its window of the pool, and the run offset with the window start
    in the top six bits (runs stay below 1024)."""
    entries,bases=pool();offsets,runs=[],bytearray();palettes=[]
    for lang in range(LANGS):
        palette=entries[bases[lang]:bases[lang]+len(colours(lang))]
        offsets.append(len(runs)|bases[lang]<<10);palettes.append(palette)
        for y in range(16):
            x=0
            while x<24:
                color=pixel(lang,x,y);end=x+1
                while end<24 and pixel(lang,end,y)==color:end+=1
                runs.append(palette.index(color)*32+end-x);x=end
    assert len(runs)<1024
    return palettes,offsets,bytes(runs)


def payload(kind):
    palettes,offsets,runs=tables()
    if kind=='palette':return struct.pack(f'<{len(pool()[0])}I',*pool()[0])
    if kind=='offset':return struct.pack(f'<{LANGS}H',*offsets)
    if kind=='runs':return runs
    if kind=='titles':return b''.join(t.encode('ascii').ljust(9,b'\0') for t in language_titles())
    if kind=='title_glyphs':return struct.pack('<36H', *title_glyphs())
    if kind=='chinese_name':return struct.pack('<36H', *chinese_name())
    raise ValueError('unknown flag table')


def language_titles():
    return ('LANGUAGE', 'IDIOMA', 'IDIOMA', 'LANGUE', 'SPRACHE', 'LINGUA', '', 'IDIOMA', '', 'BAHASA', '')


def title_glyphs():
    """言語语: the headings 言語 (Japanese), 语言 (Simplified) and 語言 (Traditional) are pairs of these three
    (main.c modDrawLanguageName)."""
    font = json.loads((Path(__file__).resolve().parents[1] / 'font/chinese.json').read_text())['glyphs']
    return [row for char in '言語语' for row in font[char][1:]]


def chinese_name():
    """简繁中: the picker and OPTIONS names 简中 (Simplified) and 繁中 (Traditional)."""
    font = json.loads((Path(__file__).resolve().parents[1] / 'font/chinese.json').read_text())['glyphs']
    return [row for char in '简繁中' for row in font[char][1:]]


def header():
    palettes,offsets,runs=tables();entries=pool()[0]
    return ('/* Exact pixel runs generated by tools/localize/language_flags.py. */\n'
            '/* MOD_FLAG_OFFSET: run start in the low ten bits, palette window start in MOD_FLAG_PALETTE above. */\n'
            f'static const uint32_t MOD_FLAG_PALETTE[{len(entries)}] = {{\n'+
            ''.join('    '+', '.join(f'0x{x:06x}' for x in entries[i:i+6])+',\n' for i in range(0,len(entries),6))+
            f'}};\nstatic const uint16_t MOD_FLAG_OFFSET[{LANGS}] = {{ '+', '.join(map(str,offsets))+' };\n'+
            f'static const uint8_t MOD_FLAG_RUNS[{len(runs)}] = {{\n'+
            ''.join('    '+', '.join(map(str,runs[i:i+24]))+',\n' for i in range(0,len(runs),24))+'};\n' +
            'static const uint16_t MOD_CHINESE_NAME[36] = { '+', '.join(map(str,chinese_name()))+' };\n' +
            f'static const char MOD_LANGUAGE_TITLES[{LANGS}][9] = {{ '+', '.join(json.dumps(t) for t in language_titles())+' };\n' +
            'static const uint16_t MOD_LANGUAGE_TITLE_GLYPHS[36] = { '+', '.join(map(str,title_glyphs()))+' };\n')


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('tree',type=Path);p.add_argument('--write',action='store_true');a=p.parse_args()
    target=a.tree/'src/main/language_flags.h';text=header()
    if a.write:target.write_text(text)
    elif target.read_text()!=text:raise SystemExit('title flag tables differ; regenerate with --write')
    print(f'{LANGS} flags: every colour run matches its original pixels')


if __name__=='__main__':main()
