"""The Residential Area Drimogemon keeps his heat scene and fight even when Ogremon is already in the city."""
from types import SimpleNamespace
import unittest

from test_factory import Dummy, handler
from test_story import Counter

SCRIPT = 'story/base/zones/residential-area/s028-27/script.py'


class DrimogemonHeat(unittest.TestCase):
    def talks(self, ogremon, calmed):
        log = []
        dummy = Dummy()
        env = dict(recruited=lambda species: ogremon, Species=SimpleNamespace(Ogremon='ogremon'),
                   drimogemon_calmed=Counter(1 if calmed else 0), glances=Counter(3),
                   t5=SimpleNamespace(u0='sign', **{f'u{i}': f'u{i}' for i in range(1, 13)}),
                   say=lambda line: log.append(line), fight=lambda *a, **kw: log.append('fight'),
                   drimogemon=dummy, tamer=dummy, partner=dummy, camera=dummy, anim=dummy,
                   play=dummy, sound=dummy, wait=dummy, walk=dummy, face=dummy, arrived=dummy)
        handler(SCRIPT, 'talk', env, 'drimogemon.on_talk')()
        return log, bool(env['drimogemon_calmed'])

    def test_ogremon_in_city_not_calmed_reaches_the_fight_and_sets_the_flag(self):
        log, calmed = self.talks(True, False)
        self.assertIn('fight', log)
        self.assertNotIn('sign', log)
        self.assertTrue(calmed)

    def test_ogremon_in_city_and_calmed_only_the_sign_line(self):
        self.assertEqual(self.talks(True, True), (['sign'], True))

    def test_no_ogremon_not_calmed_unchanged(self):
        log, calmed = self.talks(False, False)
        self.assertIn('fight', log)
        self.assertTrue(calmed)

    def test_no_ogremon_calmed_repeats_his_last_line(self):
        self.assertEqual(self.talks(False, True), (['u12'], True))


if __name__ == '__main__':
    unittest.main()
