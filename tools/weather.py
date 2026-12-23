#!/usr/bin/env python3
"""The weather of the game, worked out as the game does (overworld.c modWeatherOf, the Weather patch).

Every four game hours each weather group draws its weather from the date alone, so the forecast of any day is known here
without running the game. The screens of a group (see GROUPS) have the same weather at the same time; the group's own table
of chances picks the weather. An outdoor screen (one with a day and night cycle) belongs to the group of its area; a screen
without one never has weather, except Overdell Cemetery (area 19), outdoors with no day and night, and the Drill Tunnel
(areas 12-15, TUNN09 = screen 32 included) and the Lava Cave (17), the group Tunnels: its heat wave comes indoors, day and night.
A table entry marked day or night counts only in that half of the day (the draw of the other half is clear).

Usage:
  weather.py forecast GROUP [--cave] [--hunt] [--year Y] [--day D] [--days N]   the six draws of each day (GROUP: a name of `groups`)
  weather.py find WEATHER GROUP [--cave] [--hunt] [--year Y] [--day D]          the next date and hour with that weather
  weather.py odds                                                each group's chances
  weather.py groups                                              the groups, their climate and their areas
  weather.py check                                               the tables here against the patch's
"""
import argparse, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCHES = os.path.join(ROOT, 'mods', 'patches')      # the tables as the last patch of the series to write them has them

WEATHERS = ('clear', 'rain', 'storm', 'blizzard', 'mist', 'sandstorm', 'heat')
CLIMATES = ('temperate', 'jungle', 'mountain', 'desert', 'savanna', 'cold', 'misty', 'wasteland', 'volcanic', 'shore', 'beetle', 'swamp')   # a screen file's "climate" (flags bits 4-7, from 1): a label, the game draws from the group's table
BLOCK_HOURS = 4
HEAT = WEATHERS.index('heat')
BLIZZARD = WEATHERS.index('blizzard')
DAYS_PER_YEAR = 30
SLOTS = 16               # chances of 32 a group's table can hold: a nibble each, the first slot in the lowest nibble; the rest are clear
ONLY = 8                 # a nibble's bit 3: the weather comes in one half of the day only (the blizzard at night, the rest by day)

# the weather groups (name, climate label, chances): the number is the group id, 1-14, the draw's key (MOD_AREA_GROUP and the
# screen flags' bits 8-11 in overworld.c). The screens of a group share one weather at one time. The chances are of 32 per
# draw: (weather, n) n slots, (weather, n, 'day') or (weather, n, 'night') n slots that only count in that half of the day (a
# slot drawn in the other half is clear, so n/32 is the chance of the weather in its half). Heat wave outdoors: by day only,
# where the table says so; the Tunnels' heat wave is day and night. Day is the game's own (daytime.json: 6 h to 16 h).
GROUPS = (
    ('native-forest', 'temperate', (('rain', 1), ('storm', 1), ('mist', 1), ('blizzard', 1), ('sandstorm', 1), ('heat', 1, 'day'))),
    ('drowned-shore', 'shore', (('rain', 2), ('storm', 4), ('mist', 2), ('blizzard', 1))),
    ('tropical-jungle', 'jungle', (('rain', 3), ('storm', 2), ('mist', 1))),
    ('beetle-land', 'beetle', (('rain', 2), ('storm', 1), ('mist', 2), ('heat', 1, 'day'))),
    ('geko-swamp', 'swamp', (('rain', 2), ('storm', 1), ('mist', 2), ('heat', 1, 'day'))),
    ('misty-forest', 'misty', (('rain', 1), ('storm', 1), ('mist', 4))),
    ('ancient-speedy', 'desert', (('mist', 2), ('blizzard', 2, 'night'), ('sandstorm', 2, 'day'))),
    ('mt-panorama', 'mountain', (('rain', 2), ('storm', 3), ('mist', 1))),
    ('great-canyon', 'desert', (('storm', 1), ('sandstorm', 3), ('heat', 2, 'day'))),
    ('gear-savannah', 'savanna', (('rain', 1), ('mist', 1), ('sandstorm', 1), ('heat', 3, 'day'))),
    ('freezeland', 'cold', (('rain', 2), ('storm', 1), ('blizzard', 3))),
    ('overdell-cemetery', 'wasteland', (('rain', 1), ('storm', 1), ('mist', 3), ('blizzard', 1))),
    ('overdell', 'wasteland', (('mist', 3), ('sandstorm', 1), ('heat', 2, 'day'))),
    ('tunnels', 'volcanic', (('heat', 3),)),
)
TUNNELS = 14
# Until Armadillomon is recruited the Ancient Speedy Region draws from this table instead (row 15 of MOD_GROUP_DRAWS; the draw's
# key is still the group's, so the blizzard and the mist fall in the same blocks as ever): the sandstorm he waits in has 10 of 32
# chances by day (Panon, 2026-12-23), about 31 %. Species 185; once recruited the group's own table above applies again.
HUNT_GROUP = 'ancient-speedy'
HUNT_TABLE = (('mist', 2), ('blizzard', 2, 'night'), ('sandstorm', 10, 'day'))
HUNT_ROW = 15
GROUP_NAMES = tuple(g[0] for g in GROUPS)

