"""Mushroomon and Pumpkinmon give one gift a game day each, and the weather visitors one stat item a day between them:
the roll tables, each giver's own day record (Mushroomon five story bits, Pumpkinmon five other bits, the weather visitors
the counter daily_gifts; nothing shared) and the full bag."""
import ast
import itertools
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot'
FILES = {'mushroomon': MOD / 'city/centar-clinic.py', 'pumpkinmon': MOD / 'district/scrap-office.py',
         'weather': MOD / 'arcs/weather/jungle-rain.py', 'kyukimon': MOD / 'arcs/weather/cemetery-mist.py',
         'solarmon73': MOD / 'arcs/weather/savanna-heat.py', 'solarmon164': MOD / 'arcs/weather/trash-heat.py',
         'sorcermon135': MOD / 'arcs/weather/freezeland-blizzard-135.py',
         'crabmon15': MOD / 'arcs/weather/mangrove-rain.py',
         'thundermon18': MOD / 'arcs/weather/panorama-18-storm.py',
         'ankylomon39': MOD / 'arcs/weather/canyon-bridge-sandstorm.py',
         'kyukimon115': MOD / 'arcs/weather/misty-trees-mist.py'}
# roll -> (item, count): the agreed tables, as cumulative thresholds out of 100
TABLES = {
    'mushroomon': [(40, ('Digimushrm', 3)), (70, ('Digimushrm', 5)), (85, ('Happymushrm', 2)), (95, ('IceMushrm', 2)),
                   (100, ('Deluxmushrm', 1))],
    'pumpkinmon': [(16, ('MuscleYam', 1)), (32, ('CalmBerry', 1)), (48, ('PowerFruit', 1)), (64, ('PowerIce', 1)),
                   (80, ('SpeedLeaf', 1)), (96, ('SageFruit', 1)), (100, ('Deluxmushrm', 1))],
    'weather': [(25, ('PowerFruit', 1))],       # Crabmon's; the other visitors differ only in the item; rolls 25-99 give nothing
    'kyukimon': [(25, ('CalmBerry', 1))],
    'solarmon73': [(25, ('SageFruit', 1))],
    'solarmon164': [(25, ('SageFruit', 1))],
    'sorcermon135': [(25, ('PowerIce', 1))],
    'crabmon15': [(25, ('PowerFruit', 1))],
    'kyukimon115': [(25, ('CalmBerry', 1))],
    'thundermon18': [(25, ('SpeedLeaf', 1))],
    'ankylomon39': [(25, ('MuscleYam', 1))],
}
BITS = {'mushroomon': 0x903B, 'pumpkinmon': 0x9036}      # the first of the five bits of the giver's day record (state.py)
# a record is (day + 1) of the last gift, 0 never: for the two NPCs in their five bits, for the weather in daily_gifts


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


class Trig:
    def __init__(self, bits, n): self.bits, self.n = bits, n
    def __bool__(self): return bool(self.bits.get(self.n))
    def set(self): self.bits[self.n] = 1
    def clear(self): self.bits[self.n] = 0


