"""Mushroomon and Pumpkinmon give one gift a game day each, and so does each weather visitor (one stat item a day each): the
roll tables, the day number, the weather flags and the full bag."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot'
W = MOD / 'arcs/weather'
FILES = {'mushroomon': MOD / 'city/centar-clinic.py', 'pumpkinmon': MOD / 'district/scrap-office.py',
         'crabmon': W / 'jungle-rain.py', 'thundermon': W / 'panorama-storm.py', 'ankylomon': W / 'canyon-sandstorm.py',
         'sorcermon': W / 'freezeland-blizzard.py', 'solarmon': W / 'savanna-heat.py', 'kyukimon': W / 'cemetery-mist.py'}
WEATHER = ('crabmon', 'thundermon', 'ankylomon', 'sorcermon', 'solarmon', 'kyukimon')
# the visitor's own flag: Sorcermon and Kyukimon share the last (no flag is left)
FLAGS = {'crabmon': 'weather_crabmon_given', 'thundermon': 'weather_thundermon_given', 'ankylomon': 'weather_ankylomon_given',
         'solarmon': 'weather_solarmon_given', 'sorcermon': 'weather_cold_given', 'kyukimon': 'weather_cold_given'}
ALL_FLAGS = ('weather_crabmon_given', 'weather_thundermon_given', 'weather_ankylomon_given', 'weather_solarmon_given',
             'weather_cold_given')
# roll -> (item, count): the agreed tables, as cumulative thresholds out of 100
TABLES = {
    'mushroomon': [(40, ('Digimushrm', 3)), (70, ('Digimushrm', 5)), (85, ('Happymushrm', 2)), (95, ('IceMushrm', 2)),
                   (100, ('Deluxmushrm', 1))],
    'pumpkinmon': [(16, ('MuscleYam', 1)), (32, ('CalmBerry', 1)), (48, ('PowerFruit', 1)), (64, ('PowerIce', 1)),
                   (80, ('SpeedLeaf', 1)), (96, ('SageFruit', 1)), (100, ('Deluxmushrm', 1))],
    'crabmon': [(25, ('PowerFruit', 1))], 'thundermon': [(25, ('SpeedLeaf', 1))], 'ankylomon': [(25, ('MuscleYam', 1))],
    'sorcermon': [(25, ('PowerIce', 1))], 'solarmon': [(25, ('SageFruit', 1))], 'kyukimon': [(25, ('CalmBerry', 1))],
}
MARKS = {'mushroomon': 1, 'pumpkinmon': 2, **{w: 4 for w in WEATHER}}      # 4: the weather flags are today's


class Var:
    def __init__(self, v=0): self.v = v
    def set(self, x): self.v = x.v if isinstance(x, Var) else x
    def add(self, x): self.v += x
    def sub(self, x): self.v -= x
    def _n(self, o): return o.v if isinstance(o, Var) else o
    def __eq__(self, o): return self.v == self._n(o)
    def __ge__(self, o): return self.v >= self._n(o)
    def __lt__(self, o): return self.v < self._n(o)
    __hash__ = None


class Flag:
    def __init__(self, on=False): self.on = on
    def set(self): self.on = True
    def clear(self): self.on = False
    def __bool__(self): return self.on


def new_flags(**on):
    return {n: Flag(on.get(n, False)) for n in ALL_FLAGS}


def visit(who, roll, day, saved, fits=True, flags=None):
    """Talk once; returns (given items, said lines, daily_gifts afterwards: (day + 1) * 8 + the marks). `flags` (the five
    weather flags) is changed in place."""
    flags = new_flags() if flags is None else flags
    tree = ast.parse(FILES[who].read_text())
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    for f in funcs: f.decorator_list = []
    talk = [f for f in funcs if f.name in ('talk', 'visitor_fight')][-1]
    scratch, given, spoken = {}, [], []
    saved_var = Var(saved)
    item = NS(**{n: n for names in TABLES.values() for _, (n, _) in names})
    env = dict(pstat=lambda n: scratch.setdefault(n, Var()), clock=NS(day=day), random=NS(roll=lambda _: roll, chance=lambda p: roll < p),
               give=lambda what, n=1: given.append((what, n)), fight=lambda *a, **k: 'won', rain_crabmon=None, say=spoken.append, narrator=NS(say=spoken.append),
               engine=NS(item_did_not_fit=not fits), Item=item, daily_gifts=saved_var, **flags)
    # Scrap Office has Datamon's `talk` first: the gift is the last one
    helpers = [f for f in funcs if f.name in ('gift_was_today', 'mark_given')]
    consts = [n for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)]
    body = ast.Module(body=consts + helpers + [talk], type_ignores=[])
    exec(compile(body, str(FILES[who]), 'exec'), env)
    env[talk.name]()
    return given, spoken, saved_var.v


class DailyGifts(unittest.TestCase):
    def test_tables(self):
        for who, table in TABLES.items():
            low = 0
            for top, gift in table:
                for roll in (low, top - 1):
                    self.assertEqual(visit(who, roll, 7, 0)[0], [gift], (who, roll))
                low = top

    def test_probabilities(self):
        for who, table in TABLES.items():
            counts = {}
            for roll in range(100):
                gift = visit(who, roll, 7, 0)[0]
                if gift:
                    counts[gift[0]] = counts.get(gift[0], 0) + 1
            expected = {}
            low = 0
            for top, gift in table:
                expected[gift] = expected.get(gift, 0) + top - low
                low = top
            self.assertEqual(counts, expected, who)

    def test_weather_miss_leaves_the_day_open(self):
        for who in WEATHER:
            for roll in (25, 50, 99):
                flags = new_flags()
                given, _, saved = visit(who, roll, 7, 0, flags=flags)
                self.assertEqual((given, saved), ([], 0), (who, roll))        # no item, nothing marked
                self.assertFalse(any(flags.values()), (who, roll))
            flags = new_flags()
            _, _, saved = visit(who, 0, 7, 0, flags=flags)                    # a later roll the same day can still win
            self.assertEqual(saved, 8 * 8 + 4)
            self.assertEqual(visit(who, 0, 7, saved, flags=flags)[0], [], who)  # given: no more that day

    def test_once_per_day_and_saved_day(self):
        for who, me in MARKS.items():
            first = TABLES[who][0][1]
            own = {FLAGS[who]: True} if who in WEATHER else {}           # the visitor's flag after it gave
            flags = new_flags()
            given, _, saved = visit(who, 0, 7, 0, flags=flags)
            self.assertEqual(saved, 8 * 8 + me)                          # (day + 1) * 8 + its mark
            self.assertEqual(visit(who, 0, 7, saved, flags=flags)[0], [])           # same day: nothing
            given, _, after = visit(who, 0, 8, saved, flags=flags)       # next day
            self.assertEqual((given, after), ([first], 9 * 8 + me))
            self.assertEqual(visit(who, 0, 20, saved, flags=flags)[0], [first])     # missed days do not stack
            self.assertEqual(visit(who, 0, 29, 30 * 8 + me, flags=new_flags(**own))[0], [])    # day 29 given, 29 again
            self.assertEqual(len(visit(who, 0, 0, 30 * 8 + me, flags=new_flags(**own))[0]), 1)  # the month turned
            self.assertEqual(visit(who, 0, 0, 8 + me, flags=new_flags(**own))[0], [])          # day 0 given, day 0 again
            self.assertEqual(visit(who, 0, 0, 8 + 7, flags=new_flags(**own))[0], [])           # all three marks, it gave

    def test_each_visitor_has_its_own_day(self):
        """Five of the six give on the same day whatever the others did; Sorcermon and Kyukimon share a flag."""
        flags, saved = new_flags(), 0
        for who in ('mushroomon', 'pumpkinmon', 'crabmon', 'thundermon', 'ankylomon', 'solarmon', 'sorcermon'):
            given, _, saved = visit(who, 0, 12, saved, flags=flags)
            self.assertEqual(given, [TABLES[who][0][1]], who)
        self.assertEqual(saved, 13 * 8 + 7)
        for who in TABLES:
            self.assertEqual(visit(who, 0, 12, saved, flags=flags)[0], [], who)   # all gave, Kyukimon with Sorcermon's flag
        # a new day: everybody can give again, and the first gift clears the old flags
        given, _, saved2 = visit('kyukimon', 0, 13, saved, flags=flags)
        self.assertEqual((given, saved2), ([('CalmBerry', 1)], 14 * 8 + 4))
        self.assertEqual([n for n, f in flags.items() if f], ['weather_cold_given'])
        for who in ('crabmon', 'thundermon', 'ankylomon', 'solarmon'):
            given, _, saved2 = visit(who, 0, 13, saved2, flags=flags)
            self.assertEqual(len(given), 1, who)
        self.assertEqual(saved2, 14 * 8 + 4)                          # the mark is added once
        self.assertEqual(visit('sorcermon', 0, 13, saved2, flags=flags)[0], [])    # shares Kyukimon's flag

    def test_old_saves_and_stale_flags(self):
        """Flags an old save left set (the retired news flags) count only on a day whose weather mark is set."""
        stale = new_flags(**{n: True for n in ALL_FLAGS})
        for who in WEATHER:
            self.assertEqual(len(visit(who, 0, 5, 0, flags=dict(stale))[0]), 1, who)       # never given: stale flags ignored
            self.assertEqual(len(visit(who, 0, 5, 6 * 8 + 1, flags=dict(stale))[0]), 1, who)  # Mushroomon only: no weather mark
        flags = dict(stale)
        visit('crabmon', 0, 5, 0, flags=flags)
        self.assertEqual([n for n, f in flags.items() if f], ['weather_crabmon_given'])
        for who in ('thundermon', 'ankylomon', 'solarmon'):                                # cleared on the day's first gift
            self.assertEqual(len(visit(who, 0, 5, 6 * 8 + 4, flags=flags)[0]), 1, who)
        # old saves: the mark of the single shared limit (4) with all flags clear lets the day's other visitors give once
        self.assertEqual(len(visit('crabmon', 0, 5, 6 * 8 + 4, flags=new_flags())[0]), 1)

    def test_marks_never_overflow_the_day(self):
        for old in range(1, 249):
            for day in range(0, 30, 3):
                for who in TABLES:
                    flags = new_flags()
                    _, _, after = visit(who, 0, day, old, flags=flags)
                    self.assertEqual(visit(who, 0, day, after, flags=flags)[0], [], (who, old, day))

    def test_full_bag_keeps_the_day(self):
        for who in TABLES:
            flags = new_flags()
            given, spoken, saved = visit(who, 0, 7, 0, fits=False, flags=flags)
            self.assertEqual((saved, spoken[-1], any(flags.values())), (0, 'Your bag is full. Make some room first.', False))


if __name__ == '__main__':
    unittest.main()
