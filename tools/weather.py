#!/usr/bin/env python3
"""The weather of the game, worked out as the game does (overworld.c modWeatherOf, the Weather patch).

Every four game hours each climate draws its weather from the date alone, so the forecast of any day is known here
without running the game. An outdoor screen (one with a day and night cycle) has the climate of its area; a screen
without one never has weather, except Overdell Cemetery (area 19), outdoors with no day and night: it has its climate,
and the Drill Tunnel (areas 12-15, TUNN09 = screen 32 included) and the Lava Cave (17), whose volcanic climate brings only its heat wave indoors,
day and night (outdoors it is daytime only).

Usage:
  weather.py forecast CLIMATE [--cave] [--year Y] [--day D] [--days N]   the six draws of each day
  weather.py find WEATHER CLIMATE [--cave] [--year Y] [--day D]        the next date and hour with that weather
  weather.py odds                                                each climate's chances
  weather.py check                                               the tables here against the patch's
"""
import argparse, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCHES = os.path.join(ROOT, 'mods', 'patches')      # the tables as the last patch of the series to write them has them

WEATHERS = ('clear', 'rain', 'storm', 'blizzard', 'mist', 'sandstorm', 'heat')
CLIMATES = ('temperate', 'jungle', 'mountain', 'desert', 'savanna', 'cold', 'misty', 'wasteland', 'volcanic')   # from 1, as tools/screens.py
DRAWS = (0x00002411, 0x00422111, 0x00044221, 0x00666555, 0x06662155, 0x00033333, 0x00002111, 0x00000144, 0x06664221)
BLOCK_HOURS = 4
HEAT = WEATHERS.index('heat')
DAYS_PER_YEAR = 30

# the climate of each original area (MapEntry.loadingName, the names of docs/reference/world.md)
AREA_CLIMATE = {
    0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 6: 2, 7: 3, 9: 3, 10: 3, 11: 3, 12: 9, 13: 9, 14: 9, 15: 9, 17: 9, 18: 8, 19: 8, 20: 8, 21: 4, 22: 4, 23: 4, 24: 4, 30: 5,
    31: 2, 32: 1, 33: 3, 34: 6, 36: 1, 38: 7, 39: 4, 40: 6, 41: 2, 42: 1, 43: 1, 50: 1, 56: 8, 58: 2, 68: 1, 69: 1,
}


def daytime(hour):
    """modTimeOfDay(hour) == day (content/tables/daytime.json: dawn 6 h, dusk 16 h, night 20 h)."""
    with open(os.path.join(ROOT, 'content', 'tables', 'daytime.json'), encoding='utf-8') as f:
        hours = json.load(f)['daytime']['hours']
    return hours['dawn'] <= hour < hours['dusk']