# the group of each original area (MapEntry.loadingName, the names of docs/reference/world.md)
AREA_GROUP = {}
for _group, _areas in (
    ('native-forest', (0, 1, 2, 3, 4, 36, 43, 68)),      # Native Forest, Coela Point, Dragon Eye Lake, Drill Tunnel Entrance, Digimon Bridge, Green Gym, File City, Kunemon's Bed
    ('tropical-jungle', (5, 6, 31, 32, 69)),             # Tropical Jungle, Mangrove Region, Ancient Dino Region, Ancient Glacial Region, Amida Forest
    ('beetle-land', (58,)),
    ('geko-swamp', (41, 42)),                            # Geko Swamp, Volume Villa
    ('misty-forest', (38, 50)),                          # Misty Trees, Toy Town
    ('ancient-speedy', (33,)),
    ('mt-panorama', (7, 9, 10, 11)),                     # Path Thru Mt. Panorama, the Plains, Foot, Spore Area
    ('great-canyon', (21, 22, 23, 24, 39)),              # Top Area, Bridge, Fortress Entrance, Bot. Area, Great Canyon
    ('gear-savannah', (30, 56)),                         # Gear Savanna, Trash Mountain
    ('freezeland', (34, 40)),
    ('overdell-cemetery', (19,)),
    ('overdell', (18, 20)),                              # Overdell, Great Canyon Entrance
    ('tunnels', (12, 13, 14, 15, 17)),              # the Drill Tunnel (3 floors, Residential Area), the Lava Cave
):
    for _a in _areas: AREA_GROUP[_a] = GROUP_NAMES.index(_group) + 1
def daytime(hour):
    """modTimeOfDay(hour) == day (content/tables/daytime.json: dawn 6 h, dusk 16 h, night 20 h)."""
    with open(os.path.join(ROOT, 'content', 'tables', 'daytime.json'), encoding='utf-8') as f:
        hours = json.load(f)['daytime']['hours']
    return hours['dawn'] <= hour < hours['dusk']


def group_slots(group, hunt=False):
    """The nibbles of a group's table, slot 0 first: the weather id, plus ONLY for a one-half-of-the-day entry. hunt: the table
    the Ancient Speedy Region has while Armadillomon is not recruited (any other group: its own)."""
    out = []
    for e in (HUNT_TABLE if hunt and GROUP_NAMES[group - 1] == HUNT_GROUP else GROUPS[group - 1][2]):
        out += [WEATHERS.index(e[0]) | (ONLY if len(e) > 2 else 0)] * e[1]
    assert len(out) <= SLOTS
    return out


