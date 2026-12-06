"""Languages supported by the game's optional runtime selector.

The text-source identifier is also the mod bank's language (text/pt-br.json), while
PT_BR is the C preprocessor identifier and LANGPT.BIN is an 8.3 disc filename.
"""
# CODES: the complete languages, the ones every translation check covers. DRAFTS: languages whose plumbing is in place
# but whose translation is still being written (none now); LANGS may name one for a test build.
# ENGINE: every language in the order of include/dw/lang.h (MOD_LANG_*: saves keep that index); drafts come last.
CODES = ('en', 'es', 'pt-br', 'fr', 'de', 'it', 'ja', 'ca', 'zh-hans', 'id', 'zh-hant')
DRAFTS = ()
ENGINE = CODES + DRAFTS
PATCHES = dict(zip(ENGINE, ('LANGEN.BIN', 'LANGES.BIN', 'LANGPT.BIN', 'LANGFR.BIN', 'LANGDE.BIN', 'LANGIT.BIN', 'LANGJA.BIN', 'LANGCA.BIN', 'LANGZH.BIN', 'LANGID.BIN', 'LANGZT.BIN')))
# LANG_FILES columns (tools/derive/steps/plan.py). The Chinese columns (zh-hans 9, zh-hant 11) are never written: their
# copies are in LANGZH.BIN and LANGZT.BIN.
COLUMNS = {'es': 1, 'en': 2, 'pt-br': 3, 'fr': 4, 'de': 5, 'it': 6, 'ja': 7, 'ca': 8, 'zh-hans': 9, 'id': 10, 'zh-hant': 11}
PREFIXES = {'en': 'LE', 'es': 'LE', 'pt-br': 'LP', 'fr': 'LF', 'de': 'LD', 'it': 'LI', 'ja': 'LJ', 'ca': 'LC', 'zh-hans': 'LZ', 'id': 'LN', 'zh-hant': 'LT'}
# The languages that run on the Chinese runtime (8 MB, LANG*.BIN containers, bitmap fonts).
CHINESE = ('zh-hans', 'zh-hant')


def selected(env):
    value = env.get('LANGS') or ''
    if not value:
        return ()
    codes = tuple(value.split(','))
    if len(set(codes)) != len(codes) or any(c not in ENGINE for c in codes):
        raise ValueError(f'LANGS={value}: choose unique languages from {",".join(ENGINE)}')
    if 'en' not in codes or len(codes) < 2:
        raise ValueError('LANGS needs en and at least one translation (' + ','.join(ENGINE[1:]) + ')')
    if (env.get('LANG_BASE') or 'en') not in codes:
        raise ValueError('LANG_BASE must be a language included in LANGS')
    return tuple(c for c in ENGINE if c in codes)


def translations(env):
    return tuple(c for c in selected(env) if c != 'en')