def weather(climate, year, day, hour, indoors=False):
    """The weather id (index of WEATHERS) a climate (1-9) has at that date and hour: the draw of its block of four hours,
    and the heat wave only in the daytime outdoors. Indoors (the Drill Tunnel, the Lava Cave: climate 9) only the heat wave
    comes, day and night."""
    if not 1 <= climate <= len(CLIMATES): return 0
    h = ((((year * DAYS_PER_YEAR + day) * 6 + hour // BLOCK_HOURS) * 16 + climate) * 0x9E3779B1) & 0xFFFFFFFF
    h = (((h ^ (h >> 15)) * 0x85EBCA6B)  & 0xFFFFFFFF) >> 27
    w = (DRAWS[climate - 1] >> (h * 4)) & 15 if h < 8 else 0
    if w == HEAT: return 0 if not indoors and not daytime(hour) else w
    return 0 if indoors and climate == 9 else w


def block_weather(climate, year, day, block_hour, indoors=False):
    """(weather, an hour of it) for the block that starts at block_hour: a heat wave drawn for a block that starts before dawn
    shows from dawn, so that hour is the one to set the clock to."""
    for hour in range(block_hour, block_hour + BLOCK_HOURS):
        w = weather(climate, year, day, hour, indoors)
        if w: return w, hour
    return 0, block_hour


def climate_id(name):
    if name in CLIMATES: return CLIMATES.index(name) + 1
    raise SystemExit(f'climate: one of {", ".join(CLIMATES)}')


def area_table():
    """AREA_CLIMATE as the patch packs it: 35 bytes, two areas each, the even one in the low nibble."""
    return [AREA_CLIMATE.get(2 * k, 0) | AREA_CLIMATE.get(2 * k + 1, 0) << 4 for k in range(35)]


def check():
    series = [l.strip() for l in open(os.path.join(PATCHES, 'series'), encoding='utf-8') if l.strip() and not l.startswith('#')]
    texts = [open(os.path.join(PATCHES, n), encoding='utf-8').read() for n in series]
    def table(name):
        # the patch that adds the table, then each later patch's changed rows (a `-` row of it replaced by the `+` rows after)
        first = next((k for k, t in enumerate(texts) if re.search(r'^\+static const \w+ ' + name + r'\[', t, re.M)), None)
        if first is None: raise SystemExit(f'{name}: no patch of the series writes it')
        body = re.search(r'^\+static const \w+ ' + name + r'\[\d+\] = \{\n(.*?)\n\+\};', texts[first], re.S | re.M).group(1)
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
                    while j < len(lines) and lines[j].startswith('+') and not lines[j].startswith('+++'):
                        j += 1
                    rows[rows.index(line[1:]) + 1:rows.index(line[1:]) + 1] = [l[1:] for l in lines[k + 1:j]]
        return [int(x, 16) for x in re.findall(r'0x[0-9A-Fa-f]+', re.sub(r'/\*.*?\*/', '', '\n'.join(rows)))]
    bad = []
    if table('MOD_CLIMATE_DRAWS') != list(DRAWS): bad.append('MOD_CLIMATE_DRAWS')
    if table('MOD_AREA_CLIMATE') != area_table(): bad.append('MOD_AREA_CLIMATE')
    for d in DRAWS:
        if any((d >> (4 * k)) & 15 >= len(WEATHERS) for k in range(8)): bad.append(f'draw {d:#x}')
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    f = sub.add_parser('forecast'); f.add_argument('climate'); f.add_argument('--days', type=int, default=5)
    f.add_argument('--cave', action='store_true', help='an indoor screen of the volcanic climate (Drill Tunnel, Lava Cave)')
    g = sub.add_parser('find'); g.add_argument('weather', choices=WEATHERS[1:]); g.add_argument('climate'); g.add_argument('--cave', action='store_true')
    for p in (f, g):
        p.add_argument('--year', type=int, default=0); p.add_argument('--day', type=int, default=0)
    sub.add_parser('odds'); sub.add_parser('check')
    a = ap.parse_args()
    if a.cmd == 'check':
        bad = check()
        print('weather tables: ' + ('ok' if not bad else 'DIFFER from the patch: ' + ', '.join(bad)))
        return 1 if bad else 0
    if a.cmd == 'odds':
        for k, name in enumerate(CLIMATES, 1):
            n = [sum(1 for j in range(8) if (DRAWS[k - 1] >> (4 * j)) & 15 == w) for w in range(len(WEATHERS))]
            print(f'{name:10} ' + ', '.join(f'{WEATHERS[w]} {n[w]}/32' for w in range(1, len(WEATHERS)) if n[w]))
        return 0
    c = climate_id(a.climate)
    if a.cmd == 'forecast':
        for d in range(a.day, a.day + a.days):
            y, dd = a.year + d // DAYS_PER_YEAR, d % DAYS_PER_YEAR
            print(f'year {y} day {dd:2}: ' + '  '.join(f'{h:02}h {WEATHERS[block_weather(c, y, dd, h, a.cave)[0]]:9}' for h in range(0, 24, BLOCK_HOURS)))
        return 0
    want = WEATHERS.index(a.weather)
    for d in range(a.day, a.day + 3000):
        y, dd = a.year + d // DAYS_PER_YEAR, d % DAYS_PER_YEAR
        for h in range(0, 24, BLOCK_HOURS):
            w, hour = block_weather(c, y, dd, h, a.cave)
            if w == want:
                print(f'year {y} day {dd} hour {hour}'); return 0
    print('never: that climate does not draw it'); return 1


if __name__ == '__main__':
    sys.exit(main())