def group_word(group, hunt=False):
    """The table of a group as one number (16 nibbles)."""
    return sum(n << (4 * k) for k, n in enumerate(group_slots(group, hunt)))


def only_ok(w, hour):
    """An ONLY entry's weather id w at that hour: the blizzard at night (any hour that is not day), the rest by day."""
    return daytime(hour) != (w == BLIZZARD)


def weather(group, year, day, hour, indoors=False, hunt=False):
    """The weather id (index of WEATHERS) a weather group (1-14) has at that date and hour: the draw of its block of four
    hours, keyed by the group, from the group's own table; an entry that is only for one half of the day is clear in the
    other. hunt: Armadillomon not recruited (only the Ancient Speedy group differs). Indoors (the Drill Tunnel, the Lava Cave) only the Tunnels group has weather (its heat wave, day and night)."""
    if not 1 <= group <= len(GROUPS) or (indoors and group != TUNNELS): return 0
    h = ((((year * DAYS_PER_YEAR + day) * 6 + hour // BLOCK_HOURS) * 16 + group) * 0x9E3779B1) & 0xFFFFFFFF
    h = (((h ^ (h >> 15)) * 0x85EBCA6B)  & 0xFFFFFFFF) >> 27
    if h >= SLOTS: return 0
    w = (group_word(group, hunt) >> (h * 4)) & 15
    if w & ONLY:
        w &= 7
        if not only_ok(w, hour): return 0
    return w


def block_weather(group, year, day, block_hour, indoors=False, hunt=False):
    """(weather, an hour of it) for the block that starts at block_hour: a heat wave drawn for a block that starts before dawn
    shows from dawn, so that hour is the one to set the clock to."""
    for hour in range(block_hour, block_hour + BLOCK_HOURS):
        w = weather(group, year, day, hour, indoors, hunt)
        if w: return w, hour
    return 0, block_hour


def group_id(name):
    if name in GROUP_NAMES: return GROUP_NAMES.index(name) + 1
    raise SystemExit(f'group: one of {", ".join(GROUP_NAMES)}')


def area_table():
    """AREA_GROUP as the patch packs it: 35 bytes, two areas each, the even one in the low nibble."""
    return [AREA_GROUP.get(2 * k, 0) | AREA_GROUP.get(2 * k + 1, 0) << 4 for k in range(35)]


def group_draws_table():
    """The tables as the patch packs them: per group id 0-15 two words, the first eight slots and the next eight."""
    out = []
    for g in range(16):
        w = group_word(g) if 1 <= g <= len(GROUPS) else group_word(group_id(HUNT_GROUP), True) if g == HUNT_ROW else 0
        out += [w & 0xFFFFFFFF, w >> 32]
    return out


def check():
    series = [l.strip() for l in open(os.path.join(PATCHES, 'series'), encoding='utf-8') if l.strip() and not l.startswith('#')]
    texts = [open(os.path.join(PATCHES, n), encoding='utf-8').read() for n in series]
    def table(name):
        # the patch that adds the table, then each later patch's changed rows (a `-` row of it replaced by the `+` rows after)
        first = next((k for k, t in enumerate(texts) if re.search(r'^\+static const \w+ ' + name + r'\[', t, re.M)), None)
        if first is None: raise SystemExit(f'{name}: no patch of the series writes it')
        body = re.search(r'^\+static const \w+ ' + name + r'(?:\[\d+\])+ = \{\n(.*?)\n[+ ]\};', texts[first], re.S | re.M).group(1)
        rows = [l[1:] for l in body.split('\n')]
        for text in texts[first + 1:]:
            for old, new in re.findall(r'((?:^-(?!--).*\n)+)((?:^\+(?!\+\+).*\n)+)', text, re.M):     # a block of rows and its new rows
                old = [l[1:] for l in old.splitlines()]; new = [l[1:] for l in new.splitlines()]
                for o, n in zip(old, new):
                    if o in rows: rows[rows.index(o)] = n
            lines = text.split('\n')              # rows added after a row the table has (` row` then `+row`): a new entry at the end
            for k, line in enumerate(lines[:-1]):
                if line[1:] in rows and line[:1] == ' ' and lines[k + 1].startswith('+') and '0x' in lines[k + 1]:
                    j = k + 1
                    while j < len(lines) and lines[j].startswith('+') and not lines[j].startswith('+++') and '0x' in lines[j] and not lines[j].startswith('+static'):
                        j += 1
                    rows[rows.index(line[1:]) + 1:rows.index(line[1:]) + 1] = [l[1:] for l in lines[k + 1:j]]
        return [int(x, 16) for x in re.findall(r'0x[0-9A-Fa-f]+', re.sub(r'/\*.*?\*/', '', '\n'.join(rows)))]
    bad = []
    if table('MOD_GROUP_DRAWS') != group_draws_table(): bad.append('MOD_GROUP_DRAWS')
    if table('MOD_AREA_GROUP') != area_table(): bad.append('MOD_AREA_GROUP')
    for g in range(1, len(GROUPS) + 1):
        if any((n & 7) >= len(WEATHERS) for n in group_slots(g)): bad.append(f'group {g}')
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    f = sub.add_parser('forecast'); f.add_argument('group'); f.add_argument('--days', type=int, default=5)
    f.add_argument('--cave', action='store_true', help='an indoor screen of the volcanic group (Drill Tunnel, Lava Cave)')
    g = sub.add_parser('find'); g.add_argument('weather', choices=WEATHERS[1:]); g.add_argument('group'); g.add_argument('--cave', action='store_true')
    for p in (f, g):
        p.add_argument('--hunt', action='store_true', help='Armadillomon not recruited (the Ancient Speedy Region\'s sandstorm table)')
        p.add_argument('--year', type=int, default=0); p.add_argument('--day', type=int, default=0)
    sub.add_parser('odds'); sub.add_parser('check'); sub.add_parser('groups')
    a = ap.parse_args()
    if a.cmd == 'check':
        bad = check()
        print('weather tables: ' + ('ok' if not bad else 'DIFFER from the patch: ' + ', '.join(bad)))
        return 1 if bad else 0
    if a.cmd == 'odds':
        for k, (name, _, odds) in enumerate(GROUPS, 1):
            print(f'{name:18} ' + ', '.join(f'{e[0]} {e[1]}/32' + (f' ({e[2]} only)' if len(e) > 2 else '') for e in odds))
        print(f'{HUNT_GROUP:18} until Armadillomon is recruited: ' + ', '.join(f'{e[0]} {e[1]}/32' + (f' ({e[2]} only)' if len(e) > 2 else '') for e in HUNT_TABLE))
        return 0
    if a.cmd == 'groups':
        for k, (name, climate, _) in enumerate(GROUPS, 1):
            print(f'{k:2} {name:18} {climate:10} areas ' + ' '.join(str(x) for x in sorted(x for x, g in AREA_GROUP.items() if g == k)))
        return 0
    c = group_id(a.group)
    if a.cmd == 'forecast':
        for d in range(a.day, a.day + a.days):
            y, dd = a.year + d // DAYS_PER_YEAR, d % DAYS_PER_YEAR
            print(f'year {y} day {dd:2}: ' + '  '.join(f'{h:02}h {WEATHERS[block_weather(c, y, dd, h, a.cave, a.hunt)[0]]:9}' for h in range(0, 24, BLOCK_HOURS)))
        return 0
    want = WEATHERS.index(a.weather)
    for d in range(a.day, a.day + 3000):
        y, dd = a.year + d // DAYS_PER_YEAR, d % DAYS_PER_YEAR
        for h in range(0, 24, BLOCK_HOURS):
            w, hour = block_weather(c, y, dd, h, a.cave, a.hunt)
            if w == want:
                print(f'year {y} day {dd} hour {hour}'); return 0
    print('never: that group does not draw it'); return 1


if __name__ == '__main__':
    sys.exit(main())
