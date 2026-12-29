"""Patching back end of the DWS compiler: what turns generated event code into a modified game.

Given the events of a program (script, section, assembly text), this module

* inserts them into / replaces sections of the original scripts (the disassembly of DG.SCN, cached in
  build/scn-dis, edited as text and assembled again by tools/dws/bytecode/__main__.py);
* creates new scripts for screens (`script new`) and points MAPHEAD at them;
* places Digimon (`place`): .MAP entries, MAPHEAD setup, default wild battles, memory budget check;
* knows the font (accents only on the mod executable), text wrapping and quoting;
* names the executables a disc can be built with.

`build.py` drives it; `gen.py` produces the events."""
import csv, functools, glob, json, os, re, shutil, sys, unicodedata
from .alloc import FREE_TRIGGERS, FREE_SAVED_PSTATS, FREE_TEMP_PSTATS
from .news import progress

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(ROOT, 'tools')
if TOOLS not in sys.path: sys.path.insert(0, TOOLS)
SRCMAP = False                                          # dws --srcmap: statements carry `;@src FILE:LINE` marks (comments to the assembler)
DIS_CACHE = os.path.join(ROOT, 'build/scn-dis')          # disassembly of the original DG.SCN
DIS_DEFAULT = DIS_CACHE
RUN_ROOT = os.environ.get('DWS_RUN_ROOT') or os.path.join(ROOT, 'build/dws')               # one run-* directory per build
DG_SCN = os.path.join(ROOT, 'extracted/SCN/DG.SCN')         # (the disc's scripts: `dws build`, story-base --refresh; not the story build)
DG_SCN_SIZE = 0xC4800                                     # bytes of the USA DG.SCN (FILE_OFFSET_TABLE, file_table_us.c): the story build's container
MODS_EXE_DIR = 'build/decomp-mods/build/us/psx/gcc'           # the mods branch, built with GCC
SPECIES_EXE_DIR = 'build/decomp-int/build/us/psx/gcc'         # species beyond 180 (tools/species.py): the integration worktree (series, patch 0065)
STORY_STATE_EXE_DIR = 'build/decomp-story-state/build/us/psx/gcc'         # the story-state engine (docs/mods/story-state-engine.md)
FIRST_NEW_SCRIPT = 222                                    # DG.SCN has entries 0-221
MAPHEAD_SCN = os.path.join(ROOT, 'extracted/SCN/MAPHEAD.SCN')
MODEL_HEAP_BUDGET = 170 * 1024                            # NPC models per screen (see check_model_heap)
MAPHEAD_LIMIT = 25000                                     # MAPHEAD_SCRIPT_BUFFER of the target (compile_sources sets it)
# MAPHEAD_SCRIPT_BUFFER per executable: the original 25 000; the mod executables 0x6800 (MAPHEAD_SCRIPT_MAX, patches 0091 and 0317,
# which story-state builds on; docs/reference/memory.md "MAPHEAD buffer"). `story-build --maphead-max` (build-full.sh: the worktree's own) wins.
MAPHEAD_LIMITS = {'original': 25000, 'mods': 0x6800, 'species': 0x6800, 'story-state': 0x6800}
GROUND_PICKUP_MAX = 0                                 # explicit target fact; old targets retain their bytes
MAPHEAD_MAX_GIVEN = None
W_TYPE = 63                                               # scratch wide register: partner type > 255
P_RANDOM, P_TYPE, P_DATE = 94, 95, 96                    # scratch pstats of conditions (96-99: year day hour minute)
PARTNER_STATS = {'off': 0, 'offense': 0, 'def': 1, 'defense': 1, 'speed': 2, 'brain': 3, 'brains': 3,
                 'max hp': 4, 'max mp': 5, 'hp': 6, 'mp': 7, 'tiredness': 8, 'happiness': 9,
                 'discipline': 10, 'energy': 11, 'virus': 12, 'lifetime': 13, 'merit': 14,
                 'battles': 15, 'fled battles': 16, 'tournaments won': 17, 'tournament wins': 18}
ENTITIES = {'player': 'TAMER', 'tamer': 'TAMER', 'partner': 'PARTNER', 'narrator': '255'}
OPS = {'==': '==', '=': '==', '!=': '!=', '>=': '>=', '<=': '<=', '>': '>', '<': '<'}

from .text.profiles import ROW_PIXELS
MAX_PX = ROW_PIXELS        # a line's advance; drawGlyph drops glyphs starting at x >= 244


class BackendError(Exception):
    """An error of the build's back end; `pos` is the (file, line, col) of the source statement it is about, when known."""
    def __init__(self, msg, pos=None, hint=None):
        super().__init__(msg)
        self.msg, self.pos, self.hint = msg, pos, hint


def op16(name, idv):
    """The wide (u16 id) variant of an opcode when the id does not fit in a byte. The wide
    opcodes (docs/mods/dws.md) only run on the mod executable; ids <= 255 keep the
    original opcodes, so existing programs compile to the same bytes."""
    return name + '16' if int(idv) > 255 else name


def load_names(fname, col='name'):
    out = {}
    for r in csv.DictReader(open(os.path.join(ROOT, 'docs/data', fname))):
        out.setdefault(r[col].strip().lower(), int(r['id']))
    return out


# Characters only the mod executables' font has (á é ñ ¿ ¡ ç · « » and ( ) & % / … [ ] # * ~ @ – — ♪, tools/font/extra.txt,
# docs/mods/font.md). A target keeps the ones its executable has: the first FONT['glyphs'] of extra.txt, read from the built
# executable (fontgen.exe_glyphs: one built before a glyph was appended lacks it); the original executable has none. A
# character the target lacks is drawn plain when it has a plain form (accents, … as ..., – — as -) and refused otherwise (it
# would draw as another glyph).
import tempfile
import fontgen; from dws import bytecode
EXTRA_ORDER = list(fontgen.extra_map())              # every extra glyph, in code order (F040, F041...)
EXTRA_CHARS = set(EXTRA_ORDER)
FONT = {'extra': False, 'glyphs': 0, 'chars': frozenset(), 'of': 'the original executable', 'stripped': set(),
        'name': 'original'}                           # set_font; name: the executable's font (original, a, b: fontgen.exe_font)
FONT_GLYPHS_GIVEN = None                              # --font-glyphs N (build-full.sh: the worktree it builds)
FONT_NAME_GIVEN = None                                # --font NAME (build-full.sh: the FONT it builds with)
EXE_DIR_GIVEN = None                                  # --exe-dir DIR: the built executable of --exe mods/species/story-state
EXE_DIRS = {'mods': MODS_EXE_DIR, 'species': SPECIES_EXE_DIR, 'story-state': STORY_STATE_EXE_DIR}


def exe_dir(exe):
    """The folder of the built executable of a mod target (--exe-dir wins)."""
    return os.path.abspath(EXE_DIR_GIVEN) if EXE_DIR_GIVEN else os.path.join(ROOT, EXE_DIRS[exe])


def set_font(exe):
    """FONT for a target: the original executable has no extra glyph; a mod executable the first N of extra.txt, N from
    --font-glyphs, else from its build (fontgen.exe_glyphs), else (nothing built) all of them."""
    if exe == 'original':
        n, of = 0, 'the original executable'
    elif FONT_GLYPHS_GIVEN is not None:
        n, of = min(FONT_GLYPHS_GIVEN, len(EXTRA_ORDER)), f'the target executable (--font-glyphs {FONT_GLYPHS_GIVEN})'
    else:
        n, src = fontgen.exe_glyphs(exe_dir(exe))
        of = f'the executable of --exe {exe} ({os.path.relpath(src, ROOT) if src else os.path.relpath(exe_dir(exe), ROOT) + ": not built"})'
        if n is None: n = len(EXTRA_ORDER)
    name = 'original' if exe == 'original' else FONT_NAME_GIVEN or fontgen.exe_font(exe_dir(exe))[0] or fontgen.FONT_DEFAULT
    FONT.update({'extra': exe != 'original', 'glyphs': n, 'chars': frozenset(EXTRA_ORDER[:n]), 'of': of, 'stripped': set(),
                 'name': name, 'chinese': False})
    bytecode.CHINESE_CODES = {}
    bytecode.CHINESE_REVERSE = {}


def proportional():
    """Whether the target's font is placed to the pixel (FONT a or b, docs/mods/font.md "Fonts"): its own advances, a
    4-pixel space, and dialogue rows packed one byte a letter (fontgen.ROW_BYTES)."""
    return FONT['name'] in ('a', 'b')


def font_lacks(c):
    """Why the target's font lacks c, which extra.txt has (a newer glyph than its executable), as a phrase."""
    code = fontgen.index_to_code(EXTRA_ORDER.index(c))
    if not FONT['extra']:
        return f'only the mod executables have it (F{code & 0xFFF:03X}: --exe mods, species or story-state)'
    return (f'{FONT["of"]} has {FONT["glyphs"]} extra glyphs and `{c}` is F{code & 0xFFF:03X}: rebuild it with patch 0024 '
            f'as it is since 2026-10-14 (tools/mods.sh prepare/build; docs/mods/font.md)')
TRIMMED_NPCS = False
NPC_SLOTS = {'max': 8}                                # placed Digimon per screen: 8, 16 with --exe story-state (build.compile_sources)


@functools.lru_cache(maxsize=None)
def strip_char(c):
    """The plain form of a character a font lacks: the letter without its accent, … as ..., – — as -; '' to leave it out."""
    c = {'ñ': 'n', 'Ñ': 'N', '¿': '', '¡': '', '·': '.', '«': '"', '»': '"', '–': '-', '—': '-', '♪': ''}.get(c, c)
    return ''.join(x for x in unicodedata.normalize('NFKD', c) if not unicodedata.combining(x))


def plain(text):
    """Keep the characters the target font has; strip accents, ñ, ¿¡... from the rest."""
    out = []
    for c in unicodedata.normalize('NFC', text):
        if c in FONT['chars']:
            out.append(c); continue
        d = strip_char(c)
        if d != c:
            FONT['stripped'].add(c)
        out.append(d)
    return ''.join(out)


# The compiler keeps its target font for compatibility; the layout API takes it explicitly.
from .text import layout as text_layout
from .text.profiles import UNPACKED_KEYS, packed_key, ROW_PIXELS
NAME_PX = text_layout.NAME_PX
MAX_UNITS = text_layout.MAX_UNITS
CODE_UNIT = text_layout.CODE_UNIT
LAST_ROW_PX = text_layout.LAST_ROW_PX


def text_px(s):
    return text_layout.text_px(s, FONT)


def text_units(s):
    return text_layout.text_units(s)


def text_bytes(s):
    return text_layout.text_bytes(s)


def fits(s, last_row=False, packed=True):
    return text_layout.fits(s, FONT, last_row, packed)


def row_limit(packed=True):
    return text_layout.row_limit(FONT, packed)


def row_size(s, packed=True):
    return text_layout.row_size(s, FONT, packed)


