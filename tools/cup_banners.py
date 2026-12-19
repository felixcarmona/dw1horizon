"""The banners of the twenty-two cups after the original's (cups 23..44): STDDAT/GRADE/NEWCUPS.BIN. Cups 24..26 have no art: a blank banner keeps their slot.
The V-H cup's (cup 44) is composed from the player's Version cup banners (tools/vh_cup.py).

    python3 -m tools.cup_banners build OUT.BIN [TEXTURES]     # the disc file

Grade E (cup 23, ROOKIE_CUP) has no art of ours: its banner is composed from the player's Grade banners, each
language's from its own (tools/grade_e.py). TEXTURES is the localize step's folder, which holds them
(<language>/STDDAT/GRADE/GRADEE.TIM); a language it lacks, and a disc without translations, shows the English one.

The original's banners are one TIM file per cup, with a copy per language. These are ours: the generator's art, made
in the style of the original's banners (content/localized/tournament/new-cups/prompts.py has the prompts) and kept as
256x128 PNGs of 256 colours, colour 0 the transparent background (content/localized/tournament/new-cups/<language>/).
One file holds them all, a banner per language and cup in the order of include/dw/lang.h and of CUPS, each SECTORS
long, so the arena reads the one it shows with a single file name (STD_initializeTournament). The cups' own arenas
follow the banners (tools/cup_arenas.py).

No Pillow, no downloads: the player's build packs them too.
"""
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in (ROOT, os.path.join(ROOT, 'tools')):
    if path not in sys.path:
        sys.path.insert(0, path)
