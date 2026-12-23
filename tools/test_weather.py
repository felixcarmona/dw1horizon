#!/usr/bin/env python3
"""tools/weather.py: the draw is keyed by the group, the tables agree with the patch, the story screens name a group."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weather as W
import screens as S


class WeatherTest(unittest.TestCase):
    def test_tables_agree_with_the_patches(self):
        self.assertEqual(W.check(), [])

    def test_group_ids_fit_the_draw_key(self):
        self.assertLessEqual(len(W.GROUPS), 14)
        self.assertEqual(len(set(W.GROUP_NAMES)), len(W.GROUPS))
        self.assertTrue(all(c in W.CLIMATES for _, c, _ in W.GROUPS))
        self.assertTrue(all(1 <= g <= len(W.GROUPS) for g in W.AREA_GROUP.values()))

    def test_groups_of_one_climate_draw_on_their_own(self):
        a, b = W.group_id('overdell'), W.group_id('overdell-cemetery')
        days = [(y, d, h) for y in range(2) for d in range(30) for h in range(0, 24, 4)]
        self.assertTrue(any(W.weather(a, *t) != W.weather(b, *t) for t in days))

    # Panon's table (2026-12-17): chances of 32 per group, (weather, n, half of the day it is limited to)
    SPEC = {
        'native-forest': {'rain': 1, 'storm': 1, 'mist': 1, 'blizzard': 1, 'sandstorm': 1, 'heat': 1},
        'drowned-shore': {'rain': 2, 'storm': 4, 'mist': 2, 'blizzard': 1},
        'tropical-jungle': {'rain': 3, 'storm': 2, 'mist': 1},
        'beetle-land': {'rain': 2, 'storm': 1, 'mist': 2, 'heat': 1},
        'geko-swamp': {'rain': 2, 'storm': 1, 'mist': 2, 'heat': 1},
        'misty-forest': {'rain': 1, 'storm': 1, 'mist': 4},
        'mt-panorama': {'rain': 2, 'storm': 3, 'mist': 1},
        'ancient-speedy': {'mist': 2, 'blizzard': 2, 'sandstorm': 2},
        'great-canyon': {'storm': 1, 'sandstorm': 3, 'heat': 2},
        'gear-savannah': {'rain': 1, 'mist': 1, 'sandstorm': 1, 'heat': 3},
        'freezeland': {'rain': 2, 'storm': 1, 'blizzard': 3},
        'overdell-cemetery': {'rain': 1, 'storm': 1, 'mist': 3, 'blizzard': 1},
        'overdell': {'mist': 3, 'sandstorm': 1, 'heat': 2},
        'tunnels': {'heat': 3},
    }
    HALF = {('native-forest', 'heat'): 'day', ('beetle-land', 'heat'): 'day', ('geko-swamp', 'heat'): 'day',
            ('ancient-speedy', 'blizzard'): 'night', ('ancient-speedy', 'sandstorm'): 'day', ('great-canyon', 'heat'): 'day',
            ('gear-savannah', 'heat'): 'day', ('overdell', 'heat'): 'day'}

    def test_chances_of_every_group(self):
        self.assertEqual(set(self.SPEC), set(W.GROUP_NAMES))
        for g, odds in self.SPEC.items():
            slots = [W.group_slots(W.group_id(g))]
            got = {}
            for n in slots[0]:
                got[W.WEATHERS[n & 7]] = got.get(W.WEATHERS[n & 7], 0) + 1
            self.assertEqual(got, odds, g)
            for n in slots[0]:
                half = self.HALF.get((g, W.WEATHERS[n & 7]))
                self.assertEqual(bool(n & W.ONLY), half is not None, (g, n))

    def test_armadillomon_hunt_table(self):
        # until Armadillomon is recruited the Ancient Speedy Region has the sandstorm 10 times of 32 by day; others unchanged
        g = W.group_id('ancient-speedy')
        got = {}
        for n in W.group_slots(g, True): got[W.WEATHERS[n & 7]] = got.get(W.WEATHERS[n & 7], 0) + 1
        self.assertEqual(got, {'mist': 2, 'blizzard': 2, 'sandstorm': 10})
        self.assertEqual(W.group_word(g, True), 0x00dddddd_ddddbb44)
        self.assertEqual(W.group_word(g), 0x00ddbb44)
        self.assertEqual(W.group_word(W.group_id('overdell'), True), W.group_word(W.group_id('overdell')))
        self.assertEqual(W.group_draws_table()[30:32], [0xddddbb44, 0x00dddddd])
        days = [(y, d, h) for y in range(20) for d in range(30) for h in (6, 8, 12)]      # an hour of each daytime block
        sand = W.WEATHERS.index('sandstorm')
        rate = sum(W.weather(g, y, d, h, hunt=True) == sand for y, d, h in days) / len(days)
        self.assertTrue(0.25 < rate < 0.38, rate)
        for y, d, h in days:      # the only change is more sandstorm: every other block is the same
            if W.weather(g, y, d, h) not in (0, sand): self.assertEqual(W.weather(g, y, d, h), W.weather(g, y, d, h, hunt=True))
            if W.weather(g, y, d, h) == sand: self.assertEqual(W.weather(g, y, d, h, hunt=True), sand)

    def test_a_half_of_the_day_only_weather_comes_only_in_it(self):
        for (g, name), half in self.HALF.items():
            k, w = W.group_id(g), W.WEATHERS.index(name)
            seen = {(W.daytime(h)) for y in range(4) for d in range(30) for h in range(24) if W.weather(k, y, d, h) == w}
            self.assertEqual(seen, {half == 'day'}, (g, name))

    def test_a_native_forest_blizzard_and_sandstorm_exist(self):
        k = W.group_id('native-forest')
        seen = {W.weather(k, y, d, h) for y in range(3) for d in range(30) for h in range(24)}
        self.assertIn(W.WEATHERS.index('blizzard'), seen)
        self.assertIn(W.WEATHERS.index('sandstorm'), seen)

    def test_heat_wave_rules(self):
        k = W.group_id('tunnels')
        for d in range(60):
            for h in range(24):
                self.assertIn(W.weather(k, 0, d, h, True), (0, W.HEAT))     # the caves: only the heat wave, day and night
                self.assertEqual(W.weather(W.group_id('gear-savannah'), 0, d, h, True), 0)   # an indoor screen of another group: none
                o = W.weather(W.group_id('gear-savannah'), 0, d, h)
                self.assertTrue(o != W.HEAT or W.daytime(h))                 # outdoors: daytime only
        self.assertTrue(any(W.weather(k, 0, d, h, True) == W.HEAT and not W.daytime(h) for d in range(60) for h in range(24)))

    def test_story_screens_name_a_group_of_their_climate(self):
        root = Path(__file__).resolve().parent.parent
        screens = S.load([str(root / 'story' / 'mods' / 'what-the-island-forgot' / 'screens')])
        n = 0
        for i, x in screens.items():
            if x.get('climate') is None: continue
            n += 1
            self.assertIn(x.get('weather_group'), W.GROUP_NAMES, i)
            self.assertEqual(W.GROUPS[W.GROUP_NAMES.index(x['weather_group'])][1], x['climate'], i)
        self.assertGreater(n, 20)

    def test_climate_without_a_group_is_refused(self):
        x = {'id': 400, 'file': 'X', 'day_night': True, 'climate': 'beetle', '_path': 'x.json'}
        with self.assertRaises(S.ScreenError): S.head(x, b'')
        x['weather_group'] = 'beetle-land'
        S.head(x, b'')
        x['weather_group'] = 'overdell'
        with self.assertRaises(S.ScreenError): S.head(x, b'')


if __name__ == '__main__':
    unittest.main()
