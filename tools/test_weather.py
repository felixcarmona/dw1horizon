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
        self.assertTrue(all(c in W.CLIMATES for _, c in W.GROUPS))
        self.assertTrue(all(1 <= g <= len(W.GROUPS) for g in W.AREA_GROUP.values()))

    def test_groups_of_one_climate_draw_on_their_own(self):
        a, b = W.group_id('overdell'), W.group_id('overdell-cemetery')
        self.assertEqual(W.group_climate(a), W.group_climate(b))
        days = [(y, d, h) for y in range(2) for d in range(30) for h in range(0, 24, 4)]
        self.assertTrue(any(W.weather(a, *t) != W.weather(b, *t) for t in days))

    def test_only_the_climate_picks_the_chances(self):
        for k, (name, climate) in enumerate(W.GROUPS, 1):
            seen = {W.weather(k, 0, d, h) for d in range(30) for h in range(24)}
            ok = {w for w in range(len(W.WEATHERS)) if w == 0 or any((W.DRAWS[W.CLIMATES.index(climate)] >> (4 * j)) & 15 == w for j in range(W.SLOTS))}
            self.assertLessEqual(seen, ok, name)

    def test_native_forest_and_drowned_shore_tables(self):
        def odds(group):
            d = W.DRAWS[W.group_climate(W.group_id(group)) - 1]
            return {W.WEATHERS[w]: n for w in range(1, len(W.WEATHERS)) if (n := sum(1 for j in range(W.SLOTS) if (d >> (4 * j)) & 15 == w))}
        self.assertEqual(odds('native-forest'), {'rain': 2, 'storm': 1, 'blizzard': 1, 'mist': 1})
        self.assertEqual(odds('drowned-shore'), {'rain': 2, 'storm': 4, 'blizzard': 1, 'mist': 2})
        self.assertEqual(odds('tropical-jungle'), {'rain': 3, 'storm': 2, 'mist': 1})
        self.assertEqual(odds('beetle-land'), {'rain': 2, 'storm': 1, 'mist': 2})
        self.assertEqual(odds('geko-swamp'), {'rain': 3, 'storm': 2, 'mist': 3})
        for g in ('native-forest', 'drowned-shore'):      # both really draw a blizzard on some day
            k = W.group_id(g)
            self.assertTrue(any(W.weather(k, y, d, h) == W.WEATHERS.index('blizzard') for y in range(3) for d in range(30) for h in range(0, 24, 4)), g)

    def test_heat_wave_rules(self):
        k = W.group_id('drill-tunnel')
        for d in range(60):
            for h in range(24):
                w = W.weather(k, 0, d, h, True)
                self.assertIn(w, (0, W.HEAT))                   # the caves: only the heat wave, day and night
                o = W.weather(W.group_id('gear-savannah'), 0, d, h)
                self.assertTrue(o != W.HEAT or W.daytime(h))     # outdoors: daytime only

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