def visit(who, roll, day, saved, fits=True, other=None, chance=0, answer='b', full_first=0, answers=None):
    """Talk once; returns (given items, said lines, the giver's record afterwards: (day + 1) of its last gift, 0 never).
    `saved` is the record before; `other` is the other record: it must stay as it was. Pumpkinmon rolls twice: `chance`
    (under 50: a treat) and then `roll`; `answer` is his menu ('a' Trick, 'b' Treat, 'c' the cancel button); with a full bag he
    asks again: `answers` are the answers in turn (then the cancel button) and `full_first` the gives that find no room."""
    tree = ast.parse(FILES[who].read_text())
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    for f in funcs: f.decorator_list = []
    talk = [f for f in funcs if f.name in ('talk', 'visitor_fight')][-1]
    scratch, given, spoken = {}, [], []
    saved_var = Var(saved if who not in BITS else 0)
    bits = {}
    names = {}
    for who2, first in BITS.items():
        for i in range(5):
            names['%s_GIFT_DAY_%d' % (who2.upper(), i)] = first + i
    if who in BITS:
        for i in range(5):
            bits[BITS[who] + i] = (saved + 0) >> i & 1
    rolls = itertools.cycle([chance, roll]) if who == 'pumpkinmon' else itertools.repeat(roll)
    asked = list(answers or [answer])
    state = dict(full=not fits, left=full_first)
    eng = NS(item_did_not_fit=False)

    def give(what, n=1):
        eng.item_did_not_fit = state['full'] or state['left'] > 0
        if state['left'] > 0: state['left'] -= 1
        if not eng.item_did_not_fit: given.append((what, n))

    def choose(**kw): return asked.pop(0) if asked else 'c'
    item = NS(**{n: n for names_ in TABLES.values() for _, (n, _) in names_})
    env = dict(pstat=lambda n: scratch.setdefault(n, Var()), clock=NS(day=day), random=NS(roll=lambda _: next(rolls), chance=lambda p: roll < p),
               give=give, fight=lambda *a, **k: 'won', rain_crabmon=None, say=spoken.append, narrator=NS(say=spoken.append),
               engine=eng, Item=item, choose=choose, daily_gifts=saved_var, trigger=lambda n: Trig(bits, n), **names)
    # Scrap Office has Wizardmon's `talk` first: the gift is the last one
    helpers = [f for f in funcs if f.name in ('gift_was_today', 'mark_given', 'give_treat')]
    consts = [n for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)]
    body = ast.Module(body=consts + helpers + [talk], type_ignores=[])
    exec(compile(body, str(FILES[who]), 'exec'), env)
    env[talk.name]()
    if who in BITS:
        after = sum(bits.get(BITS[who] + i, 0) << i for i in range(5))
        assert not any(k in bits for k in range(0x9020, 0x9040) if not BITS[who] <= k < BITS[who] + 5), 'touched another giver\'s bits'
        return given, spoken, after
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
                if not visit(who, roll, 7, 0)[0]:
                    continue
                gift = visit(who, roll, 7, 0)[0][0]
                counts[gift] = counts.get(gift, 0) + 1
            expected = {}
            low = 0
            for top, gift in table:
                expected[gift] = expected.get(gift, 0) + top - low
                low = top
            self.assertEqual(counts, expected, who)

    def test_weather_miss_leaves_the_day_open(self):
        for roll in (25, 50, 99):
            given, _, saved = visit('weather', roll, 7, 0)
            self.assertEqual((given, saved), ([], 0), roll)             # no item, day not marked
        _, _, saved = visit('weather', 0, 7, 0)                         # a later roll the same day can still win
        self.assertEqual(saved, 8)
        self.assertEqual(visit('weather', 0, 7, saved)[0], [])          # given: no more that day

    def test_once_per_day_and_saved_day(self):
        for who in TABLES:
            first = TABLES[who][0][1]
            given, _, saved = visit(who, 0, 7, 0)
            self.assertEqual((given, saved), ([first], 8))              # the record is day + 1
            self.assertEqual(visit(who, 0, 7, saved)[0], [])            # same day: nothing
            self.assertEqual(visit(who, 0, 8, saved)[0], [first])       # next day
            self.assertEqual(visit(who, 0, 8, saved)[2], 9)
            self.assertEqual(visit(who, 0, 20, saved)[0], [first])      # missed days do not stack
            self.assertEqual(visit(who, 0, 29, 30)[0], [])              # day 29 given, 29 again
            self.assertEqual(len(visit(who, 0, 0, 30)[0]), 1)           # the month turned
            self.assertEqual(visit(who, 0, 0, 1)[0], [])                # day 0 given, day 0 again
            self.assertEqual(visit(who, 0, 0, 0)[2], 1)                 # never given (a new game): open

    def test_every_record_and_day(self):
        for who in TABLES:
            for day in range(30):
                for old in range(31):
                    given, _, after = visit(who, 0, day, old)
                    self.assertEqual(len(given), 0 if old == day + 1 else 1, (who, day, old))
                    self.assertEqual(after, day + 1 if given else old, (who, day, old))

    def test_each_has_its_own_record(self):
        # the two NPC records are distinct bits, and none of the three kinds touches another's
        bits = {BITS['mushroomon'] + i for i in range(5)} | {BITS['pumpkinmon'] + i for i in range(5)}
        self.assertEqual(len(bits), 10)
        for who in ('mushroomon', 'pumpkinmon', 'weather'):
            self.assertEqual(len(visit(who, 0, 12, 0)[0]), 1)           # `visit` asserts no foreign bit is written
        for who in TABLES:
            src = FILES[who].read_text()
            self.assertEqual('daily_gifts' in src, who not in BITS, who)
        text = (MOD / 'state.py').read_text()
        for who, first in BITS.items():
            for i in range(5):
                self.assertIn('%s_GIFT_DAY_%d = 0x%X' % (who.upper(), i, first + i), text)

    def test_full_bag_keeps_the_day(self):
        for who in TABLES:
            given, spoken, saved = visit(who, 0, 7, 0, fits=False)
            self.assertEqual((saved, spoken[-1]), (0, 'Trick or Treat?' if who == 'pumpkinmon' else 'Your bag is full. Make some room first.'))

    def test_pumpkinmon_trick_or_treat(self):
        """Either answer, then a 50 % chance: a treat (the table above) or no item, which uses the day."""
        lines = {('a', True): 'It was a Trick! Here is your Treat', ('b', True): 'Here is your Treat',
                 ('a', False): "Too bad you don't want a Treat", ('b', False): 'Trick! No item for you today'}
        for answer in 'ab':
            for chance in (0, 49):
                given, spoken, saved = visit('pumpkinmon', 0, 7, 0, chance=chance, answer=answer)
                self.assertEqual((given, saved), ([('MuscleYam', 1)], 8))
                self.assertEqual(spoken[:2], ['Trick or Treat?', lines[(answer, True)]])
            for chance in (50, 99):
                given, spoken, saved = visit('pumpkinmon', 0, 7, 0, chance=chance, answer=answer)
                self.assertEqual((given, saved), ([], 8))               # nothing, and the day is used
                self.assertEqual(spoken, ['Trick or Treat?', lines[(answer, False)]])
            self.assertEqual(sum(1 for c in range(100) if visit('pumpkinmon', 0, 7, 0, chance=c, answer=answer)[0]), 50)
        given, spoken, _ = visit('pumpkinmon', 0, 7, 8)                 # already rolled today
        self.assertEqual((given, spoken), ([], ["One Trick or Treat a day, or it's not fair. Try again tomorrow."]))

    def test_pumpkinmon_full_bag_asks_again(self):
        bag = 'Your bag is full, come try again when you have the space'
        # no room: his line, the question again, and the cancel button leaves; the day stays open
        given, spoken, saved = visit('pumpkinmon', 0, 7, 0, fits=False, answers=['b'])
        self.assertEqual((given, saved), ([], 0))
        self.assertEqual(spoken, ['Trick or Treat?', bag, 'Trick or Treat?'])
        # room after the first try: the treat is given and the day used
        given, spoken, saved = visit('pumpkinmon', 20, 7, 0, full_first=1, answers=['a', 'b'])
        self.assertEqual((given, saved), ([('CalmBerry', 1)], 8))
        self.assertEqual(spoken[:4], ['Trick or Treat?', bag, 'Trick or Treat?', 'Here is your Treat'])
        # the cancel button on the first question: nothing, the day stays open
        self.assertEqual(visit('pumpkinmon', 0, 7, 0, answers=['c'])[0::2], ([], 0))


if __name__ == '__main__':
    unittest.main()