from tools.derive import progress  # noqa: E402
ART = os.path.join(ROOT, 'content', 'localized', 'tournament', 'new-cups')
SECTOR = 2048
SECTORS = 17                    # STD_NEW_CUP_SECTORS
W, H = 256, 128                 # the original banners' size and place in video memory
IMAGE_XY, CLUT_XY = (384, 0), (0, 486)
LANGUAGES = ['en', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id', 'zh-hant']  # include/dw/lang.h, every one
# A language without its own banners yet takes another's art for its slot: the slots must stay MOD_LANGS long, or every
# later language and the arenas (STD_ARENA_FIRST_SECTOR) are read from the wrong sectors.
STAND_IN = {'zh-hant': 'zh-hans'}   # until Traditional banners are drawn (the art is in Simplified Chinese)
CUPS = ['ROOKIE_CUP', 'CHAMPION_CUP', 'ULTIMATE_CUP', 'MEGA_CUP', 'VACCINE_CUP', 'DATA_CUP', 'VIRUS_CUP',
        'NATURE_SPIRITS_CUP', 'DEEP_SAVERS_CUP', 'NIGHTMARE_SOLDIERS_CUP', 'WIND_GUARDIANS_CUP', 'METAL_EMPIRE_CUP',
        'VIRUS_BUSTERS_CUP', 'DRAGONS_ROAR_CUP', 'JUNGLE_TROOPERS_CUP', 'DARK_CUP', 'HOLY_CUP', 'AQUA_CUP',
        'BLADE_CUP', 'GAIA_CUP', 'ABERRATION_CUP', 'VERSION_H_CUP']
GRADE_E = 'ROOKIE_CUP'          # cup 23, the Grade E cup
VH = 'VERSION_H_CUP'            # cup 44


def tim(path):
    """The banner of a PNG as its 17 sectors: an 8-bit TIM whose colour 0 is the transparent 0x0000."""
    import dwmap
    w, h, mode, rows, colours = dwmap.png_read(path)
    if (w, h, mode) != (W, H, 'P'):
        raise ValueError(f'{path}: a {w}x{h} {mode} picture, a banner is {W}x{H} with a palette')
    colours = (list(colours) + [(0, 0, 0)] * 256)[:256]
    clut = [0] + [0x8000 | (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10 for r, g, b in colours[1:]]
    data = struct.pack('<II', 0x10, 9)
    data += struct.pack('<IHHHH', 12 + 512, *CLUT_XY, 256, 1) + struct.pack('<256H', *clut)
    data += struct.pack('<IHHHH', 12 + W * H, *IMAGE_XY, W // 2, H) + b''.join(bytes(row) for row in rows)
    if len(data) > SECTORS * SECTOR:
        raise ValueError('a banner is larger than its room in the file')
    return data.ljust(SECTORS * SECTOR, b'\0')


UNUSED = ('CHAMPION_CUP', 'ULTIMATE_CUP', 'MEGA_CUP')   # no banner: the slot stays (cup ids are stable), blank


def blank():
    """The banner of a cup without one: every pixel the transparent colour 0."""
    data = struct.pack('<II', 0x10, 9)
    data += struct.pack('<IHHHH', 12 + 512, *CLUT_XY, 256, 1) + struct.pack('<256H', *([0] * 256))
    data += struct.pack('<IHHHH', 12 + W * H, *IMAGE_XY, W // 2, H) + bytes(W * H)
    return data.ljust(SECTORS * SECTOR, b'\0')


def art(language, cup):
    path = os.path.join(ART, language, cup + '.png')
    if not os.path.exists(path) and language in STAND_IN:
        path = os.path.join(ART, STAND_IN[language], cup + '.png')
    return path


def grade_e_banner(language, textures, english):
    """the Grade E banner of language as its 17 sectors: the localize step's, else english"""
    path = textures and os.path.join(textures, language, 'STDDAT', 'GRADE', 'GRADEE.TIM')
    if path and os.path.isfile(path):
        with open(path, 'rb') as f:
            data = f.read()
    else:
        data = english
    if len(data) > SECTORS * SECTOR:
        raise ValueError('a banner is larger than its room in the file')
    return data.ljust(SECTORS * SECTOR, b'\0')


def english_grade_e(textures, extracted=None):
    """the English Grade E banner: the localize step's, else composed here from the disc's banners and our English
    logos (a disc without translations)"""
    path = textures and os.path.join(textures, 'en', 'STDDAT', 'GRADE', 'GRADEE.TIM')
    if path and os.path.isfile(path):
        with open(path, 'rb') as f:
            return f.read()
    from tools import grade_e
    from tools.localize.build import grade_banner
    extracted = extracted or os.path.join(ROOT, 'extracted')
    banners = {g: grade_banner(extracted, g) for g in 'DCBASR'}
    banners['E'] = banners['A']
    return grade_e.compose(banners, banners['A'])


def vh_banner(extracted=None):
    """the V-H cup's banner as its 17 sectors, one for every language (the Version cups' are not translated)"""
    from tools import vh_cup
    folder = os.path.join(extracted or os.path.join(ROOT, 'extracted'), 'STDDAT', 'GRADE')
    with open(os.path.join(folder, 'CAPVO.TIM'), 'rb') as v0, open(os.path.join(folder, 'CAPV1.TIM'), 'rb') as v1:
        return vh_cup.compose(v0.read(), v1.read()).ljust(SECTORS * SECTOR, b'\0')


def build(out, textures=None):
    import cup_arenas
    english = english_grade_e(textures)
    vh = vh_banner()
    banners = [(language, cup) for language in LANGUAGES for cup in CUPS]
    data = b''.join(blank() if cup in UNUSED else vh if cup == VH else grade_e_banner(language, textures, english) if cup == GRADE_E
                    else tim(art(language, cup))
                    for language, cup in progress.items(banners, 'cup banner', name=lambda p: f'{p[0]} {p[1]}'))
    progress.say('the arenas')
    data += cup_arenas.slots()          # the cups' arenas follow the banners (STD_ARENA_FIRST_SECTOR)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'wb') as f:
        f.write(data)
    return len(data)


if __name__ == '__main__':
    if len(sys.argv) in (3, 4) and sys.argv[1] == 'build':
        print(build(*sys.argv[2:]), 'bytes')
    else:
        sys.exit(__doc__)