def wrap(text, lines_per_page, packed=True):
    return text_layout.wrap(plain(text), lines_per_page, FONT, packed)


def quote(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


class Backend:
    """The state of one build: scripts with their events, placements, new scripts, rebuilt maps."""
    def __init__(self):
        self.label_n = 0
        n = names()                             # lower-cased name -> id, for item("Meat"), species("Veemon")...
        self.items, self.techs, self.digimon = n['item'], n['tech'], n['species']
        self.scripts = {}                       # script -> {'entities': {}, 'events': [], 'subs': []}
        self.maphead = None                     # MAPHEAD.SCN rebuilt by new_scripts()
        self.city = None                        # the `city { }` declaration (tools/dws/city.py): a table in a MAPHEAD section
        self.placements = []                    # (screen, slot, digimon id, {field: value}, line, like slot)
        self.new_slots = []                     # (screen, slot, digimon id, line): placements into empty slots
        self.default_sections = []              # (screen, section, digimon id): wild battle stubs if missing
        self.grown = {}                         # disc path -> (bytes, sectors, original sectors) when sectors grew
        self.maps = {}                          # disc path -> rebuilt .MAP
        self.new_scripts = {}                   # new script id -> {'screen': N, 'empty': bool}

    def label(self, hint='q'):
        self.label_n += 1; return f'q_{hint}{self.label_n}'

    def gen_event(self, sec, replace, body, ents, path):
        """The events of a DWS program are generated code already: a replaced section only needs its END."""
        out = list(body)
        if replace: out.append('    END_SECTION')
        return out


def names():
    """Lower-cased names -> ids of items, techniques and species (docs/data, plus content/species)."""
    digimon = {}
    rows = dict(DIGI_DATA)
    if _species is not None and any(t < _species.NUM_ORIGINAL for t in rows):
        # an id of the disc without a file keeps its disc name (the story that names it compiles; the species is empty):
        # docs/data/species.csv (species.disc_names), required
        for t, name in _species.disc_names().items():
            if t not in rows and name: rows[t] = {'name': name}
    for t, r in sorted(rows.items()):                        # content/species (tools/species.py), the lowest id first
        digimon.setdefault(r['name'].strip().lower(), t)
    return {'item': load_names('items.csv'), 'tech': load_names('techs.csv'), 'species': digimon}


# ---------------------------------------------------------------- integration
def ensure_dis():
    """The disassembly of the disc's DG.SCN, made again when tools/dws/bytecode/__main__.py changed (its text decoding is in the files: a cache
    made before the 2026-10-14 button fix re-encoded × and △ the other way)."""
    if DIS_CACHE != DIS_DEFAULT:                       # (the story build points it at the text it generated: kept as it is)
        if not os.path.exists(os.path.join(DIS_CACHE, 'dg.scn.lst')):
            raise BackendError('missing generated story cache index; rebuild the owned story sources')
        return
    stamp = bytecode.source_digest()
    sp = os.path.join(DIS_CACHE, 'bytecode.sha1')
    if os.path.exists(os.path.join(DIS_CACHE, 'dg.scn.lst')) and os.path.exists(sp) and open(sp).read() == stamp: return
    new = f'{DIS_CACHE}.new-{os.getpid()}'; old = f'{DIS_CACHE}.old-{os.getpid()}'
    dis(DG_SCN, new)
    open(os.path.join(new, 'bytecode.sha1'), 'w').write(stamp)
    if os.path.exists(DIS_CACHE): os.replace(DIS_CACHE, old)
    os.replace(new, DIS_CACHE); shutil.rmtree(old, ignore_errors=True)


SEC_RE = re.compile(r'\.section\s+(\d+)\s+(\S+)')


def new_scripts(comp, workdir, mh):
    """Creates the DG.SCN entries of `script new for screen N` and points the
    screens' MAPHEAD sections at them. Returns the edited MAPHEAD text.

    A new script starts as a copy of the screen's current script, or with
    `empty` as a stub END_SECTION for each of its sections: the engine jumps to
    a section by number (talking to slot K, stepping on trigger tiles...) and a
    missing one would run from a NULL pointer (getScriptSection returns 0)."""
    lst = os.path.join(workdir, 'dg.scn.lst')
    for sid, info in sorted(comp.new_scripts.items()):
        scr = info['screen']
        mh = ensure_screen_section(mh, scr)
        pat = re.compile(rf'(SET_SCRIPT\s+)(\d+)(,\s*{scr})\b')
        bases = sorted({int(m.group(2)) for m in pat.finditer(mh)})
        if not bases:
            raise BackendError(f'screen {scr}: no SET_SCRIPT for it in MAPHEAD')
        base = bases[0]
        mh = pat.sub(lambda m: f'{m.group(1)}{sid}{m.group(3)}', mh)
        src = open(os.path.join(workdir, f'script_{base:03d}.scn.txt'), encoding='utf-8').read().splitlines()
        if info['empty']:
            secs = [int(m.group(1)) for m in map(SEC_RE.match, src) if m]
            text = [f'; script {sid}: new, empty, for screen {scr} (sections of script {base} as stubs)'] + \
                   [f'.section {k} stub{k}' for k in secs] + ['']
            for k in secs:
                text += [f'stub{k}:', '    END_SECTION']
        else:
            text = [f'; script {sid}: new, a copy of script {base} for screen {scr}'] + \
                   [l for l in src if not l.startswith('.tail')]
        open(os.path.join(workdir, f'script_{sid:03d}.scn.txt'), 'w', encoding='utf-8').write('\n'.join(text) + '\n')
        with open(lst, 'a') as f:
            f.write(f'.entry {sid} script_{sid:03d}.scn.txt 1\n')
        info['base'] = base
    return mh


try:                                                      # every species (tools/species.py, content/species)
    import species as _species
    DIGI_DATA = _species.all_rows()
except ImportError:
    _species, DIGI_DATA = None, {}
EXTRA_SPECIES = {t: r for t, r in DIGI_DATA.items() if t >= 180}   # ids 180+: need --exe species
from enemy_movesets import load as load_enemy_movesets
ENEMY_MOVESETS = load_enemy_movesets()


def native_screen_metadata():
    """Story-visible native screens, with all names and flags from owned JSON.

    The visibility list preserves the compiler's native screen set independently
    of the executable's reserved rows. A deleted screen has no compiler entry.
    """
    import content
    with open(os.path.join(ROOT, 'content/tables/story-screens.json')) as f:
        ids = json.load(f)['nativeScreenIds']
    if (not isinstance(ids, list) or any(type(i) is not int or not 0 <= i < 255 for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError('story-screens.json: nativeScreenIds must be unique native screen ids')
    rows = content.load_screens() or {}
    visible = {i: rows[i] for i in ids if i in rows}
    files = {i: x['file'] for i, x in visible.items()}
    flags = {i: (x.get('sound_bank', 0) & 0x1F) | (0x20 if x.get('flag20') else 0)
                | (0 if x.get('day_night', True) else 0x40) | (0x80 if x.get('reads_digimon') else 0)
             for i, x in visible.items()}
    return files, flags


DISC_MAP_FILES, DISC_MAP_FLAGS = native_screen_metadata()
# the screens >= 255: their files in content/screens (and SCREEN_CONTENT=dir:dir of a mod), tools/screens.py
import screens as SCR                                     # noqa: E402
MAP_FILES, MAP_FLAGS = {}, {}                             # the disc's screens and the new ones (set_screen_dirs)
SCREEN_DIRS, NEW_SCREENS = [], {}


def set_screen_dirs(dirs):
    """The screen files beside content/screens (SCREEN_CONTENT): NEW_SCREENS, and MAP_FILES/MAP_FLAGS with their rows."""
    global SCREEN_DIRS, NEW_SCREENS
    SCREEN_DIRS = [d for d in dirs if d]
    NEW_SCREENS = SCR.load(SCREEN_DIRS)
    MAP_FILES.clear(); MAP_FILES.update(DISC_MAP_FILES); MAP_FLAGS.clear(); MAP_FLAGS.update(DISC_MAP_FLAGS)
    for i, x in NEW_SCREENS.items():
        MAP_FILES[i] = x['file']
        MAP_FLAGS[i] = (x.get('sound_bank', 0) & 0x1F) | (0 if x.get('day_night', True) else 0x40) | (0x80 if x.get('reads_digimon') else 0)


# ---------------------------------------------------------------- the build's settings
# What a build reads from its caller: the command line takes them from the environment (configure() with nothing given,
# at import), tools/derive gives each story pass its own (docs/derive.md, finding 6). rule: nothing
# below reads the environment after configure(); a setting is one of these globals
IMPORTED_NPCS = False    # --imported-npcs: this disc's DIGI.DAT has the imported species, so --exe mods may place them, and its partner can be one
MAPS_DIRS = []           # DWS_MAPS=dir:dir: a mod's retouched maps (new exits, trigger tiles) the story's placements keep
RELAYOUT = False         # DWS_RELAYOUT=1: the disc is built with --relayout (build-full.sh), so DG.SCN may grow
PACK_ASCII = False       # SCNASM_PACK_ASCII=1: the texts store letters as one byte (bytecode asm --pack-ascii, patch 0145)
LOCKS_READ_ONLY = False  # the mods' save.lock files are only read (tools/derive: a lock that would grow stops the build)


def configure(screen_dirs=None, maps=None, relayout=None, pack_ascii=None, text_zones=None, locks_read_only=False):
    """Sets the build's settings; a setting not given (None) comes from the environment as the command line has it:
    SCREEN_CONTENT, DWS_MAPS, DWS_RELAYOUT, SCNASM_PACK_ASCII, TEXT_ZONES (a test build of some zones of a source)."""
    global MAPS_DIRS, RELAYOUT, PACK_ASCII, LOCKS_READ_ONLY
    env = os.environ.get
    set_screen_dirs(screen_dirs if screen_dirs is not None else env('SCREEN_CONTENT', '').split(os.pathsep))
    MAPS_DIRS = [d for d in (maps if maps is not None else env('DWS_MAPS', '').split(os.pathsep)) if d]
    RELAYOUT = relayout if relayout is not None else env('DWS_RELAYOUT') == '1'
    PACK_ASCII = pack_ascii if pack_ascii is not None else env('SCNASM_PACK_ASCII') == '1'
    LOCKS_READ_ONLY = locks_read_only
    from . import textbank
    textbank.TEXT_ZONES = (text_zones if text_zones is not None else env('TEXT_ZONES', '')).replace(',', ' ').split()


def dis(src, outdir):
    """tools/dws/bytecode/__main__.py dis in this process; a failure raises."""
    r = bytecode.dis(src, outdir)
    if r.returncode: raise BackendError(f'bytecode dis {os.path.relpath(src, ROOT)}: {r.stderr.strip()}')


def _maphead_dis_folder(folder):
    """The folder of the shared disassembly of the disc's MAPHEAD.SCN for what this run is now (its bytes, the codec's
    sources and the reading of one-byte letters), inside `folder`."""
    import hashlib
    h = hashlib.sha1(open(MAPHEAD_SCN, 'rb').read())
    h.update(bytecode.source_digest().encode()); h.update(repr(bytecode.READ_PACKED).encode())
    return os.path.join(folder, 'maphead-dis-' + h.hexdigest()[:20])


def cache_maphead_dis(folder):
    """The disc's MAPHEAD.SCN disassembled into `folder` (build_maphead takes it from there): once for the passes of a
    build, which each disassembled the same file. Written beside, then renamed: a reader sees all of it or none."""
    d = _maphead_dis_folder(folder)
    made = lambda: os.path.isfile(os.path.join(d, 'maphead.scn.txt'))
    if made(): return d
    tmp = f'{d}.{os.getpid()}.part'
    shutil.rmtree(tmp, ignore_errors=True)
    dis(MAPHEAD_SCN, tmp)
    try:
        # An empty folder is not a disassembly: the web builder makes each job's recorded folders before its files, so
        # a pass can find this folder before the pass that writes it has finished (and then lists nothing).
        if os.path.isdir(d) and not os.listdir(d): os.rmdir(d)
        os.rename(tmp, d)
    except OSError: shutil.rmtree(tmp, ignore_errors=True)       # (another run's, the same files)
    if not made(): raise OSError(f'{d}: no maphead.scn.txt')    # (dis_maphead disassembles here instead)
    return d


def dis_maphead(outdir):
    """dis(MAPHEAD_SCN, outdir), taken from the shared disassembly of the build ($DWS_BASE_VIEWS) when it has one."""
    folder = os.environ.get('DWS_BASE_VIEWS')
    if folder and os.path.isdir(folder):
        try:
            d = cache_maphead_dis(folder)
            os.makedirs(outdir, exist_ok=True)
            for f in os.listdir(d): shutil.copyfile(os.path.join(d, f), os.path.join(outdir, f))
            return
        except OSError:
            pass
    dis(MAPHEAD_SCN, outdir)


def has_section(mh, scr):
    """Whether the MAPHEAD text has a line starting `sec<scr>:` (a plain search, not a regex over the whole text)."""
    lab = f'sec{scr}:'
    return mh.startswith(lab) or f'\n{lab}' in mh


NEXT_SECTION = re.compile(r'^sec\d+:', re.M)


class SectionSpan:
    """What `re.search(rf'^sec{n}:.*?(?=^sec\\d+:|\\Z)', mh, re.S | re.M)` finds: the text of a MAPHEAD section, up to the next
    `sec<N>:` line or the end (group(0), start(), end()); None when there is none."""
    def __init__(self, mh, a, b): self.mh, self.a, self.b = mh, a, b
    def group(self, n=0): return self.mh[self.a:self.b]
    def start(self): return self.a
    def end(self): return self.b


def find_section(mh, scr):
    lab = f'sec{scr}:'
    a = 0 if mh.startswith(lab) else mh.find(f'\n{lab}') + 1
    if a <= 0 and not mh.startswith(lab): return None
    m = NEXT_SECTION.search(mh, a + len(lab))
    return SectionSpan(mh, a, m.start() if m else len(mh))


def ensure_screen_section(mh, scr):
    """MAPHEAD text with a section for screen `scr`: a new screen (>= 255) without one gets the one its screen file
    describes (tools/screens.py synth_section), which the story then edits; tools/screens.py moves it into SCRN.DAT."""
    if has_section(mh, scr) or not SCR.is_new(scr): return mh
    if scr not in NEW_SCREENS:
        raise BackendError(f'screen {scr} is a new screen (>= 255) without a file: content/screens/{scr}-<name>.json '
                           '(tools/screens.py; SCREEN_CONTENT for a mod\'s own folder)')
    return SCR.add_section(mh, scr, SCR.synth_section(scr, NEW_SCREENS[scr], mh))
_SLOTS = {}


def screen_slots(screen):
    """The placed Digimon of a screen's .MAP on the player's disc: [{'slot', 'species', 'entity', 'x', 'z'}] (a slot with no
    Digimon is left out). `entity` is the slot's script id: the number the screen's script calls it by, and its talk
    section; usually 5 + slot, but some slots share one (the four keepers of the Item Shop are all entity 5). [] when the
    screen has no .MAP on the disc."""
    return _map_slots(screen)[0]


def next_free_slot(screen):
    """The slot a new NPC of `screen` goes in: the .MAP's slots are filled in order (`new_slot_entry`)."""
    return _map_slots(screen)[1]


def _map_slots(screen):
    if screen in _SLOTS: return _SLOTS[screen]
    import dwmap
    src = map_path(MAP_FILES.get(screen))
    out = []; n = 0
    if src:
        m = dwmap.MapFile(open(src, 'rb').read()); n = len(m.digimon)
        for k, d in enumerate(m.digimon):
            if d['type'] in (-1, 255): continue
            out.append({'slot': k, 'species': d['type'], 'entity': d['scriptId'], 'x': d['posX'], 'z': d['posZ']})
    _SLOTS[screen] = (out, n)
    return _SLOTS[screen]


def slot_entity(screen, slot):
    """The entity number of `slot` on `screen` (its .MAP script id), or 5 + slot for a slot the .MAP does not have."""
    return next((d['entity'] for d in screen_slots(screen) if d['slot'] == slot), 5 + slot)


def model_size(dig):
    """Bytes malloc3 takes for a Digimon's model (whole sectors, docs/mods/models.md)."""
    if dig >= 180:
        return (_species.model_size(dig) + 0x7FF) & ~0x7FF if _species else 0
    import membudget                                         # the model of its species file (content/species model.name)
    path, _ = membudget.model_file(dig)
    return (os.path.getsize(path) + 0x7FF) & ~0x7FF if os.path.exists(path) else 0


def check_model_heap(body, dig, screen, ln):
    """NPC models are malloc3'd from a heap of ~193 KB that also holds other
    screen data; measured: Native Forest by day has 80 KB of models and 89 KB
    free. If the models loaded on one path of the screen's setup exceed the
    budget, malloc3 fails and the game hangs on the loading screen."""
    lines = body.splitlines()
    k = next(i for i, l in enumerate(lines) if re.match(rf'\s*SET_DIGIMON\s+{dig},', l))
    lo = k
    while lo > 0 and not re.match(r'^\S.*:', lines[lo - 1]) and 'IF ' not in lines[lo - 1]: lo -= 1
    hi = k
    while hi + 1 < len(lines) and not re.match(r'^\S.*:', lines[hi + 1]) and 'JUMP_TO' not in lines[hi + 1]: hi += 1
    loaded = {int(m.group(1)) for l in lines[lo:hi + 1] for m in [re.match(r'\s*LOAD_DIGIMON\s+(\d+)', l)] if m}
    total = sum(model_size(d) for d in loaded)
    if total > MODEL_HEAP_BUDGET:
        names = ', '.join(f'{DIGI_DATA[d]["name"]} {model_size(d) // 1024} KB' for d in sorted(loaded))
        raise BackendError(f'screen {screen} would load {total // 1024} KB of models ({names}); '
                         f'about {MODEL_HEAP_BUDGET // 1024} KB fit in the heap. Replace the other Digimon of '
                         f'that screen too, or pick a smaller one', ln)


def set_moves(e, dig, ln):
    if dig in ENEMY_MOVESETS:
        moves, weights = ENEMY_MOVESETS[dig]
        for k in range(4):
            e[f'move{k}'] = moves[k]
            e[f'prio{k}'] = weights[k]
        return
    nmoves = len(DIGI_DATA[dig]['moves'].split()) if DIGI_DATA.get(dig, {}).get('moves') else 0
    # An NPC-only species (a twin such as the big Whamon, id 146) has no techniques: placed, it can talk but not fight.
    for k in range(3):                                      # animation ids 0x2E + index into its technique list
        e[f'move{k}'] = 0x2E + k if k < nmoves else 255
    e['move3'] = 255
    # A noncombat template (for example Unimon in MIHA05) has zero priorities.
    # Assigning techniques alone leaves its replacement unable to choose an attack.
    if nmoves and not any(e.get(f'prio{k}', 0) for k in range(min(3, nmoves))):
        for k, priority in enumerate((40, 30, 30, 0)):
            e[f'prio{k}'] = priority if e[f'move{k}'] != 255 else 0


def new_slot_entry(m, screen, slot, dig, stats, ln, like, dwmap, section=None):
    """`place` into an empty slot: a new .MAP entry copied from a template slot (`like slot J`,
    otherwise the first one that walks a path), at `at X, Z` with its path shifted along,
    talking/fighting through section 5+slot."""
    used = len(m.digimon)
    if slot != used:
        raise BackendError(f'screen {screen} has {used} placed Digimon (slots 0-{used - 1}); '
                         f'a new one goes in slot {used} (slots are filled in order)', ln)
    if slot >= NPC_SLOTS['max']:
        raise BackendError(f'screen {screen} already has {NPC_SLOTS["max"]} placed Digimon (MAP_DIGIMON_TABLE[{NPC_SLOTS["max"]}]'
                           + ('; --exe story-state has 16 slots)' if NPC_SLOTS['max'] == 8 else ')'), ln)
    if 'posX' not in stats: raise BackendError(f'a new slot needs a position: `at X, Z`', ln)
    if like is not None:
        if like >= used: raise BackendError(f'`like slot {like}`: screen {screen} has slots 0-{used - 1}', ln)
        tpl = m.digimon[like]
    else:
        k = template_slot(m)
        tpl = m.digimon[k] if k is not None else None
    if tpl is None:
        e = {k: 0 for k in dwmap.DIGI_FIELDS}
        e.update({'followMode': 12, 'trackingRange': 1000, 'hp': 500, 'mp': 500, 'currentHP': 500, 'currentMP': 500,
                  'off': 100, 'def': 100, 'speed': 100, 'brain': 100, 'bits': 100, 'prio0': 40, 'prio1': 30, 'prio2': 30})
        e['aiSections'] = [0, -1, -1, -1, -1, -1, -1, -1]; e['waypoints'] = [[60, 0, 0]]
    else:
        e = json.loads(json.dumps(tpl))
    x, z = stats['posX'], stats['posZ']
    if stats.pop('still', None):                        # stands where it is put: the template's path is not copied
        e['aiSections'] = [0, -1, -1, -1, -1, -1, -1, -1]; e['waypoints'] = [[60, 0, 0]]
        tpl = None; e['fleeX'], e['fleeZ'] = x, z
    if tpl is not None:
        dwmap.shift_path(e, x - e['posX'], z - e['posZ'])
    else:
        e['fleeX'], e['fleeZ'] = x, z
    y = next((w['y'] for w in m.warps if w['targetMap'] != -1 and w.get('y')), 0)   # the ground of screens 4, 53 and 163 is not at height 0
    e.update(type=dig, posX=x, posY=y, posZ=z, scriptId=section if section is not None else 5 + slot)
    set_moves(e, dig, ln)
    for k, v in stats.items():
        if k in ('posX', 'posZ'): continue
        e[k] = v
        if k in ('hp', 'mp'): e['current' + k.upper()] = v
    tx, tz = dwmap.world_to_tile(x, z)
    if not (0 <= tx < 100 and 0 <= tz < 100): raise BackendError(f'({x}, {z}) is outside the map', ln)
    if m.collision[tz * 100 + tx] & 0x80:
        near = nearest_walkable(m, x, z)
        raise BackendError(f'({x}, {z}) is a wall tile ({tx},{tz}) of screen {screen}'
                           + (f'; the nearest walkable point is {near}' if near else ''), ln, walk_hint(screen, m))
    for k, w in enumerate(e['waypoints']):
        if k < 8 and e['aiSections'][k] in (1, 2):
            wx, wz = dwmap.world_to_tile(w[0], w[2])
            if not (0 <= wx < 100 and 0 <= wz < 100) or m.collision[wz * 100 + wx] & 0x80:
                raise BackendError(f'its path (copied from the NPC it behaves like) goes to ({w[0]}, {w[2]}), a wall tile', ln,
                                   'move it (at=) or pick another NPC to behave like (behaves_like=); ' + walk_hint(screen, m))
    m.digimon.append(e); m.digimon_count = len(m.digimon)
    return e


def template_slot(m):
    """The .MAP slot a new NPC copies when no `like` is given: the first that walks a path, else the last one (None: none)."""
    k = next((i for i, d in enumerate(m.digimon) if any(a in (1, 2) for a in d['aiSections'])), None)
    return k if k is not None else (len(m.digimon) - 1 if m.digimon else None)


def nearest_walkable(m, x, z):
    """The centre of the walkable tile (no wall bit) nearest to (x, z), in world units, or None."""
    import dwmap
    best = None
    for i, v in enumerate(m.collision):
        if v & 0x80: continue
        wx, wz = dwmap.tile_to_world(i % 100, i // 100)
        d = (wx - x) ** 2 + (wz - z) ** 2
        if best is None or d < best[0]: best = (d, (wx, wz))
    return best[1] if best else None


def map_path(name):
    """The .MAP NAME as the story compiler starts from: the disc's assets with the Digimon list of content/maps
    (tools/content.py built_map_path), or None."""
    src = next(iter(glob.glob(os.path.join(ROOT, f'extracted/MAP/*/{name}.MAP'))), None) if name else None
    if not src: return None
    import content
    return content.built_map_path(os.path.relpath(src, os.path.join(ROOT, 'extracted')))


def map_source(screen):
    """The screen's .MAP on the extracted disc (relative to the repository), or None."""
    src = map_path(MAP_FILES.get(screen))
    return os.path.relpath(src, ROOT) if src else None


def walk_hint(screen, m=None):
    """Where a new NPC can stand on a screen, in words: the box of its walkable tiles and the overlay that draws them."""
    import dwmap
    src = map_source(screen)
    if m is None and src: m = dwmap.MapFile(open(os.path.join(ROOT, src), 'rb').read())
    box = dwmap.walk_box(m) if m is not None else None
    out = (f'the walkable tiles are inside x {box[0]}..{box[1]}, z {box[2]}..{box[3]} (not every point of that box)'
           if box else 'the screen has no walkable tile')
    if src:
        png = os.path.splitext(os.path.basename(src))[0].lower() + '.png'
        out += f'; python3 tools/dwmap.py overlay {src} {png} draws them, with the coordinates every 500'
    return out


def story_state_heap():
    """The malloc3 heap of the story-state executable (docs/mods/story-state-engine.md "Memory"): from the end of its bss to the
    stack limit, minus the 8-byte sentinel. The built executable's link map says; else the link-time minimum."""
    mm = open(os.path.join(ROOT, 'build/decomp-story-state/include/dw/memmap.h'), encoding='utf-8').read()
    stack = int(re.search(r'#define STACK_ADDR\s+(0x[0-9A-Fa-f]+)', mm).group(1), 16) - \
        int(re.search(r'#define STACK_SIZE_KB\s+(0x[0-9A-Fa-f]+)', mm).group(1), 16) * 1024
    try:
        text = open(os.path.join(ROOT, STORY_STATE_EXE_DIR, 'SLUS_010.32.elf.map'), encoding='utf-8', errors='replace').read()
        end = int(re.search(r'(0x[0-9a-f]+)\s+main_BSS_END = \.', text).group(1), 16)
        return stack - end - 8
    except (OSError, AttributeError):
        return int(re.search(r'#define MIN_HEAP\s+(0x[0-9A-Fa-f]+)', mm).group(1), 16)


# the clock in a setup rule: STORE_DATE p105 writes year, day, hour, minute to p105-p108 (the base's MAPHEAD does the same)
P_SETUP_DATE = 105
CLOCK_PSTAT = {f'clock.{f}': f'p{P_SETUP_DATE + k}' for k, f in enumerate(('year', 'day', 'hour', 'minute'))}


def presence_if(c, screen, slot):
    """A presence condition (tools/dws/presence.py tree) as the clauses of a MAPHEAD `IF`, or None for `always`. The IF folds left to
    right without grouping, so a flat `and` or a flat `or` of atoms is what it can say, or a group whose first term is such a group
    (`(a or b) and c`); anything else is refused."""
    def atom(a):
        neg = a[0] == 'not'
        if neg: a = a[1]
        if a[0] == 'trig': return ('not ' if neg else '') + f'trigger {a[1]}'
        if a[0] == 'cmp' and (re.fullmatch(r'p\d+', a[1]) or a[1] in CLOCK_PSTAT):
            op = {'==': '!=', '!=': '==', '>=': '<', '<': '>=', '<=': '>', '>': '<='}[a[2]] if neg else a[2]
            return f'{CLOCK_PSTAT.get(a[1], a[1])} {op} {a[3]}'
        raise BackendError(f'presence screen {screen} slot {slot}: only triggers, flags, the clock and pstat comparisons are compiled into MAPHEAD')
    if c[0] == 'true': return None
    if c[0] == 'false': return 'trigger 0, and not trigger 0'
    def chain(n):
        """`((a or b) and c) or d` is the left fold itself: only the first term of a group may be a group."""
        if n[0] not in ('and', 'or'): return atom(n)
        if any(x[0] in ('and', 'or') or (x[0] == 'not' and x[1][0] in ('and', 'or')) for x in n[1][1:]) \
                or (n[1][0][0] == 'not' and n[1][0][1][0] in ('and', 'or')):
            raise BackendError(f'presence screen {screen} slot {slot}: an `and` inside an `or` (or the reverse) does not fit one MAPHEAD IF '
                               f'unless the inner group comes first (`(a or b) and c`: the IF folds left to right)')
        return f', {n[0]} '.join([chain(n[1][0])] + [atom(x) for x in n[1][1:]])
    if c[0] in ('and', 'or'): return chain(c)
    return atom(c)


def once_date(text):
    """MAPHEAD without the `STORE_DATE` of a presence rule that an earlier one of the same setup section already ran (the
    buffer has little room): from the section's start, through presence blocks and lines that neither branch nor write
    the clock's pstats, the date stored first is still there."""
    out = []; have = False
    for line in text.splitlines(keepends=True):
        code = line.split(';')[0].strip()
        if code == f'STORE_DATE p{P_SETUP_DATE}':
            if have: continue
            have = True
        elif re.fullmatch(r'dws_presence_\d+_\d+:', code) or re.match(r'IF .*, else dws_presence_\d+_\d+$', code) or not code:
            pass
        elif not re.match(r'(LOAD_DIGIMON|SET_DIGIMON|SET_BGM|SET_SCRIPT) ', code) and \
                not re.fullmatch(r'SET_PSTAT p(?!10[5-8]\b)\d+, \d+', code):
            have = False
        out.append(line)
    return ''.join(out)


def keep_orig(own):
    """own.orig, the map as the recipe made it, made once. rule: story passes run side by side (tools/derive), so a pass
    never sees a half-copied .orig (copied under a name of its own, then linked), and a pass that copied the map after
    another had already edited it never replaces that one's .orig (the link fails when it exists; the first .orig made
    was copied before any pass wrote the map, since a pass writes it only after its .orig exists)."""
    tmp = f'{own}.orig.{os.getpid()}'
    shutil.copyfile(own, tmp)
    try:
        if not hasattr(os, 'link'):                     # (Pyodide: no os.link, and one process: no race)
            raise OSError('no links')
        os.link(tmp, own + '.orig')
    except FileExistsError:
        pass
    except OSError:                                     # (a file system without links)
        if not os.path.isfile(own + '.orig'): os.replace(tmp, own + '.orig')
    finally:
        if os.path.exists(tmp): os.remove(tmp)


def mirror_like_screens(maps, inplace_maps, screen_rel, report):
    """A new screen made "like" an original one (its file's "maphead": {"like": N}, tools/screens.py) gets screen N's MAPHEAD
    section as the story leaves it, the spawns this program adds included; its .MAP (beside its screen file) is the recipe's
    copy of N's map, so it takes N's placed-Digimon list as placed here, or a slot the copied section spawns is missing there
    (a copy of 36 that lacked the Digimon the original placed there)."""
    import copy, dwmap
    for i, x in sorted(NEW_SCREENS.items()):
        like = (x.get('maphead') or {}).get('like')
        if like not in screen_rel or not x.get('file') or not x.get('_path'): continue
        name = x['file']
        if glob.glob(os.path.join(ROOT, f'extracted/MAP/*/{name}.MAP')): continue     # a disc map, not a copy of N's
        own = os.path.join(os.path.dirname(x['_path']), f'{name}.MAP')
        if not os.path.isfile(own):
            raise BackendError(f'screen {i} copies screen {like}\'s setup ("like": {like}) but {own} is missing: its placed '
                               f'Digimon must follow screen {like}\'s')
        if not MAP_FLAGS.get(i, 0) & 0x80:
            report.append(f'note: screen {i} ("like": {like}) does not read its placed-Digimon list; its map is left as it is')
            continue
        rel = f'MAP/NEW/{name}.MAP'
        if rel in maps: raise BackendError(f'screen {i}: its map {name}.MAP is placed on directly and copies screen {like}\'s')
        if not os.path.isfile(own + '.orig'): keep_orig(own)
        m = dwmap.MapFile(open(own + '.orig', 'rb').read())
        m.digimon = copy.deepcopy(maps[screen_rel[like]].digimon); m.digimon_count = len(m.digimon)
        maps[rel] = m; inplace_maps[rel] = own
        report.append(f'screen {i}: placed Digimon of screen {like} ({len(m.digimon)}), as its copied setup spawns them')


def heap_configure(membudget):
    """membudget set for this target (the settings heap_check and script_heap_check share) -> the keywords for screen_budget."""
    membudget.configure()                               # runner may reuse this module with a new target
    membudget.TRIMMED = TRIMMED_NPCS
    membudget.HEAP_FOR_NPCS = 0x30388
    if NPC_SLOTS['max'] > 8:                            # the story-state engine: its own heap, nothing measured per screen
        membudget.HEAP_FOR_NPCS = story_state_heap()
        # it is built on the integration branch, whose memreclaim trims every NPC model on load (npc_anim_trim.c):
        # without this the estimate used the whole MMD and was ~20 KB high on Jijimon's house (measured: 78.6 KB used, now 78)
        # (a check of --exe story-state only, which reads the story-state tree it targets: no byte of a build depends on it, and
        # the everything disc and tools/derive compile for --exe mods, where it never runs)
        membudget.TRIMMED = os.path.exists(os.path.join(ROOT, 'build/decomp-story-state/src/main/npc_anim_trim.c'))
        return {'sweep_csv': os.devnull}
    return {}


SCRIPT_HEAP_KNOWN = json.load(open(os.path.join(os.path.dirname(__file__), 'script-heap-known.json'), encoding='utf-8'))


def script_ops_of(work):
    """What the scripts a story build wrote in directory `work` (script_NNN.scn.txt) do to the heap, for script_heap_check:
    {script id: [line, ...]} of the scripts that load or place Digimon; the lines are the section and branch labels, the
    jumps and conditions (every instruction naming a label), END_SECTION and the model operations
    (LOAD_/SET_/UNLOAD_DIGIMON[16] and UNLOAD_ENTITY), each as one trimmed text line."""
    out = {}
    for name in sorted(os.listdir(work)):
        m = re.fullmatch(r'script_(\d+)\.scn\.txt', name)
        if not m: continue
        text = [l.rstrip() for l in open(os.path.join(work, name), encoding='utf-8')]
        labels = {l.strip()[:-1] for l in text if re.fullmatch(r'\s*\w+:\s*', l)}
        keep, has = [], False
        for l in text:
            t = l.strip()
            if not t or t.startswith(';') or t.startswith('"'): continue
            if t.endswith(':') and t[:-1] in labels: keep.append(t); continue
            op = t.split(None, 1)[0]
            if re.fullmatch(r'(LOAD|SET|UNLOAD)_DIGIMON(16)?|UNLOAD_ENTITY', op): keep.append(t); has = has or 'ENTITY' not in op
            elif op == 'END_SECTION' or any(x in labels for x in re.split(r'[\s,]+', t[len(op):].strip())): keep.append(t)
        if has: out[int(m.group(1))] = keep
    return out


def script_peaks(lines, res0, inst0, users0, known0, cost):
    """The most heap the model operations of a script's every section take, section by section from a setup state
    (res: resident models, inst: placed (type, slot), users: the use count of each model, known: the triggers the setup path
    settled), over every path of its jumps and conditions (the setup's own evaluation, membudget._eval_cond): cost(res, inst)
    -> bytes. A model counts one user per LOAD (and one per setup placement); SET_DIGIMON of a resident model adds its instance;
    UNLOAD takes one away and the model goes with its instances at none; UNLOAD_ENTITY (script id = slot + 5) drops that slot's
    instance. The section 254 (the screen's entry) runs first and the others start from what it left."""
    import membudget
    labels = {t[:-1]: i for i, t in enumerate(lines) if t.endswith(':') and re.fullmatch(r'\w+:', t)}
    secs = sorted((k for k in labels if re.fullmatch(r'sec\d+', k)), key=lambda k: k != 'sec254')
    peak = 0; state = (tuple(res0), tuple(inst0), tuple(sorted(users0.items())))
    for sec in secs:
        todo, seen, n, ends = [(labels[sec] + 1, state, tuple(sorted(known0.items())))], set(), 0, []
        while todo and n < 20000:
            pc, (res, inst, users), kn = todo.pop(); n += 1
            while pc < len(lines):
                key = (pc, res, inst, users, kn)
                if key in seen: break
                seen.add(key)
                t = lines[pc]
                if t.endswith(':') and re.fullmatch(r'\w+:', t):
                    if re.fullmatch(r'sec\d+:', t): break            # the next section is another event
                    pc += 1; continue
                op, _, rest = t.partition(' ')
                a = [x for x in re.split(r'[\s,]+', rest.strip()) if x]
                if re.fullmatch(r'(LOAD|SET|UNLOAD)_DIGIMON(16)?', op):
                    d = dict(users); typ = int(a[0]); kind = op.split('_')[0]
                    if kind == 'LOAD':
                        d[typ] = d.get(typ, 0) + 1
                        if typ not in res: res += (typ,)
                    elif kind == 'SET':             # a placement of a model that is resident (else nothing is placed); it takes no use of its own (measured, chaos scene)
                        if typ in res: inst += ((typ, int(a[1])),)
                    elif d.get(typ, 0) > 0:
                        d[typ] -= 1
                        if d[typ] == 0:
                            res = tuple(x for x in res if x != typ); inst = tuple(x for x in inst if x[0] != typ)
                    users = tuple(sorted(d.items()))
                    peak = max(peak, cost(res, inst))
                elif op == 'UNLOAD_ENTITY':
                    inst = tuple(x for x in inst if x[1] != int(a[0]) - 5)
                elif op == 'END_SECTION':
                    ends.append((res, inst, users)); break
                elif op == 'JUMP_TO':
                    pc = labels[a[0]]; continue
                elif op == 'IF':
                    cond, _, lab = rest.rpartition(', else ')
                    known = dict(kn)
                    v = membudget._eval_cond(cond, None, None, known)
                    if v is None:
                        todo.append((labels[lab.strip()], (res, inst, users), kn))          # (no new assumptions: they multiply the paths)
                    elif v is False:
                        pc = labels[lab.strip()]; continue
                else:
                    for x in a:                     # SET_SELECTION and the like: every label it names is a way on
                        if x in labels: todo.append((labels[x], (res, inst, users), kn))
                pc += 1
        if sec == 'sec254' and ends: state = max(ends, key=lambda e: len(e[0]) + len(e[1]))       # (what it leaves: the fullest end)
    return peak


def script_heap_check(mh, script_ops, report):
    """The heap check of what the scripts load on top of a screen's setup (heap_check sees the MAPHEAD setup only): for every
    screen whose setup names a script (SET_SCRIPT n, screen) that loads or places Digimon, each setup path is carried
    through every path of each event (section) of the script (script_peaks) and the worst point is measured as heap_check
    measures a setup (membudget.path_cost). A model an event loads stays for the events after it; this check does not follow
    that (a scene that loads in one event and ends in another is measured per event). A screen without room raises
    BackendError; the lines go to report. Screens in script-heap-known.json are reported and let through."""
    import membudget
    try:
        sweep = heap_configure(membudget)
    except Exception as e:                              # legacy callers may lack the target (as heap_check)
        if os.environ.get('DW_MODEL_ARCHIVE'): raise BackendError(f'target script heap check failed: {e}', None) from e
        report.append(f'note: membudget unavailable ({e}); the scripts\' loads are not checked')
        return
    short = []; memo = {}; at = [None]
    def cost(res, inst):                                # (on the screen being checked: talk-only NPC types keep less there)
        key = (at[0], res, inst)
        if key not in memo: memo[key] = membudget.path_cost(res, inst, at[0])['peak']
        return memo[key]
    for screen_s, sid_s in sorted({(int(b), int(a)) for a, b in re.findall(r'^\s*SET_SCRIPT\s+(\d+)\s*,\s*(\d+)', mh, re.M)}):
        lines = script_ops.get(str(sid_s)) or script_ops.get(sid_s)
        if not lines or f'sec{screen_s}:' not in mh: continue
        at[0] = screen_s
        b = membudget.screen_budget(screen_s, maphead_text=mh, **sweep)
        worst = 0
        for loads, sets, known in sorted({p for h in range(24) for p in membudget.setup_paths(mh, screen_s, h, True)}, key=repr):
            users = {}
            for t in loads: users[t] = users.get(t, 0) + 1
            for t, _ in sets: users[t] = users.get(t, 0) + 1
            worst = max(worst, script_peaks(lines, tuple(dict.fromkeys(loads)), tuple(sets), users, dict(known), cost))
        margin = b['available'] - worst
        report.append(f'screen {screen_s} heap with script {sid_s}: needs {worst // 1024} KB of {b["available"] // 1024} KB, '
                      f'margin {margin // 1024} KB' + (' (tight)' if 0 <= margin < 8 * 1024 else ''))
        if margin < 0 and str(screen_s) in SCRIPT_HEAP_KNOWN:
            report.append(f'warning: screen {screen_s} is short by {-margin} bytes at its script\'s worst point; listed as known in '
                          'tools/dws/script-heap-known.json (not checked here)')
        elif margin < 0:
            short.append(f'screen {screen_s}: script {sid_s} loads Digimon on top of the setup and the heap would be '
                         f'{-margin} bytes short at its worst point (the screen hangs there). Unload what the scene no longer needs '
                         'before it loads the next model (raw.unload_digimon), or load less at once')
    if short: raise BackendError('\n'.join(short), None)


def script_heap_record(work, maphead, report):
    """script_heap_check of the scripts in directory `work` against the MAPHEAD file `maphead` (assembled): at once, or
    left in DW_HEAP_LATER's file (heap_later) for the storyheap step, which has the build's DIGI.DAT."""
    ops = script_ops_of(work)
    if not ops: return
    import tempfile
    with tempfile.TemporaryDirectory(prefix='script-heap-') as d:
        try: dis(maphead, d)                            # (in this process: the web engine's builds have no subprocesses)
        except BackendError:                            # (a MAPHEAD the disassembler cannot read is not a build's: nothing to check against)
            report.append('note: the MAPHEAD could not be disassembled; the scripts\' loads are not checked'); return
        mh = open(os.path.join(d, 'maphead.scn.txt'), encoding='utf-8').read()
    if os.environ.get('DW_HEAP_LATER'): heap_later(os.environ['DW_HEAP_LATER'], mh, [], ops)
    else: script_heap_estimate(mh, ops, report)


def script_heap_estimate(mh, ops, report):
    """script_heap_check at once, for a build that has no model archive (the disc round trip, the toolchain's own tests): its
    numbers are an estimate of the original game's heap, which the check overstates (the original screens it flags ran), so a
    shortage is reported as a warning there. A build with DW_MODEL_ARCHIVE measures Horizon's own models and fails on one."""
    try: script_heap_check(mh, ops, report)
    except BackendError as e:
        if os.environ.get('DW_MODEL_ARCHIVE'): raise
        report.extend('warning: ' + line + ' (an estimate without the build\'s model archive: not enforced here)'
                      for line in str(e).split('\n'))


def heap_check(mh, pending, report):
    """The heap check of the screens `place` changed (pending: [(screen, species, source position)], in order) on the
    MAPHEAD text mh: each screen's setup measured (membudget.screen_budget) with the models of DW_MODEL_ARCHIVE (the
    build's DIGI.DAT), else the rough model check; its lines in report, BackendError at the first place statement of
    every screen without room. A story-build with DW_HEAP_LATER leaves it for later (heap_later, tools/derive storyheap)."""
    checked = set(); short = []
    for screen, dig, ln in pending:                         # after all of a screen's changes
        if screen in checked: continue
        checked.add(screen)
        try:
            import membudget                                # measured per screen (docs/data/memory-budget.csv)
            sweep = heap_configure(membudget)
            b = membudget.screen_budget(screen, maphead_text=mh, **sweep)
        except Exception as e:                              # legacy callers may lack extracted models
            if os.environ.get('DW_MODEL_ARCHIVE'):
                raise BackendError(f'screen {screen}: target heap check failed: {e}', ln) from e
            report.append(f'note: membudget unavailable ({e}); using the rough model check')
            sec = re.search(rf'^sec{screen}:.*?(?=^sec\d+:|\Z)', mh, re.S | re.M)
            if re.search(rf'^\s*SET_DIGIMON\s+{dig},', sec.group(0), re.M):
                try: check_model_heap(sec.group(0), dig, screen, ln)
                except BackendError as x: short.append((str(x), ln))
            continue
        report.append(f'screen {screen} heap: needs {b["peak"] // 1024} KB of {b["available"] // 1024} KB '
                      f'({"measured" if b["measured"] else "estimated"}), margin {b["margin"] // 1024} KB'
                      + (' (tight: it fits on the worst path the setup can take; play the screen once to see it load)'
                         if 0 <= b['margin'] < 8 * 1024 else ''))
        if b['margin'] < 0:
            short.append((f'screen {screen} would need {b["peak"] // 1024} KB of heap for its Digimon '
                          f'({", ".join(b["worst"])}) but only {b["available"] // 1024} KB are free there; '
                          'the loading screen would hang. Replace other Digimon of that screen, or pick a smaller one or one '
                          f'already there (its model is loaded once): python3 tools/dws.py slots {screen} lists both', ln))
            continue
        sec = re.search(rf'^sec{screen}:.*?(?=^sec\d+:|\Z)', mh, re.S | re.M).group(0)
        models = {int(t) for t in re.findall(r'^\s*LOAD_DIGIMON(?:16)?\s+(\d+)', sec, re.M)}
        if len(re.findall(r'^\s*LOAD_DIGIMON(?:16)?\s+\d+', sec, re.M)) > NPC_SLOTS['max'] or len(models) > 5:
            report.append(f'warning: MAPHEAD screen {screen} has {len(models)} distinct models; on one path at most '
                          f'5 (NPC_MODELS) and {NPC_SLOTS["max"]} LOAD_DIGIMON (LOADED_DIGIMON_MODELS) can be used')
    if short:                                               # every screen that does not fit, not only the first
        raise BackendError('\n'.join(m for m, _ in short), short[0][1])


def heap_later(path, mh, pending, script_ops=None):
    """What heap_check reads of this run, added to the JSON list at path: the MAPHEAD text, the pending screens with their
    statements' positions in the writer's files (build.source_pos: the .py line, which another process cannot map) and
    the target's NPC settings. run_heap_later checks it."""
    from .build import source_pos
    checks = json.load(open(path, encoding='utf-8')) if os.path.isfile(path) else []
    checks.append({'maphead': mh, 'trimmed_npcs': TRIMMED_NPCS, 'npc_slots': NPC_SLOTS['max'],
                   'pending': [[screen, dig, list(source_pos(ln)) if ln else None] for screen, dig, ln in pending],
                   'script_ops': script_ops or {}})
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(checks, f)


def run_heap_later(path):
    """heap_check of what story-builds with DW_HEAP_LATER=path left (heap_later), with this process's DW_MODEL_ARCHIVE
    and DW_EXE_FACTS -> its report lines; BackendError as the story-build would have raised it."""
    global TRIMMED_NPCS
    from .diag import SOURCES
    report = []
    for c in json.load(open(path, encoding='utf-8')):
        TRIMMED_NPCS, NPC_SLOTS['max'] = c['trimmed_npcs'], c['npc_slots']
        pending = [(screen, dig, tuple(pos) if pos else None) for screen, dig, pos in c['pending']]
        for _, _, pos in pending:                           # (the source line under the error, as the story-build shows it)
            if pos and pos[0] not in SOURCES:
                try: SOURCES[pos[0]] = open(pos[0], encoding='utf-8').read().split('\n')
                except OSError: SOURCES[pos[0]] = []
        heap_check(c['maphead'], pending, report)
        if c.get('script_ops'): script_heap_check(c['maphead'], c['script_ops'], report)
    return report


def place_digimon(comp, mh, report):
    """`place "X" on screen N slot K ...`: the screen's .MAP gets the new type and
    battle stats in placed-Digimon slot K (AI, waypoints and flee point are kept),
    and MAPHEAD's SET_DIGIMON for that slot loads the new type.

    If slot K is the screen's next free slot (K == number of placed Digimon), the
    .MAP gets a new entry (the file grows), MAPHEAD spawns it unconditionally right
    after SET_SCRIPT, and section 5+K of the screen's script gets a wild battle
    when the script has none (the engine runs that section on touching it; a
    missing one would run from a NULL pointer)."""
    import dwmap
    maps = {}; pending = []; inplace_maps = {}; screen_rel = {}
    pres = (comp.city or {}).get('presence') or {}
    used_rules = set()

    def spawn_lines(screen, slot, dig, ln, shared=False, retype=False, pos=None):
        """LOAD_DIGIMON + SET_DIGIMON of a slot this program adds; with a `city { presence }` rule for the slot, under its condition."""
        rules = [r for r in (pres.get(screen) or {}).get('npcs', []) if r[0] == slot]
        rule = next((r for r in rules if r[1] == dig), rules[0] if rules else None)     # (a shared slot has one rule per species)
        if rule is None:
            where = f'    SET_WREG w56, {pos[0] & 0xFFFF}\n    SET_WREG w57, {pos[1] & 0xFFFF}\n' if pos else ''
            return f'    LOAD_DIGIMON {dig}\n{where}    SET_DIGIMON {dig}, {slot}, {1 | (128 if retype else 0) | (64 if pos else 0)}\n'
        _, sp, talk, cnd = rule; used_rules.add((screen, slot))
        if retype: talk = int(talk) | 128 | (64 if pos else 0)      # bit 7: the engine gives the slot's map row this species (scriptSetDigimon), or it refuses the spawn
        if sp != dig:
            raise BackendError(f'screen {screen} slot {slot}: the presence rule names species {sp}, place() puts {dig}', ln)
        if (pres.get(screen) or {}).get('lets'):
            raise BackendError(f'screen {screen}: a presence rule with `let` names is check-only; write the condition in the npc line')
        where = f'    SET_WREG w56, {pos[0] & 0xFFFF}\n    SET_WREG w57, {pos[1] & 0xFFFF}\n' if pos else ''
        body = f'    LOAD_DIGIMON {dig}\n{where}    SET_DIGIMON {dig}, {slot}, {talk}\n'
        try:
            parts = [presence_if(cnd, screen, slot)]
        except BackendError:
            if cnd[0] != 'and': raise
            # a conjunction too mixed for one IF: one IF per group, the atoms after a group chained into its IF (`(a or b) and c and d`);
            # each false IF skips the spawn
            runs = []
            for t in cnd[1]:
                grouped = t[0] in ('and', 'or') or (t[0] == 'not' and t[1][0] in ('and', 'or'))
                if grouped and (runs and not (len(runs[-1]) == 1 and runs[-1][0][0] == 'or')): runs.append([t])
                elif grouped or not runs: runs.append([t])
                else: runs[-1].append(t)
            parts = [presence_if(r[0] if len(r) == 1 else ('and', r), screen, slot) for r in runs]
        parts = [x for x in parts if x is not None]
        if not parts: return body
        lab = f'dws_presence_{screen}_{slot}' + (f'_{dig}' if retype else '')
        date = f'    STORE_DATE p{P_SETUP_DATE}\n' if any(p in c.split() for c in parts for p in CLOCK_PSTAT.values()) else ''
        return date + ''.join(f'    IF {c}, else {lab}\n' for c in parts) + f'{body}{lab}:\n'

    for screen, slot, dig, stats, ln, like in sorted(comp.placements, key=lambda q: bool(q[3].get('share'))):    # (a shared slot after its holder's)
        share = stats.pop('share', None)
        own = stats.pop('map', None); inplace = None
        if own:                                             # the mod's own .MAP for a new screen: written where the disc has that file name,
            name = os.path.splitext(os.path.basename(own))[0]   # or, a new file name (the file of a SCREEN_CONTENT screen, MAP/NEW), edited in place
            disc = next(iter(glob.glob(os.path.join(ROOT, f'extracted/MAP/*/{name}.MAP'))), None)
            if not disc:
                rec = NEW_SCREENS.get(screen)
                if not (rec and rec.get('file') == name and os.path.isfile(own)):
                    raise BackendError(f'map {name}.MAP: the disc has no file of that name to replace (an unused one is MGEN06-10, MGEN17) '
                                       f'and it is not the file of screen {screen}\'s screen file (SCREEN_CONTENT)', ln)
                inplace = own
                if not os.path.isfile(own + '.orig'):        # the map as the recipe made it: every compile starts from it
                    keep_orig(own)
                src = own + '.orig'
            else:
                src = own
        else:
            name = MAP_FILES.get(screen)
            disc = next(iter(glob.glob(os.path.join(ROOT, f'extracted/MAP/*/{name}.MAP'))), None) if name else None
            if not disc: raise BackendError(f'screen {screen} has no .MAP (a new screen: `map: "path/NAME.MAP"`)', ln)
            src = map_path(name)                            # its Digimon list from content/maps
        rel = os.path.relpath(disc, os.path.join(ROOT, 'extracted')).replace(os.sep, '/') if disc else f'MAP/NEW/{name}.MAP'
        if inplace: inplace_maps[rel] = inplace
        if rel not in maps:
            m = dwmap.MapFile(open(src, 'rb').read())
            # a mod that retouches the screen (new exits, trigger tiles: DWS_MAPS, as the checks read it) keeps its map;
            # the Digimon list stays the one the compiler starts from (content/maps)
            for d in MAPS_DIRS:
                rp = os.path.join(d, os.path.basename(rel))
                if not own and os.path.exists(rp):
                    r = dwmap.MapFile(open(rp, 'rb').read()); r.digimon = m.digimon; m = r; break
            maps[rel] = m
        m = maps[rel]; screen_rel[screen] = rel
        mh = ensure_screen_section(mh, screen)
        sec = find_section(mh, screen)
        if not sec: raise BackendError(f'no MAPHEAD section for screen {screen}', ln)
        body = sec.group(0)
        if share:                                           # a second species in a slot another NPC holds (npc(..., shares=True)): the
            # slot keeps its .MAP entry (place, stats, talk section) and its other holder's spawn; this species is spawned into it
            # under its own presence rule, right after SET_SCRIPT, so only one of them stands there at a time
            if not any(r[0] == slot and r[1] == dig for r in (pres.get(screen) or {}).get('npcs', [])):
                raise BackendError(f'screen {screen} slot {slot}: a shared slot needs a presence rule for species {dig} (when=)', ln)
            if slot >= len(m.digimon) or m.digimon[slot]['type'] in (-1, 255):
                raise BackendError(f'screen {screen} slot {slot}: nothing holds this slot to share it with', ln)
            ins = spawn_lines(screen, slot, dig, ln, shared=True, retype=True,
                              pos=(stats['posX'], stats['posZ']) if 'posX' in stats and 'posZ' in stats else None)
            body, n = re.subn(r'(^\s*SET_SCRIPT\b.*\n)', lambda q: q.group(1) + ins, body, count=1, flags=re.M)
            if not n: raise BackendError(f'MAPHEAD screen {screen} has no SET_SCRIPT', ln)
            pending.append((screen, dig, ln))
            mh = mh[:sec.start()] + body + mh[sec.end():]
            report.append(f'screen {screen} slot {slot}: {DIGI_DATA[dig]["name"]} shares it with its other holder, by its presence rule')
            continue
        if slot >= len(m.digimon):                          # empty slot: a new entry
            if (not own or screen in NEW_SCREENS) and not MAP_FLAGS.get(screen, 0) & 0x80:   # a new screen too: its NPCs would never spawn
                raise BackendError(f'screen {screen} does not read its placed-Digimon list '
                                 '(MAP_ENTRIES flags lack 0x80)' + ('; its screen file needs "reads_digimon": true' if screen in NEW_SCREENS else ''), ln)
            section = stats.pop('section', None)
            if section is not None and not 5 <= section <= 254:
                raise BackendError(f'section {section}: a talk section is 5-254', ln)
            e = new_slot_entry(m, screen, slot, dig, stats, ln, like, dwmap, section)
            ins = spawn_lines(screen, slot, dig, ln, shared=True)
            body, n = re.subn(r'(^\s*SET_SCRIPT\b.*\n)', lambda q: q.group(1) + ins, body, count=1, flags=re.M)
            if not n: raise BackendError(f'MAPHEAD screen {screen} has no SET_SCRIPT', ln)
            comp.new_slots.append((screen, slot, dig, ln))
            scr_id = re.search(r'SET_SCRIPT\s+(\d+)', body)
            comp.default_sections.append((int(scr_id.group(1)), section if section is not None else 5 + slot, dig, screen))
            pending.append((screen, dig, ln))
            mh = mh[:sec.start()] + body + mh[sec.end():]
            near = [k for k, o in enumerate(m.digimon) if k != slot and o.get('type') not in (-1, 255, None) and 'posX' in o
                    and abs(o['posX'] - e['posX']) < 100 and abs(o['posZ'] - e['posZ']) < 100]
            if near:
                report.append(f'note: screen {screen} slot {slot}: the new {DIGI_DATA[dig]["name"]} at ({e["posX"]}, {e["posZ"]}) stands on the '
                              f'tile of slot {near[0]} ({DIGI_DATA.get(m.digimon[near[0]]["type"], {}).get("name", "?")} at '
                              f'({m.digimon[near[0]]["posX"]}, {m.digimon[near[0]]["posZ"]})): one hides the other; move one at=(x, z) '
                              f'(python3 tools/dws.py slots {screen} lists who stands where)')
            report.append(f'screen {screen} slot {slot}: new {DIGI_DATA[dig]["name"]} at ({e["posX"]}, {e["posZ"]}), '
                          f'section {section if section is not None else 5 + slot}, '
                          f'{"spawned by its presence rule" if (screen, slot) in used_rules else "spawned unconditionally"} {stats or ""}')
            continue
        if like is not None: raise BackendError(f'`like slot` is only for a new (empty) slot', ln)
        if 'section' in stats: raise BackendError(f'`section` is only for a new (empty) slot', ln)
        if m.digimon[slot]['type'] in (-1, 255):
            raise BackendError(f'screen {screen} has no placed Digimon in slot {slot} '
                             f'(slots in use: {[i for i, d in enumerate(m.digimon) if d["type"] not in (-1, 255)]})', ln)
        e = m.digimon[slot]; old = e['type']
        e['type'] = dig
        set_moves(e, dig, ln)
        still = stats.pop('still', None)
        for k, v in stats.items():
            e[k] = v
            if k in ('hp', 'mp'): e['current' + k.upper()] = v
        if still:                                           # stands where it is put: no path, it runs back to its spot
            if 'posX' not in stats: raise BackendError(f'screen {screen} slot {slot}: `still` needs `at`', ln)
            e['aiSections'] = [0, -1, -1, -1, -1, -1, -1, -1]; e['waypoints'] = [[60, 0, 0]]
            e['fleeX'], e['fleeZ'] = stats['posX'], stats['posZ']
        elif 'posX' in stats:                               # it appears at its first waypoint
            dx, dz = stats['posX'] - e['waypoints'][0][0], stats['posZ'] - e['waypoints'][0][2]
            e['waypoints'] = [[w[0] + dx, w[1], w[2] + dz] for w in e['waypoints']]
        # MAPHEAD: SET_DIGIMON old, slot, x  ->  new type; load its model in the same block
        pat = re.compile(rf'^(\s*SET_DIGIMON\s+){old}(,\s*{slot},.*)$', re.M)
        if any(r[0] == slot for r in (pres.get(screen) or {}).get('npcs', [])):
            # a taken-over slot with a presence rule of its own (take_over(..., when=)): the base's placements of the slot go
            # and the rule places it, as a new slot's (its condition, its autotalk), right after SET_SCRIPT
            body = re.sub(rf'^\s*SET_DIGIMON\s+\d+,\s*{slot},[^\n]*\n', '', body, flags=re.M)
            ins = spawn_lines(screen, slot, dig, ln, shared=True)
            body, n = re.subn(r'(^\s*SET_SCRIPT\b.*\n)', lambda q: q.group(1) + ins, body, count=1, flags=re.M)
            if not n: raise BackendError(f'MAPHEAD screen {screen} has no SET_SCRIPT', ln)
            report.append(f'screen {screen} slot {slot}: placed by its presence rule instead of the base\'s setup')
        elif not pat.search(body):
            if re.search(rf'^\s*SET_DIGIMON\s+\d+,\s*{slot},', body, re.M):
                raise BackendError(f'MAPHEAD screen {screen} spawns slot {slot} as another type than {DIGI_DATA[old]["name"]}', ln)
            # a slot of the .MAP that MAPHEAD never spawns (Jijimon's house has one): spawn it unconditionally, like a new slot
            ins = spawn_lines(screen, slot, dig, ln, shared=True)
            body, n = re.subn(r'(^\s*SET_SCRIPT\b.*\n)', lambda q: q.group(1) + ins, body, count=1, flags=re.M)
            if not n: raise BackendError(f'MAPHEAD screen {screen} has no SET_SCRIPT', ln)
        elif not re.search(rf'^\s*LOAD_DIGIMON\s+{dig}\b', body, re.M):
            body = pat.sub(lambda q: f'    LOAD_DIGIMON {dig}\n{q.group(1)}{dig}{q.group(2)}', body, count=1)
        else:
            body = pat.sub(lambda q: f'{q.group(1)}{dig}{q.group(2)}', body, count=1)
        # the old type's model is no longer needed if no SET_DIGIMON of this screen uses it
        if not re.search(rf'^\s*SET_DIGIMON\s+{old},', body, re.M):
            body = re.sub(rf'^\s*LOAD_DIGIMON\s+{old}\b.*\n', '', body, count=1, flags=re.M)
        pending.append((screen, dig, ln))
        mh = mh[:sec.start()] + body + mh[sec.end():]
        report.append(f'screen {screen} slot {slot}: {DIGI_DATA[old]["name"]} -> {DIGI_DATA[dig]["name"]} {stats or ""}')
    mirror_like_screens(maps, inplace_maps, screen_rel, report)
    for screen, sc in pres.items():
        for slot, sp, talk, cnd in sc.get('npcs', []):
            if (screen, slot) not in used_rules:
                report.append(f'note: presence screen {screen} slot {slot}: check-only (the slot is not one this program places)')
    from .recruit_screens import guard_wilds            # before the heap check: a challenger's screen has no wilds while it waits
    mh = guard_wilds(comp, mh, report)
    mh = once_date(mh)
    if os.environ.get('DW_HEAP_LATER'):                # checked once the build's DIGI.DAT is made (tools/derive storyheap)
        heap_later(os.environ['DW_HEAP_LATER'], mh, pending)
    else:
        heap_check(mh, pending, report)
    out_dir = os.path.join(getattr(comp, 'run_dir', RUN_ROOT), 'maps')
    from map_regions import apply as apply_regions
    for rel, m in maps.items():
        apply_regions(m, os.path.basename(rel)[:-4])
        own = inplace_maps.get(rel)                         # a new file name: written back beside its screen file (the build's new-files step adds it)
        dst = own or os.path.join(out_dir, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
        data = m.build(); orig = os.path.getsize(own + '.orig' if own else os.path.join(ROOT, 'extracted', rel))
        if dwmap.MapFile(data).build() != data: raise BackendError(f'{rel}: the rebuilt .MAP does not parse back')
        sn, so = -(-len(data) // 2048), -(-orig // 2048)
        if len(data) != orig:
            report.append(f'{rel}: {orig} -> {len(data)} bytes, {so} -> {sn} sectors'
                          + ('' if sn == so or own else ' (more sectors: the disc needs --exe mods, i.e. --relayout)'))
            if sn != so and not own: comp.grown[rel] = (len(data), sn, so)
        # Concurrent containers may share files while each sees PID 5. Reserve a
        # unique name so one language pass cannot consume another pass's temp map.
        fd, tmp = tempfile.mkstemp(prefix=os.path.basename(dst) + '.', dir=os.path.dirname(dst))
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(data)
            import fsutil
            fsutil.replace(tmp, dst)   # whole, whichever pass writes it last
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        if not own: comp.maps[rel] = dst
    return mh


def end_jumps(mh):
    """A `JUMP_TO L` whose label only ends the section becomes `END_SECTION`: the same thing in 2 bytes instead of 4 (MAPHEAD is
    resident and nearly full; the day/night halves of the screen setups end this way). Returns the text and how many it changed."""
    lines = mh.split('\n'); code = lambda l: l.split(';')[0].strip()
    labels = {}
    for i, l in enumerate(lines):
        m = re.match(r'^([A-Za-z_]\w*):', l)
        if m: labels.setdefault(m.group(1), []).append(i)
    n = 0
    for i, l in enumerate(lines):
        m = re.match(r'^(\s+)JUMP_TO\s+(\w+)\s*(;.*)?$', l)
        if not m or len(labels.get(m.group(2), [])) != 1: continue
        j = labels[m.group(2)][0]; nxt = code(lines[j].split(':', 1)[1])
        while not nxt and j + 1 < len(lines):
            j += 1; c = code(lines[j])
            if not re.match(r'^[A-Za-z_]\w*:$', c): nxt = c
        if nxt == 'END_SECTION': lines[i] = m.group(1) + 'END_SECTION'; n += 1
    return '\n'.join(lines), n


def dead_ends(mh):
    """A screen's setup section without the `END_SECTION` that directly follows another one: with no label between them
    nothing reaches it, and MAPHEAD has no byte to spare. Only sections that start with `SET_SCRIPT`: the jump tables are
    read by position."""
    out = []; setup = first = ended = False
    for line in mh.splitlines(keepends=True):
        code = line.split(';')[0].strip()
        if re.match(r'\.section\s|sec\d+:', code):
            setup = ended = False; first = True
            code = re.sub(r'^sec\d+:\s*', '', code)
            if code.startswith('.section'): out.append(line); continue
        if code:
            if first: setup = code.startswith('SET_SCRIPT '); first = False
            if setup and ended and code == 'END_SECTION': continue
            ended = code == 'END_SECTION'
        out.append(line)
    return ''.join(out)


def merge_presence(mh):
    """Presence blocks next to each other under the same condition share one `IF` (MAPHEAD again). Only when the first
    block places Digimon and nothing else, so the condition cannot change between the two tests."""
    pat = re.compile(r'^([^\S\n]*IF [^\n;]+, else )(dws_presence_\d+_\d+)\n((?:[^\S\n]*(?:LOAD_DIGIMON|SET_DIGIMON) [^\n]*\n)+)'
                     r'\2:\n\1(dws_presence_\d+_\d+)\n', re.M)
    n = 1
    while n: mh, n = pat.subn(lambda m: f'{m.group(1)}{m.group(4)}\n{m.group(3)}', mh)
    return mh


def share_tails(mh):
    """Setup sections whose code after `SET_SCRIPT` is the same but for the screen number in a presence label (the twelve
    variants of File City's upper square: one presence block each, three tails among them) keep it once: the first has the
    block, the others jump into it. Only the sections a presence rule was added to (their labels are `dws_presence_<screen>_`),
    and only when it is long enough to pay for the jump."""
    pat = re.compile(r'^(sec(\d+):[^\n]*\n)([^\S\n]*SET_SCRIPT [^\n]*\n)((?:(?![^\S\n]*END_SECTION)[^\n]*\n)+)', re.M)
    seen = {}; edits = []
    for m in pat.finditer(mh):
        screen, tail = m.group(2), m.group(4)
        if f'dws_presence_{screen}_' not in tail: continue
        norm = re.sub(r'\s*;[^\n]*', '', tail).replace(f'dws_presence_{screen}_', 'dws_presence_N_')
        if len(norm) < 80: continue
        if norm in seen: edits.append((m, seen[norm]))
        else: seen[norm] = screen
    for m, first in reversed(edits):
        mh = mh[:m.start(4)] + f'    JUMP_TO dws_tail_{first}\n' + mh[m.end(4):]
    for first in sorted({f for _, f in edits}):             # (the label goes in last: the offsets above are the text as it was)
        m = re.search(rf'^sec{first}:[^\n]*\n[^\S\n]*SET_SCRIPT [^\n]*\n', mh, re.M)
        mh = mh[:m.end()] + f'dws_tail_{first}:\n' + mh[m.end():]
    return mh


def build_maphead(comp, workdir, report):
    if not comp.new_scripts and not comp.placements and comp.city is None:
        return None
    mh_dir = os.path.join(workdir, 'maphead')
    dis_maphead(mh_dir)
    mh_path = os.path.join(mh_dir, 'maphead.scn.txt')
    mh = open(mh_path, encoding='utf-8').read()
    mh = new_scripts(comp, workdir, mh)
    mh = place_digimon(comp, mh, report)                 # (with the wild guards: tools/dws/recruit_screens.py)
    if comp.city is not None and getattr(comp, 'city_table', True):     # (below story-state only its presence rules: the IFs above)
        from . import city
        blob = city.encode(comp.city); sec, body = city.to_section_text(blob)
        if re.search(rf'^\.section\s+{city.SECTION}\s', mh, re.M): raise BackendError(f'MAPHEAD already has a section {city.SECTION}')
        last = [m for m in re.finditer(r'^\.section\s.*$', mh, re.M)][-1]
        mh = mh[:last.end()] + '\n' + sec + mh[last.end():] + '\n'.join(body) + '\n'
        report.append(f'city table: MAPHEAD section {city.SECTION}, {len(blob)} bytes')
    mh, _ = end_jumps(mh)
    out = os.path.join(os.path.dirname(workdir), 'MAPHEAD.SCN')
    new = [i for i in NEW_SCREENS if has_section(mh, i)]
    def assemble(text):                                    # -> the resident bytes
        open(mh_path, 'w', encoding='utf-8').write(text)
        r = bytecode.asm(mh_path, out, maphead_max=0xFFFF, pack_ascii=PACK_ASCII)
        if r.returncode:
            raise BackendError('MAPHEAD: ' + (r.stderr.strip() or r.stdout.strip()))
        if not new: return os.path.getsize(out)
        rest, _ = SCR.split(text, new)                     # their sections go to SCRN.DAT (tools/screens.py build): not resident
        return len(bytecode.assemble_script(rest, 'maphead.scn.txt', SCR.asm_opts(PACK_ASCII))[0])
    size = assemble(mh)
    if size > MAPHEAD_LIMIT:                               # only then: a MAPHEAD that fits keeps its bytes
        mh = share_tails(merge_presence(dead_ends(mh)))
        size = assemble(mh)
    if new:
        report.append(f'MAPHEAD: sections of the new screens {new} (SCRN.DAT, tools/screens.py build); {size} bytes resident')
    if size > MAPHEAD_LIMIT:
        raise BackendError(f'MAPHEAD.SCN is {size} bytes; the game buffer holds {MAPHEAD_LIMIT}')
    return out


def apply(comp, workdir):
    shutil.rmtree(workdir, ignore_errors=True); shutil.copytree(DIS_CACHE, workdir)
    report = []
    progress.say('MAPHEAD')
    comp.maphead = build_maphead(comp, workdir, report)
    for sid, info in sorted(comp.new_scripts.items()):
        report.append(f'script {sid}: new for screen {info["screen"]} '
                      f'({"empty, sections of" if info["empty"] else "copy of"} script {info["base"]})')
    for script, info in progress.items(sorted(comp.scripts.items()), 'script', name=lambda x: x[0]):
        f = os.path.join(workdir, f'script_{script:03d}.scn.txt')
        if not os.path.exists(f): raise BackendError(f'script {script} does not exist')
        text = open(f, encoding='utf-8').read().splitlines()
        tail = []
        by_sec = {}
        for sec, replace, body, ents, path in info['events']:
            by_sec.setdefault(sec, []).append((replace, os.path.basename(path)))
        for sec, evs in by_sec.items():
            if len(evs) > 1 and any(r for r, _ in evs):
                raise BackendError(f'script {script} section {sec} is replaced by one source and also used by another: '
                                 + ', '.join(f'{p}{" (replace)" if r else ""}' for r, p in evs)
                                 + '; compile them separately or merge them')
        for sec, replace, body, ents, path in info['events']:
            code = comp.gen_event(sec, replace, body, ents, path)
            has = [k for k, l in enumerate(text) if l.startswith('.section') and re.match(rf'\.section\s+{sec}\s+(\S+)', l)]
            if sec > 254 and not (has and replace):
                raise BackendError(f'script {script} section {sec}: ids above 254 can only replace a section the script already has')
            if has and not replace:
                lab = re.match(rf'\.section\s+{sec}\s+(\S+)', text[has[0]]).group(1)
                k = next((k for k, l in enumerate(text) if l.split(';')[0].strip() == f'{lab}:'), None)
                at = text
                if k is None:                               # a section another source of this script added above: its code waits in tail
                    at = tail; k = next(k for k, l in enumerate(tail) if l.split(';')[0].strip() == f'{lab}:')
                at[k + 1:k + 1] = [f'    ; --- dws ({os.path.basename(path)})'] + code + ['    ; --- end dws']
                report.append(f'script {script} section {sec}: inserted at the start ({len(code)} lines)')
            else:
                lab = f'dws_sec{sec}_{comp.label("s")}'
                if has: text[has[0]] = f'.section {sec} {lab}'
                else:
                    last = max(k for k, l in enumerate(text) if l.startswith('.section'))
                    text.insert(last + 1, f'.section {sec} {lab}')
                real = [l for l in code if not l.lstrip().startswith(';')]          # (source-map marks are comments)
                end = code if real and real[-1].strip() in ('END_SECTION', 'END') else code + ['    END_SECTION']
                tail += ['', f'{lab}:', f'    ; --- dws ({os.path.basename(path)})'] + end
                report.append(f'script {script} section {sec}: {"replaced" if has else "new"} ({len(code)} lines)')
        if info.get('subs'): tail += ['', '    ; --- subroutines (JUMP_AND_LINK targets)'] + info['subs']
        for name, code, path in info.get('shared', []):             # `shared NAME { }` blocks of the script
            tail += ['', f'    ; --- dws shared {name} ({os.path.basename(path)})'] + code
        open(f, 'w', encoding='utf-8').write('\n'.join(text + tail) + '\n')
    for script, sec, dig, screen in comp.default_sections:  # new slots: a wild battle unless the program wrote one
        f = os.path.join(workdir, f'script_{script:03d}.scn.txt')
        text = open(f, encoding='utf-8').read().splitlines()
        if any(l.startswith('.section') and re.match(rf'\.section\s+{sec}\s', l) for l in text):
            report.append(f'script {script} section {sec}: already there, used by the new slot of screen {screen}')
            continue
        lab = f'dws_wild{sec}_{comp.label("w")}'
        last = max(k for k, l in enumerate(text) if l.startswith('.section'))
        text.insert(last + 1, f'.section {sec} {lab}')
        text += ['', f'{lab}:', f'    ; --- dws: default wild battle for the new {DIGI_DATA[dig]["name"]}',
                 f'    SET_DIALOG_OWNER {sec}', '    SHOW_TEXTBOX', '        "Grrr!"',
                 '    FADEOUT_HUD 0', '    DELAY 1', '    START_BATTLE 0', '    END_SECTION']
        open(f, 'w', encoding='utf-8').write('\n'.join(text) + '\n')
        report.append(f'script {script} section {sec}: new, default wild battle (talk/touch of screen {screen} '
                      f'slot {sec - 5})')
    return report


configure()
